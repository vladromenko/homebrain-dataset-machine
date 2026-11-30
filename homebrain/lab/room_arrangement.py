"""Fixed native private-scene data proxy under the existing authenticated boundary."""
import httpx
from fastapi import HTTPException
from pydantic import BaseModel,ConfigDict,Field
from typing import Literal


class Arrangement(BaseModel):
    model_config=ConfigDict(extra='forbid')
    expected_sha256:str=Field(pattern='^[0-9a-f]{64}$')
    objects:list[dict]=Field(max_length=64)
    actor:Literal['unknown','human_operator','codex_agent']='unknown'


async def request(lab, body=None):
    try:return await lab.native.request('explorer','/api/lab/private-room/arrangement',body)
    except ValueError as error:raise HTTPException(409,str(error)) from error
    except (OSError,httpx.HTTPError) as error:raise HTTPException(503,'Native private arrangement unavailable: '+str(error)) from error


def install(app,lab):
    @app.get('/api/lab/v1/private-room/arrangement')
    async def read():return await request(lab)

    @app.post('/api/lab/v1/private-room/arrangement')
    async def save(body:Arrangement):
        result=await request(lab,body.model_dump())
        lab.journal.event(None,'private_arrangement_saved',0,{'domain':'simulation','sha256':result['arrangement_sha256'],'actor':body.actor,'loaded_world_modified':False})
        return result
