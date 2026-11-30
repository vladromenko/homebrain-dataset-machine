"""Read-only access to Studio's existing episode and saved PNG mechanisms."""
import re
import httpx
from fastapi import HTTPException
from fastapi.responses import Response


def identity(dataset, episode):
    if not re.fullmatch('ds_[a-f0-9]{16}',dataset) or not re.fullmatch('[A-Za-z0-9_-]{1,100}',episode):
        raise HTTPException(404,'Invalid native recording identity')


async def episode(lab, dataset, identifier):
    identity(dataset,identifier)
    try:rows=await lab.native.request('studio',f'/api/episodes/{dataset}?episode_id={identifier}')
    except ValueError as error:raise HTTPException(404,'Native episode unavailable') from error
    except (OSError,httpx.HTTPError) as error:raise HTTPException(503,'Studio readback unavailable') from error
    if len(rows)!=1 or rows[0].get('id')!=identifier:
        raise HTTPException(404,'Native episode unavailable')
    return rows[0]


async def frame(lab, dataset, storage, identifier, relative):
    identity(dataset,identifier)
    if storage not in ('episodes','quarantine') or not re.fullmatch(r'images/(top|wrist)/[0-9]{1,12}\.png',relative):
        raise HTTPException(404,'Select an original native camera PNG')
    try:body,mime=await lab.native.frame('studio',f'/api/files/{dataset}/{storage}/{identifier}/{relative}')
    except httpx.HTTPStatusError as error:raise HTTPException(error.response.status_code,'Native saved camera frame unavailable') from error
    except (OSError,httpx.HTTPError) as error:raise HTTPException(503,'Studio saved camera unavailable') from error
    if mime!='image/png':raise HTTPException(502,'Unexpected native camera format')
    return Response(body,media_type=mime,headers={'Cache-Control':'private, no-cache','X-Policy-Input':'false'})


def install(api, lab):
    @api.get('/api/lab/v1/studio-episodes/{dataset}/{identifier}')
    async def receipt(dataset:str,identifier:str):return await episode(lab,dataset,identifier)

    @api.get('/api/lab/v1/studio-media/{dataset}/{storage}/{identifier}/{relative:path}')
    async def image(dataset:str,storage:str,identifier:str,relative:str):
        return await frame(lab,dataset,storage,identifier,relative)
