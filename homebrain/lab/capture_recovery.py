"""Bind recovery requests to the existing native dataset jobs, never to actuation."""
from typing import Literal
import httpx
from fastapi import HTTPException
from pydantic import BaseModel,ConfigDict,Field
from .episode_playback import identity,native


class Recover(BaseModel):
    model_config=ConfigDict(extra='forbid')
    kind:Literal['individual','shared']
    capture_id:str=Field(pattern='^[a-f0-9]{32}$')
    actor:Literal['unknown','human_operator','codex_agent']='unknown'


def install(api,lab):
    @api.get('/api/lab/v1/simulation-recovery')
    async def captures():return await native(lab,'/api/lab/simulation-recovery')

    @api.post('/api/lab/v1/simulation-recovery')
    async def recover(body:Recover):
        try:return await lab.native.request('explorer','/api/lab/simulation-recovery',body.model_dump())
        except ValueError as error:raise HTTPException(409,str(error)) from error
        except (OSError,httpx.HTTPError) as error:raise HTTPException(503,str(error)) from error

    @api.get('/api/lab/v1/simulation-recovery/jobs/{ident}')
    async def status(ident:str):return await native(lab,'/api/lab/simulation-recovery/jobs/'+identity(ident))
