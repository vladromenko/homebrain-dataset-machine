"""ROS-initialized container entry: RViz plus optional observation-only bag replay."""
import json
import signal
import subprocess
from pathlib import Path


def run():
    request=json.loads(Path('/view/request.json').read_text());children=[]
    def stop(*_):
        for child in children:
            if child.poll() is None:child.terminate()
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    try:
        rviz=subprocess.Popen(['rviz2','-d','/view/view.rviz','--ros-args','-p','use_sim_time:='+str(bool(request['bag'] or request.get('simulation'))).lower()])
        children.append(rviz)
        if request['bag']:
            children.append(subprocess.Popen(['ros2','bag','play','/capture','--clock','20','--loop','--delay','2',
                '--disable-keyboard-controls','--read-ahead-queue-size','50','--qos-profile-overrides-path','/view/replay-qos.yaml','--topics',*request['topics']]))
        rviz.wait()
    finally:
        stop()
        for child in children:
            try:child.wait(timeout=2)
            except subprocess.TimeoutExpired:child.kill();child.wait()


if __name__=='__main__':run()
