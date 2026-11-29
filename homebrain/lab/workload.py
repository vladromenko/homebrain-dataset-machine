"""Measured qualification gates inference; existing native reservations remain binding."""
import asyncio
import psutil
import time
from pathlib import Path


async def inspect(lab):
    studio, explorer, ros, fleet = await asyncio.gather(
        lab.native.request('studio', '/api/lab/status'),
        lab.native.request('explorer', '/api/health'),
        lab.native.request('explorer', '/api/lab/rosmaster/status'),
        lab.native.request('explorer', '/api/fleet/captures'))
    training = explorer.get('compute_job') or any(job.get('state') in
        ('running', 'starting', 'queued', 'waiting_resources') for job in studio.get('jobs', []))
    training = training or any(row['action']=='submit_job' for row in lab.journal.unresolved())
    recording = studio['recording'].get('active') or studio['teleoperation'].get('active')
    recording = recording or explorer.get('armed') or explorer['session']['thread_active'] or ros['armed'] or ros['recording']['thread_active']
    recording = recording or bool(fleet.get('active'))
    grace = (lab.journal.profile('native_compute_grace') or {}).get('until',0)>time.time()
    profile = 'Training' if training else 'Recording' if recording else 'Native transition' if grace else 'Idle'
    qualification = lab.journal.profile('concurrency') or {}
    available = psutil.virtual_memory().available/2**30
    qualified = qualification.get('status')=='qualified_native_recording' and not fleet.get('active')
    permitted = profile == 'Idle' or profile == 'Recording' and qualified
    return {'profile': profile, 'inference_permitted': bool(permitted and available >= lab.config['min_available_gb']),
            'available_gib': round(available, 2), 'reservation_gib': lab.config['min_available_gb'],
            'qualification': qualification.get('status', 'pending_attended_native_recording')}


async def yield_inference(lab):
    from ..process import stop, identity
    lab.journal.profile('native_compute_grace',{'until':time.time()+30})
    await asyncio.to_thread(stop,lab.config,'perception')
    await asyncio.to_thread(stop,lab.config,'model')
    if identity(Path(lab.config['runtime'])/'model.json'):
        raise PermissionError('Local analysis is still releasing its reservation. Retry the explicit native action once it has exited.')
