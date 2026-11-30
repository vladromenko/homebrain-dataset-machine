"""Durable diagnostic capture intent; an unknown acknowledgement never repeats Start."""
import asyncio
from typing import Literal
import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field


class Capture(BaseModel):
    model_config = ConfigDict(extra='forbid')
    seconds: Literal[15,30,60]
    actor: Literal['unknown','human_operator','codex_agent'] = 'unknown'
    idempotency_key: str = Field(pattern=r'^[A-Za-z0-9_-]{8,100}$')
    simulation: 'SimulationCapture|None' = None


class SimulationCapture(BaseModel):
    model_config=ConfigDict(extra='forbid')
    kind:Literal['individual','shared']
    world_id:str=Field(pattern='^[a-f0-9]{32}$')
    timeline_id:str=Field(pattern='^[a-f0-9]{32}$')


Capture.model_rebuild()


def source(lab,body):
    if body.simulation is None:return None
    state=lab.rviz.status();value=body.simulation.model_dump();native=state.get('simulation') or {}
    if not state.get('active') or state.get('state')!='running' or state.get('domain')!='SIM' or any(native.get(key)!=item for key,item in value.items()):
        raise HTTPException(409,'Open RViz for this exact simulation world/timeline before recording its sensor MCAP. Keep the simulation and sensor source open until save.')
    return value


async def start(lab, body, lock):
    from .storage import require
    require(lab,'recording')
    simulation=body.simulation.model_dump() if body.simulation else None
    key = 'observation-capture:'+body.idempotency_key
    async with lock:
        prior = lab.journal.profile(key)
        if prior:
            if prior['seconds']!=body.seconds or prior.get('actor','unknown')!=body.actor or prior.get('simulation')!=simulation:
                raise HTTPException(409,'Capture key reused for a different duration, actor or simulation source')
            return prior
        try:source(lab,body)
        except HTTPException as error:return {'status':'rejected','message':error.detail,'simulation':simulation}
        intent = {'status':'unknown','seconds':body.seconds,'actor':body.actor,'simulation':simulation,'message':'Native acknowledgement unavailable. Inspect Sensor archives before another capture.'}
        lab.journal.profile(key,intent)
        try:
            arguments={'seconds':body.seconds,'actor':body.actor}
            if simulation is not None:arguments['simulation']=simulation
            result = await lab.native.request('explorer','/api/lab/observation/capture',arguments)
            intent.update(status='accepted',native=result,message='Existing native observation capture started. No motion command was sent.')
        except (OSError,TimeoutError,httpx.TransportError) as error:
            intent['message'] += ' '+str(error)
        except ValueError as error:
            intent.update(status='rejected',message=str(error))
        lab.journal.profile(key,intent)
        return intent


def install(api, lab):
    lock = asyncio.Lock()
    @api.post('/api/lab/v1/observation-capture')
    async def capture(body: Capture):
        return await start(lab,body,lock)
