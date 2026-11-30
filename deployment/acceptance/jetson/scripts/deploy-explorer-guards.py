"""Install an exact reviewed adapter delta without resetting the native checkout."""
import hashlib
import argparse
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.request

SOURCE = Path('/home/jetsonnx/Documents/Codex/2026-11-27/files-pasted-by-the-user-homebrain/work/explorer-lab-native')
NATIVE = Path('/home/jetsonnx/Projects/explorer-4.0')
parser = argparse.ArgumentParser()
parser.add_argument('--base', default='862dd99609db62c7e277fb7650e65abedda0afbb')
parser.add_argument('--target', default='5843ab7885322f1795372b64e7cc5fb942523f01')
arguments = parser.parse_args()
BASE = subprocess.check_output(['git','-C',str(SOURCE),'rev-parse',arguments.base],text=True).strip()
TARGET = subprocess.check_output(['git','-C',str(SOURCE),'rev-parse',arguments.target],text=True).strip()
OUT = Path('work/incident/final-acceptance')/('explorer-installed-'+TARGET[:7])
POLICY = Path('/home/jetsonnx/.local/share/explorer3/configs/fleet.json')
os.environ.update(XDG_RUNTIME_DIR='/run/user/1000', DBUS_SESSION_BUS_ADDRESS='unix:path=/run/user/1000/bus')


def git(*arguments):
    return subprocess.check_output(['git', '-C', str(SOURCE), *arguments])


def blob(revision, name):
    result = subprocess.run(['git', '-C', str(SOURCE), 'show', revision+':'+name], capture_output=True)
    return result.stdout if result.returncode == 0 else None


def read(path):
    return json.load(urllib.request.urlopen('http://127.0.0.1:8030'+path, timeout=3))


def idle():
    health, ros, capture = read('/api/health'), read('/api/lab/rosmaster/status'), read('/api/fleet/captures')
    assert not any((health['armed'], health['session']['thread_active'], health['compute_job'],
                    ros['armed'], ros['recording']['thread_active'], capture['active'])), 'Active operation preserved'
    assert not any(subprocess.run(['pgrep', '-f', '^.*python.* -m explorer4.sim.'+name], capture_output=True).returncode == 0
                   for name in ('worker', 'fleet_worker')), 'Preserve active simulation worker'
    return {'health': health, 'ros': ros, 'capture_active': capture['active']}


def plans():
    result = []
    for name in git('diff', '--name-only', BASE, TARGET).decode().splitlines():
        destination = NATIVE/name
        before = destination.read_bytes() if destination.is_file() else None
        expected, target = blob(BASE, name), blob(TARGET, name)
        assert before == expected, 'Preserve and reconcile unexpected installed changes: '+name
        assert target is not None, 'Review deletion separately: '+name
        result.append((name, destination, before, target))
    return result


def install(plan):
    for name, destination, before, target in plan:
        if before is not None:
            backup = OUT/'files'/name
            backup.parent.mkdir(parents=True, exist_ok=True)
            backup.write_bytes(before)
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(destination.name+'.guard-install')
        temporary.write_bytes(target)
        temporary.replace(destination)
    original = POLICY.read_bytes()
    (OUT/'fleet-before.json').write_bytes(original)
    policy = json.loads(original)
    for robot in ('rosmaster', 'tank'):
        policy['robots'][robot]['motion_state'] = 'charging'
    temporary = POLICY.with_suffix('.guard-install')
    temporary.write_text(json.dumps(policy, indent=2)+'\n')
    temporary.replace(POLICY)


def restart():
    subprocess.run(['systemctl', '--user', 'restart', 'explorer3-ui.service'], check=True)
    result, deadline = None, time.monotonic()+25
    while result is None and time.monotonic() < deadline:
        try:
            result = idle()
        except (OSError, ValueError):
            time.sleep(.2)
    assert result is not None, 'Explorer failed to become ready'
    policy = read('/api/lab/motion-policy')
    assert all(row['state'] == 'charging' and not row['motion_allowed'] for row in policy['robots'].values())
    return {'idle': result, 'motion_policy': policy}


plan = plans()
before = idle()
status = subprocess.check_output(['git', '-C', str(NATIVE), 'status', '--porcelain=v1', '-z'])
OUT.mkdir(parents=True, exist_ok=False)
os.chmod(OUT, 0o700)
(OUT/'status-before.bin').write_bytes(status)
idle()
install(plan)
after = restart()
records = [{'path': name, 'sha256': hashlib.sha256(target).hexdigest(), 'new': old is None}
           for name, destination, old, target in plan]
assert all((NATIVE/row['path']).read_bytes() == target for row, (_, _, _, target) in zip(records, plan))
report = {'base_adapter': BASE, 'adapter_revision': TARGET, 'installed_at': time.time(),
          'backup': str(OUT.resolve()), 'files': records, 'before': before, 'after': after,
          'onboard_restarted': False, 'physical_commands': 0, 'private_config_only_charging_state_changed': True}
(OUT/'stage.json').write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps({'revision': TARGET, 'files': len(records), 'charging_inhibited': True, 'report': str(OUT/'stage.json')}))
