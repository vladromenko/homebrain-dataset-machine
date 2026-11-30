"""SIM observer joins the existing RViz session lifecycle, without a physics owner."""
import hashlib
import json
import time
from pathlib import Path
from .assets import ASSETS


def source(config):
    path=Path(config.get('native_sim_root',''))
    if not path.is_absolute() or not path.is_dir():raise ValueError('Configure native_sim_root to the installed Explorer checkout before opening simulation RViz')
    lock=json.loads((ASSETS/'sim-observer-lock.json').read_text())
    for name,digest in lock['files'].items():
        file=path/name
        if not file.resolve().is_relative_to(path.resolve()) or hashlib.sha256(file.read_bytes()).hexdigest()!=digest:
            raise ValueError('Installed simulation observer differs from its qualified source: '+name)
    return str(path.resolve())


def args(session):
    request=session.request;sim=request['simulation'];state=session.folder/'observer';state.mkdir(mode=0o700,exist_ok=True)
    return ['nice','-n','10','docker','run','--rm','--name',session.container+'-observer',
        '--label','homebrain.rviz='+request['session_id'],'--network','host','--user','1000:1000',
        '--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--cpus','1','--memory','512m','--pids-limit','64',
        '--tmpfs','/tmp:rw,nosuid,nodev,size=64m','-e','PYTHONPATH=/workspace',
        '-e','ROS_DOMAIN_ID=74','-e','ROS_LOCALHOST_ONLY=1','-e','ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST',
        '-e','EXPLORER4_CONTROL_BACKEND=simulation','-e','EXPLORER4_DATA=/state',
        '-e','FASTRTPS_DEFAULT_PROFILES_FILE=/workspace/agents/ros2_hub/fastdds.xml',
        '--mount',f"type=bind,src={request['native_sim_root']},dst=/workspace,readonly",
        '--mount',f'type=bind,src={state},dst=/state',request['lock']['image'],
        'python3','-m','explorer4.sim.ros_observer','--kind',sim['kind'],'--world',sim['world_id'],'--timeline',sim['timeline_id']]


def start(session):
    previous=session.folder/'observer/status.json';previous.unlink(missing_ok=True)
    child=session.spawn('sim-observer',args(session));until=time.monotonic()+15
    while time.monotonic()<until:
        if child.poll() is not None:raise RuntimeError('Native simulation ROS observer exited; its log is retained')
        if previous.exists():
            value=json.loads(previous.read_text())
            if value['phase']=='failed':raise ValueError(value['error'])
            if value['phase']=='observing':return
        time.sleep(.1)
    raise ValueError('Native simulation ROS observer did not acknowledge its exact world/timeline')


def reserve(config,simulation):
    return 2. if simulation else config['min_available_gb']


def must_yield(state,load):
    if load['profile']=='Training':return True
    simulated=state.get('domain')=='SIM' or bool(state.get('simulation_replay'))
    if simulated and load['profile']!='Idle':return True
    required=2. if simulated else load['reservation_gib']
    return load['available_gib']<required
