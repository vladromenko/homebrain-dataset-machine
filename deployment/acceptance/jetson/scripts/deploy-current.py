import hashlib
import json
import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

source=Path('/home/jetsonnx/Documents/Codex/2026-11-27/files-pasted-by-the-user-homebrain/outputs/homebrain-dataset-machine')
os.environ['XDG_RUNTIME_DIR']='/run/user/1000'
os.environ['DBUS_SESSION_BUS_ADDRESS']='unix:path=/run/user/1000/bus'
base=Path('/home/jetsonnx/.local/share/homebrain-lab')
peer_revision=json.loads((source/'deployment/components.json').read_text())['components']['smart_swarm']['commit']
revision=subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()
assert not subprocess.check_output(['git','-C',str(source),'status','--porcelain'],text=True).strip()
release=base/'releases'/revision[:7]
assert not any(subprocess.run(['pgrep','-f','^.*python.* -m explorer4.sim.'+name],capture_output=True).returncode==0 for name in ('worker','fleet_worker')), 'Preserve active simulation'
subprocess.run(['git','-C',str(source),'worktree','add','--detach',str(release),revision],check=True)
shutil.copy2(source/'config.local.json',release/'config.local.json')
shutil.copytree(source/'adapters.local',release/'adapters.local')
(release/'.venv').symlink_to((source/'.venv').resolve())
shutil.copytree(source/'homebrain/static/lab',release/'homebrain/static/lab',dirs_exist_ok=True)
unit=Path('/home/jetsonnx/.config/systemd/user/homebrain-lab.service')
backup=base/'deployments'/('unified-'+revision[:7]);backup.mkdir(parents=True,exist_ok=True)
shutil.copy2(unit,backup/unit.name)
for name in ('homebrain-lab.json','integration-owner.json','smart-swarm.json'):
    shutil.copy2(base/'handover'/name,backup/name)
studio=json.load(urllib.request.urlopen('http://127.0.0.1:8020/api/lab/status',timeout=3))
explorer=json.load(urllib.request.urlopen('http://127.0.0.1:8030/api/health',timeout=3))
ros=json.load(urllib.request.urlopen('http://127.0.0.1:8030/api/lab/rosmaster/status',timeout=3))
fleet=json.load(urllib.request.urlopen('http://127.0.0.1:8030/api/fleet/captures',timeout=3))
assert not any((studio['teleoperation']['active'],studio['recording']['active'],bool(studio.get('jobs')),explorer['armed'],explorer['session']['thread_active'],bool(explorer['compute_job']),ros['armed'],ros['recording']['thread_active'],bool(fleet['active'])))
old=json.loads(Path('work/deployment-stage.json').read_text())['release']
unit.write_text(unit.read_text().replace(old,str(release)))
p=base/'handover/smart-swarm.json';value=json.loads(p.read_text());value.update(commit=peer_revision,source_commit=peer_revision);p.write_text(json.dumps(value,indent=2)+'\n')
p=base/'handover/homebrain-lab.json';value=json.loads(p.read_text());value['source_commit']=revision
for operation in value['operations'].values():
    operation['argv'][0]=str(release/'scripts/homebrain-lab-launcher');operation['cwd']=str(release)
    operation['sha256']=hashlib.sha256((release/'scripts/homebrain-lab-launcher').read_bytes()).hexdigest()
p.write_text(json.dumps(value,indent=2)+'\n')
p=base/'handover/integration-owner.json';value=json.loads(p.read_text());value.update(commit=revision,worktree=str(release),release_path=str(release));p.write_text(json.dumps(value,indent=2)+'\n')
subprocess.run(['systemctl','--user','daemon-reload'],check=True)
subprocess.run(['systemctl','--user','restart','homebrain-lab.service'],check=True)
stage={'revision':revision,'release':str(release),'backup':str(backup),'previous_release':old,'prepared_at':time.time()}
Path('work/deployment-stage.json').write_text(json.dumps(stage,indent=2)+'\n')
deadline=time.monotonic()+30
ready=False
while not ready and time.monotonic()<deadline:
    try:
        health=json.load(urllib.request.urlopen('http://127.0.0.1:8090/api/health',timeout=2))
        ready=health['source_commit']==revision and health['frontend']['matches_backend']
    except (OSError,ValueError):time.sleep(.2)
assert ready,'Installed service did not become ready; inspect before retrying'
print(json.dumps(stage))
