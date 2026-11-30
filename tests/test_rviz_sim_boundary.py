"""Software boundary cases; actual RViz, DDS and capture load need separate evidence."""
import io
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace
import pytest
from homebrain.lab.rviz import sim_assets,sim_runtime,assets
from homebrain.lab.rviz.session import Session


def archive(entries):
    output=io.BytesIO()
    with zipfile.ZipFile(output,'w') as z:
        for name,value in entries.items():z.writestr(name,value)
    return output.getvalue()


def test_sim_visualization_rejects_traversal_stale_identity_and_foreign_assets(tmp_path):
    manifest={'schema':'explorer.sim-visual-description.v1','domain':'SIM','world_id':'a'*32,'model_sha256':'source'}
    raw=archive({'manifest.json':json.dumps(manifest),'tank.urdf':'<robot/>'})
    assert sim_assets.extract(tmp_path,raw,'a'*32,'source')==manifest
    with pytest.raises(ValueError,match='identity'):sim_assets.extract(tmp_path,raw,'b'*32,'source')
    for name in ('../secret','models/room.stl','/etc/passwd','meshes/../../outside'):
        with pytest.raises(ValueError,match='resource'):sim_assets.extract(tmp_path,archive({'manifest.json':json.dumps(manifest),name:'fixture'}),'a'*32,'source')


def test_sim_source_cannot_use_physical_ports_or_arbitrary_paths():
    for kind,path in (('physical','state'),('shared','control'),('shared','../state'),('individual','http://outside')):
        with pytest.raises(ValueError,match='source'):sim_assets.read(kind,path,1024)
    with pytest.raises(ValueError,match='timeline'):sim_assets.validate({'schema':'explorer.sim-observation-state.v1','domain':'SIM','world_id':'a'*32,'timeline_id':'old'},'a'*32,'new')


def test_sim_preset_uses_same_clock_tf_models_and_observation_topics(tmp_path):
    root='homebrain_sim/shared/w_'+('a'*32)+'/t_'+('b'*32)
    rows=sim_assets.displays('shared',root,['so101','rosmaster','tank'],'tank')
    models=[row for row in rows if row['Class'].endswith('/RobotModel')]
    assert len(models)==1 and models[0]['TF Prefix']==root+'/tank'
    topics=[row['Topic']['Value'] for row in rows if 'Topic' in row]
    assert '/homebrain_sim/shared/rosmaster/scan_rear' in topics
    assert not any('cmd' in topic or topic.startswith('/explorer3/') for topic in topics)
    assert not any('/so101/depth' in topic or '/so101/scan' in topic for topic in topics)


def test_sim_session_has_no_device_mounts_and_remains_in_domain74(tmp_path):
    lock=json.loads((assets.ASSETS/'lock.json').read_text())
    request={'folder':str(tmp_path),'session_id':'a'*32,'lock':lock,'bag':None,
        'simulation':{'kind':'shared','world_id':'a'*32,'timeline_id':'b'*32},'native_sim_root':'/installed/native'}
    session=Session(request);viewer=session.container_args();observer=sim_runtime.args(session)
    assert 'ROS_DOMAIN_ID=74' in viewer and 'ROS_DOMAIN_ID=74' in observer
    assert not any('/dev/' in value or 'X0' in value or 'privileged' in value for value in viewer+observer)
    assert '--read-only' in observer and 'EXPLORER4_CONTROL_BACKEND=simulation' in observer
    assert not any('/capture' in value for value in observer)


def test_sim_viewer_yields_to_physical_work_without_lowering_physical_reserve():
    config={'min_available_gb':8};state={'domain':'SIM'}
    assert sim_runtime.reserve(config,None)==8
    assert sim_runtime.reserve(config,'shared')==2
    assert not sim_runtime.must_yield(state,{'profile':'Idle','available_gib':2.1,'reservation_gib':8})
    for profile in ('Recording','Manual control','Native unavailable','Native transition','Training'):
        assert sim_runtime.must_yield(state,{'profile':profile,'available_gib':12,'reservation_gib':8})
    assert sim_runtime.must_yield({'domain':'LIVE'},{'profile':'Recording','available_gib':7.9,'reservation_gib':8})
    assert not sim_runtime.must_yield({'domain':'LIVE'},{'profile':'Recording','available_gib':8.1,'reservation_gib':8})
