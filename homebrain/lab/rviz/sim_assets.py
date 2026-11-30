"""Fixed read-only native simulation source and bounded compiled visual assets."""
import io
import json
import re
import urllib.request
import zipfile
import yaml
from .assets import ASSETS

PORTS={'individual':8032,'shared':8038}


def read(kind,path,limit):
    if kind not in PORTS or path not in ('state','description'):raise ValueError('Invalid native simulation observation source')
    with urllib.request.urlopen(f'http://127.0.0.1:{PORTS[kind]}/observations/{path}',timeout=20) as response:
        value=response.read(limit+1)
    if len(value)>limit:raise ValueError('Native simulation observation exceeds its bounded asset budget')
    return value


def validate(value,world,timeline):
    if value.get('schema')!='explorer.sim-observation-state.v1' or value.get('domain')!='SIM':raise ValueError('Open the native simulation before RViz')
    if (value.get('world_id'),value.get('timeline_id'))!=(world,timeline):raise ValueError('Native world or timeline changed; reopen RViz for the current simulation')
    if not value.get('robots') or set(value['robots'])-{'so101','tank','rosmaster'}:raise ValueError('Unknown native simulation robot')


def extract(folder,raw,world,model_hash):
    destination=folder/'models';destination.mkdir(mode=0o700,exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries=archive.infolist()
        if len(entries)>128 or sum(row.file_size for row in entries)>128*1024**2:raise ValueError('Native robot visualization exceeds its expanded asset budget')
        if any(not re.fullmatch(r'(manifest.json|(so101|rosmaster|tank)\.urdf|meshes/mesh-[0-9]+\.stl)',row.filename) for row in entries):raise ValueError('Invalid native visualization resource')
        manifest=json.loads(archive.read('manifest.json'))
        if manifest.get('schema')!='explorer.sim-visual-description.v1' or manifest.get('domain')!='SIM' or manifest.get('world_id')!=world or manifest.get('model_sha256')!=model_hash:raise ValueError('Native visualization identity changed')
        for row in entries:
            path=destination/row.filename
            if path.is_symlink() or not path.resolve().is_relative_to(destination.resolve()):raise ValueError('Invalid visualization destination')
            path.parent.mkdir(mode=0o700,exist_ok=True,parents=True);path.write_bytes(archive.read(row))
    return manifest


def prepare(folder,kind,world,timeline,selected):
    value=json.loads(read(kind,'state',2*1024**2));validate(value,world,timeline)
    if selected not in value['robots']:raise ValueError('The selected robot is absent from this native world')
    extract(folder,read(kind,'description',32*1024**2),world,value['model_sha256'])
    validate(json.loads(read(kind,'state',2*1024**2)),world,timeline)
    root=f'homebrain_sim/{kind}/w_{world}/t_{timeline}'
    config(folder,kind,root,value['robots'],selected)
    return {'kind':kind,'world_id':world,'timeline_id':timeline,'fixed_frame':root+'/world',
        'model_sha256':value['model_sha256'],'robots':list(value['robots']),'physical_actuators':[]}


def topic(name):return {'Value':name,'Depth':2,'History Policy':'Keep Last','Reliability Policy':'Best Effort','Durability Policy':'Volatile'}


def displays(kind,root,robots,selected):
    rows=[{'Class':'rviz_default_plugins/TF','Name':'Native robot TF','Enabled':True,'Show Names':False,'Marker Scale':.08}]
    for robot in robots:
        prefix=f'/homebrain_sim/{kind}/{robot}/'
        if robot==selected:
            rows.append({'Class':'rviz_default_plugins/RobotModel','Name':robot.upper()+' native MuJoCo visuals','Enabled':True,
                'Description Source':'File','Description File':f'/view/models/{robot}.urdf','TF Prefix':root+'/'+robot,'Visual Enabled':True,'Collision Enabled':False})
        if robot!='so101':
            keys=['scan','scan_rear'] if robot=='rosmaster' else ['scan']
            rows.extend({'Class':'rviz_default_plugins/LaserScan','Name':robot.upper()+' '+key,'Enabled':True,'Topic':topic(prefix+key),
                'Style':'Points','Size (Pixels)':3,'Decay Time':.7,'Color Transformer':'FlatColor','Color':'80; 230; 160','Position Transformer':'XYZ'} for key in keys)
            rows.append({'Class':'rviz_default_plugins/Odometry','Name':robot.upper()+' simulated odometry','Enabled':True,'Topic':topic(prefix+'ground_truth/odometry'),'Keep':20})
        if robot==selected:
            rows.append({'Class':'rviz_default_plugins/Image','Name':robot.upper()+' RGB','Enabled':True,'Topic':topic(prefix+'rgb'),'Transport Hint':'raw'})
            if robot!='so101':rows.append({'Class':'rviz_default_plugins/PointCloud2','Name':robot.upper()+' depth cloud','Enabled':True,
                'Topic':topic(prefix+'cloud_display'),'Style':'Points','Size (Pixels)':2,'Decay Time':.7,'Color Transformer':'AxisColor','Position Transformer':'XYZ'})
    return rows


def config(folder,kind,root,robots,selected):
    value=yaml.safe_load((ASSETS/'tank.rviz').read_text());manager=value['Visualization Manager']
    manager['Displays']=displays(kind,root,robots,selected);manager['Global Options']['Fixed Frame']=root+'/world'
    manager['Views']['Current']['Distance']=4.;manager['Views']['Current']['Focal Point']={'X':0.,'Y':0.,'Z':.5}
    (folder/'view.rviz').write_text(yaml.safe_dump(value,sort_keys=False))
