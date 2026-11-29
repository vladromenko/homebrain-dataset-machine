"""Private runtime tools and authenticated durable conversation stream."""
import json
import httpx
from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from .tools import invoke
from ..lab.contracts import ViewContext


class Chat(BaseModel):
    model_config = ConfigDict(extra='forbid')
    text: str = Field(min_length=1, max_length=4000)
    conversation: str = Field(default='operator', pattern=r'^[a-zA-Z0-9_-]{1,64}$')
    selection: str | None = None
    view_context: ViewContext | None = None
    intent_token: str | None = Field(default=None,pattern=r'^[a-f0-9]{32}$')


class Tool(BaseModel):
    model_config = ConfigDict(extra='forbid')
    request_id: str = Field(pattern=r'^[a-f0-9]{32}$')
    tool: str
    arguments: dict = {}


def install(app, runtime, adapters):
    runtime.adapters = adapters
    from .intent_fence import install as install_intents
    install_intents(app,runtime)
    from .inference import install as install_inference
    install_inference(app, runtime)
    from .background import install as install_background
    install_background(app,runtime)
    from ..lab.view_context import install as install_view, resolve
    install_view(app,runtime)
    @app.post('/api/lab/v1/chat')
    async def chat(body: Chat):
        try:view = await resolve(runtime.lab,body.view_context,body.selection) if body.view_context else None
        except (ValueError,PermissionError,KeyError) as error:raise HTTPException(409,str(error)) from error
        async def stream():
            async for event in runtime.answer(body.text, body.conversation, body.selection,view,body.intent_token):
                yield json.dumps(event)+'\n'
        return StreamingResponse(stream(), media_type='application/x-ndjson')

    @app.post('/api/lab/v1/agent/tool')
    async def tool(body: Tool):
        try:
            return await invoke(runtime, body.request_id, body.tool, body.arguments, adapters)
        except (PermissionError, ValueError, KeyError) as error:
            raise HTTPException(403, str(error)) from error
        except (OSError,TimeoutError,httpx.HTTPError) as error:
            raise HTTPException(503,'Native evidence unavailable: '+str(error)) from error
