"""Measured qualification gates inference; existing native reservations remain binding."""
import asyncio
import psutil
import time
from pathlib import Path
import httpx

LIVE_JOBS = ('running','starting','queued','waiting_resources','cancel_requested')


async def readback(lab,owner,path):
    try:
        return await asyncio.wait_for(lab.native.request(owner,path),2),None
    except (OSError,ValueError,TimeoutError,httpx.HTTPError) as error:
        return {},str(error)


def active_job(job):
    return bool(job) and (not isinstance(job,dict) or job.get('state',job.get('status','running')) in LIVE_JOBS)


def simulation_capture(fleet):
    active=fleet.get('active')
    row=next((item for item in fleet.get('records',[]) if item.get('id')==active),{})
    return bool(active and row.get('domain')=='SIM' and row.get('kind')=='diagnostic_sim_rosbag')


def activity(studio,explorer,ros,fleet):
    session=explorer.get('session',{})
    recording=studio.get('recording',{})
    teleoperation=studio.get('teleoperation',{})
    ros_recording=ros.get('recording',{})
    return {'studio':bool(recording.get('active')),'so101_control':bool(teleoperation.get('active')),
            'tank_recording':bool(session.get('recording')),'tank_control':bool(explorer.get('armed') or session.get('thread_active')),
            'rosmaster_recording':bool(ros_recording.get('thread_active')),
            'rosmaster_control':bool(ros.get('armed')),'fleet':bool(fleet.get('active') and not simulation_capture(fleet))}


def profile(lab,studio,explorer,recorders,errors):
    training=active_job(explorer.get('compute_job')) or any(active_job(job) for job in studio.get('jobs',[]))
    training=training or any(row['action']=='submit_job' for row in lab.journal.unresolved())
    if training:return 'Training'
    if any(recorders[name] for name in ('studio','tank_recording','rosmaster_recording','fleet')):return 'Recording'
    if any(recorders.values()):return 'Manual control'
    if (lab.journal.profile('native_compute_grace') or {}).get('until',0)>time.time():return 'Native transition'
    return 'Native unavailable' if any(errors) else 'Idle'


async def inspect(lab):
    routes=(('studio','/api/lab/status'),('explorer','/api/health'),
            ('explorer','/api/lab/rosmaster/status'),('explorer','/api/fleet/captures'))
    readings=await asyncio.gather(*(readback(lab,*route) for route in routes))
    studio,explorer,ros,fleet=[value for value,error in readings]
    errors=[error for value,error in readings]
    recorders=activity(studio,explorer,ros,fleet)
    selected_profile=profile(lab,studio,explorer,recorders,errors)
    available = psutil.virtual_memory().available/2**30
    from .modality_profiles import identity,permissions
    configuration=identity(studio,explorer,recorders,lab.config)
    modalities=permissions(lab,selected_profile,configuration,available)
    simulated_capture=simulation_capture(fleet)
    if any(errors) or simulated_capture:
        modalities.update({name:False for name in ('text','vision','asr','tts','indexing')})
    return {'profile': selected_profile, 'inference_permitted': modalities['text'],'modalities':modalities,'native_configuration_sha256':configuration,
            'simulation_sensor_recording':simulated_capture,
            'available_gib': round(available, 2), 'reservation_gib': lab.config['min_available_gb'],
            'qualification': 'not_required' if selected_profile=='Idle' else 'modality_specific_attended_check_required',
            'native_readback_errors':[{'owner':owner,'path':path,'error':error} for (owner,path),error in zip(routes,errors) if error]}


async def yield_inference(lab, native_transition=True):
    from ..process import stop, identity
    if native_transition:lab.journal.profile('native_compute_grace',{'until':time.time()+30})
    await asyncio.to_thread(stop,lab.config,'perception')
    await asyncio.to_thread(stop,lab.config,'model')
    if identity(Path(lab.config['runtime'])/'model.json'):
        raise PermissionError('Local analysis is still releasing its reservation. Retry the explicit native action once it has exited.')
