"""Bounded standard RViz/noVNC adapter, launched by Homebrain's process manager."""
import json
import os
import secrets
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from .assets import ASSETS, configuration, robot
from . import sim_runtime


class Session:
    def __init__(self, request):
        self.request=request;self.folder=Path(request['folder']);self.children=[];self.stopping=False
        self.container='homebrain-rviz-'+request['session_id']

    def spawn(self, name, args):
        with (self.folder/(name+'.log')).open('ab') as log:
            child=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
        self.children.append(child);return child

    def prepare(self):
        for port in (5907,6087):
            with socket.socket() as probe:
                probe.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);probe.bind(('127.0.0.1',port))
        if Path('/tmp/.X11-unix/X67').exists() or Path('/tmp/.X67-lock').exists():
            raise ValueError('Display 67 is already owned; retain the existing display')
        versions=subprocess.check_output(['dpkg-query','-W','-f=${Package}=${Version}\n',*self.request['lock']['host_packages']],text=True)
        if dict(row.split('=',1) for row in versions.splitlines())!=self.request['lock']['host_packages']:
            raise ValueError('Remote-view packages differ from the qualified lock; no automatic upgrade attempted')
        inspected=json.loads(subprocess.check_output(['docker','image','inspect',self.request['lock']['image']],timeout=8))[0]
        if inspected['Id']!=self.request['lock']['image']:raise ValueError('The pinned offline RViz image is unavailable')
        if not (self.request.get('simulation') or self.request.get('simulation_replay')):
            configuration(self.folder,self.request['robot_id'])
            self.request['cad']=robot(Path(self.request['data']),self.folder,self.request['lock'])
        for name in ('fastdds-reader.xml','replay-qos.yaml'):(self.folder/name).write_bytes((ASSETS/name).read_bytes())
        runtime=self.folder/'runtime';runtime.mkdir(mode=0o700,exist_ok=True)
        auth=runtime/'Xauthority';auth.unlink(missing_ok=True);auth.touch(mode=0o600)
        subprocess.run(['xauth','-f',str(auth)],input='add :67 MIT-MAGIC-COOKIE-1 '+secrets.token_hex(16)+'\n',text=True,check=True,stdout=subprocess.DEVNULL)
        self.spawn('display',['nice','-n','10','Xvfb',':67','-screen','0','1280x800x24','-nolisten','tcp','-auth',str(auth),'-noreset'])
        time.sleep(.4)
        if self.request.get('simulation'):sim_runtime.start(self)
        self.spawn('rviz',self.container_args())
        self.spawn('vnc',['nice','-n','10','x11vnc','-display',':67','-auth',str(auth),'-localhost','-listen','127.0.0.1','-no6','-forever','-shared','-nopw','-wait','100','-nosel','-noremote','-rfbport','5907'])
        self.spawn('websockify',['nice','-n','10','websockify','--web=/usr/share/novnc','127.0.0.1:6087','127.0.0.1:5907'])

    def container_args(self):
        request=self.request;domain=74 if request.get('simulation') else request['lock']['replay_domain' if request['bag'] else 'live_domain']
        args=['nice','-n','10','docker','run','--rm','--name',self.container,'--label','homebrain.rviz='+request['session_id'],
            '--network','host','--user',f'{os.getuid()}:{os.getgid()}','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges',
            '--cpus',request['lock']['cpu_limit'],'--memory',request['lock']['memory_limit'],'--pids-limit','128',
            '--tmpfs','/tmp:rw,nosuid,nodev,size=192m','-e','DISPLAY=:67','-e','ROS_DOMAIN_ID='+str(domain),
            '-e','XAUTHORITY=/view/runtime/Xauthority','-e','FASTRTPS_DEFAULT_PROFILES_FILE=/view/fastdds-reader.xml',
            '--mount',f'type=bind,src={self.folder},dst=/view,readonly',
            '--mount','type=bind,src=/tmp/.X11-unix/X67,dst=/tmp/.X11-unix/X67,readonly',
            '--mount',f'type=bind,src={ASSETS / "container.py"},dst=/launch.py,readonly']
        if request.get('cad'):args+=['--mount',f"type=bind,src={request['cad']},dst=/assets/mentorpi_description,readonly"]
        if request['bag']:args+=['--mount',f"type=bind,src={request['bag']},dst=/capture,readonly"]
        return args+[request['lock']['image'],'python3','/launch.py']

    def state(self, phase, message=None):
        path=self.folder/'status.json'
        previous=json.loads(path.read_text())
        value={**previous,'state':phase,'message':message,'container':self.container,
            'image':self.request['lock']['image'],'physical_devices_mounted':[],
            'render_fps':self.request['lock']['render_fps'],'cpu_limit':self.request['lock']['cpu_limit']}
        temporary=path.with_suffix('.tmp');temporary.write_text(json.dumps(value));temporary.replace(path)

    def stop(self, *_):
        self.stopping=True

    def cleanup(self):
        for name in (self.container,self.container+'-observer'):self.stop_container(name)
        for child in reversed(self.children):
            if child.poll() is None:child.terminate()
        deadline=time.monotonic()+2
        for child in self.children:
            try:child.wait(timeout=max(.01,deadline-time.monotonic()))
            except subprocess.TimeoutExpired:child.kill();child.wait(timeout=1)

    def stop_container(self,name):
        try:
            value=json.loads(subprocess.check_output(['docker','inspect',name],stderr=subprocess.DEVNULL,timeout=3))[0]
            if value['Config']['Labels'].get('homebrain.rviz')==self.request['session_id'] and value['Image']==self.request['lock']['image']:
                subprocess.run(['docker','stop','--timeout','2',name],capture_output=True,timeout=4)
        except (OSError,ValueError,subprocess.SubprocessError):pass

    def run(self):
        signal.signal(signal.SIGTERM,self.stop);signal.signal(signal.SIGINT,self.stop)
        try:
            self.prepare();time.sleep(1)
            self.state('running')
            while not self.stopping:
                if any(child.poll() is not None for child in self.children):raise RuntimeError('An owned RViz/view transport exited; its logs are retained')
                if time.time()-(self.folder/'heartbeat').stat().st_mtime>90:raise RuntimeError('RViz viewer disconnected; reopen explicitly')
                time.sleep(.2)
            self.state('closed')
        except Exception as error:self.state('failed',str(error))
        finally:self.cleanup()


if __name__=='__main__':Session(json.loads(Path(sys.argv[1]).read_text())).run()
