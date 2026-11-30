"""Observation viewer actions, independent of all physical/simulated controllers."""
from fastapi import HTTPException, WebSocket
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
from .manager import Manager
from . import transport


class Open(BaseModel):
    model_config=ConfigDict(extra='forbid')
    robot_id:str=Field(pattern='^(so101|tank|rosmaster)$')
    capture_id:str|None=Field(default=None,pattern='^[0-9a-f]{32}$')
    simulation_kind:Literal['individual','shared']|None=None
    world_id:str|None=Field(default=None,pattern='^[0-9a-f]{32}$')
    timeline_id:str|None=Field(default=None,pattern='^[0-9a-f]{32}$')


def install(app, lab, token, browser_auth):
    manager=Manager(lab);lab.rviz=manager
    @app.get('/api/lab/v1/rviz')
    def status():
        manager.touch();return manager.status()

    @app.post('/api/lab/v1/rviz')
    async def open_view(body:Open):
        try:return await manager.open(body.robot_id,body.capture_id,body.simulation_kind,body.world_id,body.timeline_id)
        except (OSError,ValueError,PermissionError) as error:raise HTTPException(409,str(error)) from error

    @app.post('/api/lab/v1/rviz/close')
    async def close():return await manager.close()

    @app.get(transport.PREFIX+'{resource:path}')
    async def asset(resource:str):return await transport.page(resource,manager)

    @app.websocket(transport.PREFIX+'websockify')
    async def stream(socket:WebSocket):await transport.stream(socket,manager,token,browser_auth)
