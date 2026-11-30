"""Explicit common camera button invokes the existing Studio preview mechanism."""
import httpx
from fastapi import HTTPException


def install(api, lab):
    @api.post('/api/lab/v1/so101/preview')
    async def connect():
        try:return await lab.native.request('studio','/api/preview/start',{})
        except ValueError as error:raise HTTPException(409,str(error)) from error
        except (OSError,httpx.HTTPError) as error:raise HTTPException(503,'Studio camera connection unavailable') from error
