"""Same authenticated boundary for buttons, speech and agent tools."""
import asyncio
import json
import subprocess
from fastapi import APIRouter, Request, HTTPException, WebSocket
from fastapi.responses import Response, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field
from .contracts import ActionRequest
from .tickets import issue, consume
from ..config import ROOT


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project_id: str
    task_id: str


class Launcher(BaseModel):
    model_config = ConfigDict(extra="forbid")
    launcher_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")


class ManualSelection(BaseModel):
    model_config = ConfigDict(extra='forbid')
    robot_id: str = Field(pattern=r'^(so101|tank|rosmaster)$')


def router(lab, token, browser_auth=None):
    api = APIRouter()
    commit = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip()
    dirty = bool(subprocess.check_output(['git', '-C', str(ROOT), 'status', '--porcelain', '--untracked-files=no'], text=True).strip())
    from ..build_identity import frontend
    build = frontend(ROOT,commit)
    @api.get("/api/health")
    def health():
        return {"service_id": "homebrain-lab", "contract_version": "homebrain.lab.v1", "source_commit": commit, 'source_dirty': dirty,
                'frontend':build,"status":"ready" if build['matches_backend'] else 'frontend_'+build['state']}

    @api.post("/api/lab/v1/auth/ticket")
    def ticket(body: Launcher):
        return issue(lab.journal, body.launcher_id)

    @api.post("/api/launcher/handoff")
    async def handoff(request: Request):
        form = await request.form()
        try:
            consume(lab.journal, str(form.get("ticket", "")))
        except PermissionError as error:
            raise HTTPException(401, str(error)) from error
        response = RedirectResponse('/station' if form.get('view')=='station' else '/lab', status_code=303)
        if browser_auth:
            return browser_auth.session(response, secure=request.url.scheme=='https')
        response.set_cookie("homebrain", token, httponly=True, samesite="strict", max_age=28800)
        return response

    from .catalog_api import install as install_catalog
    install_catalog(api, lab)
    from .project_jobs import install as install_project_jobs
    install_project_jobs(api, lab)
    from .replay import install as install_replay
    install_replay(api, lab)
    from .observations import install
    install(api, lab)
    install_read_routes(api, lab)
    install_station_route(api,lab)
    install_action_routes(api, lab, token, browser_auth)
    return api


def install_read_routes(api, lab):
    @api.get("/api/lab/v1/overview")
    async def overview():
        return await lab.overview()

    @api.get("/api/lab/v1/tasks")
    async def tasks(project_id: str = "demonstrations", group: str | None = None, offset: int = 0, limit: int = 50):
        return await lab.tasks(project_id, group, offset, limit)

    @api.get("/api/lab/v1/sessions/{identifier}")
    async def snapshot(identifier: str):
        return await lab.snapshot(identifier)

    @api.get("/api/lab/v1/events")
    def events(after: int = 0):
        return {"events": lab.journal.events(after), "snapshot_resync": "/api/lab/v1/overview"}

    @api.get("/api/lab/v1/operations/{identifier}")
    def operation(identifier: str):
        with lab.journal.db() as db:
            row = db.execute("SELECT state,result FROM operations WHERE id=?", (identifier,)).fetchone()
        if row is None:
            raise HTTPException(404)
        return json.loads(row["result"]) if row["result"] else {"status": row["state"]}

    @api.get("/api/lab/v1/frame/{robot}/{role}")
    async def frame(robot: str, role: str):
        from ..native_adapters.camera import frame as shared_frame
        try:
            content, content_type, metadata = await shared_frame(lab.native,robot,role)
            from .view_context import frames
            reference = frames(lab).remember(robot,role,content,metadata)
            return Response(content,media_type=content_type,headers={'X-Frame-Age-Ms':str(metadata['age_ms']),
                'X-Frame-Robot':robot,'X-Frame-Role':role,'X-Frame-Sequence':str(metadata['sequence']),
                **({'X-Frame-Ref':reference} if reference else {})})
        except (ValueError,OSError) as error:
            raise HTTPException(503,str(error)) from error


def install_station_route(api, lab):
    from .setup_views import install as install_setup_views
    install_setup_views(api,lab)
    @api.get('/api/lab/v1/station')
    async def station():
        import time
        store = getattr(lab,'memory_store',None)
        identifier = store.state('selected_session') if store else None
        session = await lab.snapshot(identifier) if identifier else None
        return {'overview':await lab.overview(),'session':session,'observed_at':time.time()}


def install_action_routes(api, lab, token, browser_auth=None):
    from .simulation_viewer import install as install_viewer
    install_viewer(api,token,browser_auth)
    @api.post('/api/lab/v1/control-sessions')
    async def manual_session(body: ManualSelection):
        from .manual import select
        return await select(lab,body.robot_id)

    @api.post("/api/lab/v1/select")
    async def select(body: Selection):
        return await lab.select(body.project_id, body.task_id)

    @api.post("/api/lab/v1/actions")
    async def action(body: ActionRequest):
        try:
            return await lab.action(body)
        except (KeyError, ValueError) as error:
            raise HTTPException(409, str(error)) from error

    @api.post("/api/lab/v1/stop/{robot}")
    async def stop(robot: str):
        if robot not in ("so101", "tank", "rosmaster"):
            raise HTTPException(404)
        return await lab.emergency_stop(robot)

    @api.websocket("/api/lab/v1/control/{identifier}")
    async def control(socket: WebSocket, identifier: str):
        import secrets
        origin = socket.headers.get("origin")
        expected = str(socket.url).replace("wss://", "https://").replace("ws://", "http://").split("/api/")[0]
        authorized = browser_auth.authorized('',socket.cookies.get('homebrain','')) if browser_auth else secrets.compare_digest(socket.cookies.get('homebrain',''),token)
        trusted = browser_auth.trusted(socket.url) if browser_auth else True
        if not trusted or origin != expected or not authorized:
            await socket.close(code=4403)
            return
        if browser_auth:
            socket.state.auth_expires=browser_auth.expires(socket.cookies.get('homebrain',''))
        await lab.controls.open(socket, await lab.snapshot(identifier))
