"""Existing native STOP has priority over common audit persistence and page lifetime."""
import asyncio
import logging
import time


def record(journal, robot, requested_ns, result, error):
    try:
        intent={'robot_id':robot,'requested_monotonic_ns':requested_ns,'persisted_after_native_dispatch':True}
        journal.event(None,'independent_stop_intent',0,intent)
        kind='independent_stop_unknown' if error else 'independent_stop_acknowledgement'
        journal.event(None,kind,0,{**intent,**({'error':error} if error else {'native':result})})
    except Exception:
        logging.getLogger(__name__).exception('STOP audit persistence failed; native dispatch and result remain authoritative')


def schedule(lab, robot, requested_ns, result=None, error=None):
    task=asyncio.create_task(asyncio.to_thread(record,lab.journal,robot,requested_ns,result,error))
    lab.workers.add(task);task.add_done_callback(lab.workers.discard)


async def dispatch(lab, robot):
    requested_ns=time.monotonic_ns()
    try:result=await lab.native.stop(robot)
    except Exception as error:
        schedule(lab,robot,requested_ns,error=str(error)[:1000]);raise
    schedule(lab,robot,requested_ns,result=result)
    return result
