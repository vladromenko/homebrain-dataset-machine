"""Authenticated read-only playback from the authoritative native episode store."""
import re
import httpx
from fastapi import HTTPException, Request
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask


def identity(value):
    if not re.fullmatch('[a-f0-9]{32}',value):raise HTTPException(404)
    return value


async def native(lab,path):
    try:return await lab.native.request('explorer',path)
    except ValueError as error:raise HTTPException(404,str(error)) from error
    except (OSError,httpx.HTTPError) as error:raise HTTPException(503,str(error)) from error


async def video(lab,ident,request):
    origin=lab.native.origins['explorer'];headers={'Origin':origin,'Accept-Encoding':'identity'}
    if request.headers.get('range'):
        if not re.fullmatch(r'bytes=(?:\d+-\d*|-\d+)',request.headers['range']):raise HTTPException(416)
        headers['Range']=request.headers['range']
    try:
        message=lab.native.client.build_request('GET',origin+'/api/episodes/'+identity(ident)+'/video',headers=headers)
        response=await lab.native.client.send(message,stream=True)
    except httpx.HTTPError as error:raise HTTPException(503,'Native saved video unavailable') from error
    if response.status_code not in (200,206):
        await response.aclose();raise HTTPException(response.status_code,'Native saved video unavailable')
    copied={key:value for key,value in response.headers.items()
            if key in {'content-length','content-range','accept-ranges','etag','last-modified'}}
    copied['Cache-Control']='private, no-cache'
    return StreamingResponse(response.aiter_raw(),status_code=response.status_code,media_type='video/mp4',
                             headers=copied,background=BackgroundTask(response.aclose))


def install(api,lab):
    from .capture_recovery import install as install_recovery
    install_recovery(api,lab)
    @api.get('/api/lab/v1/explorer-shared-episodes')
    async def shared_groups():return await native(lab,'/api/lab/shared-episodes')

    @api.get('/api/lab/v1/explorer-shared-episodes/{ident}')
    async def shared_group(ident:str):return await native(lab,'/api/lab/shared-episodes/'+identity(ident))

    @api.get('/api/lab/v1/explorer-episodes/{ident}')
    async def receipt(ident:str):return await native(lab,'/api/lab/episodes/'+identity(ident))

    @api.get('/api/lab/v1/explorer-episodes/{ident}/samples')
    async def samples(ident:str,offset:int=0,limit:int=120):
        if offset<0 or not 1<=limit<=240:raise HTTPException(422,'Invalid playback window')
        return await native(lab,f'/api/lab/episodes/{identity(ident)}/samples?offset={offset}&limit={limit}')

    @api.get('/api/lab/v1/explorer-episodes/{ident}/video')
    async def saved_video(ident:str,request:Request):return await video(lab,identity(ident),request)
