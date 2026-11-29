"""Scene questions use the bound keyframe directly, without a text-model tool detour."""
import time
from .vision import inspect


async def answer(runtime, question, conversation, view):
    started = time.monotonic()
    yield {'type':'tool','tool':view['robot_id'].upper()+' '+view['camera_role']+' visual observation','state':'running'}
    result = await inspect(runtime,{'robot_id':view['robot_id'],'role':view['camera_role'],'question':question},view)
    message = view['robot_id'].upper()+' · '+view['camera_role']+': '+result.get('interpretation',result.get('reason','No authorized observation is available.'))
    if result.get('captured_unix_s_estimate'):
        message += ' Estimated capture '+time.strftime('%H:%M:%S UTC',time.gmtime(result['captured_unix_s_estimate']))+'. Exact exposure time is unavailable.'
    if result.get('uncertainty'):message += ' '+result['uncertainty']
    runtime.store.history(conversation,'assistant',message)
    yield {'type':'deferred' if result.get('deferred') else 'error' if result.get('available') is False else 'answer','text':message}
    yield {'type':'sources','sources':[{'tool':'authorized visual observation','result':result}]}
    yield {'type':'performance','route':'bound_keyframe_vision','complete_answer_s':time.monotonic()-started}
