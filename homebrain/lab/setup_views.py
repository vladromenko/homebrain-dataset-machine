"""Authenticated setup references remain separate from live or policy observations."""
import hashlib
import json
from pathlib import Path
from fastapi import HTTPException
from fastapi.responses import FileResponse


def station(lab):
    descriptor=lab.swarm.registration() or {}
    root=Path(descriptor['data_root']).resolve() if descriptor.get('data_root') else None
    path=root/'lab/station-views.json' if root else None
    if path is None or not path.is_file():return None
    content=path.read_bytes()
    if len(content)>2_000_000:raise ValueError('Setup receipt exceeds its bounded metadata size')
    record=json.loads(content)
    return root,record,hashlib.sha256(content).hexdigest()


def entry(root, path, expected, metadata):
    path=path.resolve()
    if not path.is_relative_to((root/'so101-pilot/framing-previews').resolve()) or not path.is_file():
        raise ValueError('Setup image is outside its native framing export')
    if path.suffix!='.jpg' or path.stat().st_size>2_000_000:
        raise ValueError('Setup image does not match its bounded native JPEG export')
    if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
        raise ValueError('Setup image changed after its native receipt')
    return {**metadata,'path':path,'policy_input':False}


def images(root, record):
    rows=[];studio=record.get('studio',{})
    if studio.get('receipt'):
        folder=Path(studio['receipt']).resolve().parent
        for frame in studio.get('frames',[]):
            role=frame.get('role')
            if role not in ('top','wrist') or frame.get('file')!=role+'.jpg':raise ValueError('Unexpected native setup camera role')
            rows.append(entry(root,folder/frame['file'],frame['native_jpeg_sha256'],{
                'robot_id':'so101','role':role,'captured_at':studio.get('captured_at'),
                'source_age_ms':None,'source':'Studio saved camera-only framing export'}))
    for frame in record.get('setup_views',{}).get('views',[]):
        if frame.get('robot_id') not in ('tank','rosmaster') or frame.get('role')!='front':raise ValueError('Unexpected witness setup view')
        rows.append(entry(root,Path(frame['file']),frame['sha256'],{key:frame.get(key) for key in
            ('robot_id','role','captured_at','source_age_ms','source')}))
    return rows


def listing(lab):
    value=station(lab)
    if not value:return {'views':[],'missing_views':{'station':'Capture current station views first'},'policy_input':False}
    root,record,digest=value
    rows=images(root,record)
    geometry=lab.journal.profile('camera_geometry') or {}
    missing={key:'This view was not captured in the saved station reference' for key in ('tank/front','rosmaster/front')
             if not any(row['robot_id']+'/'+row['role']==key for row in rows)}
    missing.update(record.get('setup_views',{}).get('missing_views',{}))
    return {'receipt_sha256':digest,'current_boot':record.get('homebrain_boot_id')==Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
        'geometry_requires_recheck':bool(geometry.get('requires_recheck')),'missing_views':missing,'policy_input':False,
        'views':[{**{k:v for k,v in row.items() if k!='path'},
                  'url':'/api/lab/v1/setup-views/'+digest+'/'+row['robot_id']+'/'+row['role']} for row in rows]}


def install(api, lab):
    @api.get('/api/lab/v1/setup-views')
    def references(project_id:str='smart-swarm'):
        if project_id!='smart-swarm':raise HTTPException(404)
        try:return listing(lab)
        except (OSError,ValueError,KeyError) as error:raise HTTPException(409,str(error)) from error

    @api.get('/api/lab/v1/setup-views/{digest}/{robot}/{role}')
    def image(digest:str,robot:str,role:str):
        value=station(lab)
        if not value or value[2]!=digest:raise HTTPException(404,'The captured station reference changed; refresh its receipt.')
        root,record,_=value
        try:
            rows=[row for row in images(root,record) if row['robot_id']==robot and row['role']==role]
            if len(rows)!=1:raise HTTPException(404)
            return FileResponse(rows[0]['path'],media_type='image/jpeg',headers={'Cache-Control':'no-store','X-Policy-Input':'false'})
        except (OSError,ValueError,KeyError) as error:raise HTTPException(409,str(error)) from error
