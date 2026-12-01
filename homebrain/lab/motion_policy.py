"""Read the existing native authority; no Homebrain motion policy is persisted."""
import asyncio
import httpx

MOBILE = ('rosmaster','tank')
CONTRACT = 'homebrain.motion-policy.v1'


def unknown(robot):
    return {'motion_allowed':False,'state':'unavailable','source':'native_policy_unavailable',
        'reason':robot.upper()+' native motion policy is unavailable. Physical motion is inhibited; stationary sensors remain available.',
        'stationary_capture_allowed':True,'requires_explicit_enable':True}


def native_row(data, robot):
    row=data.get('robots',{}).get(robot) if isinstance(data.get('robots'),dict) else None
    if (not isinstance(row,dict) or type(row.get('motion_allowed')) is not bool
            or row.get('state') not in ('charging','released')
            or row['motion_allowed'] and row['state']!='released'):
        return unknown(robot)
    if not row['motion_allowed'] and (not isinstance(row.get('reason'),str) or not row['reason'].strip()):
        return unknown(robot)
    return dict(row)


async def snapshot(lab):
    try:
        data=await asyncio.wait_for(lab.native.request('explorer','/api/lab/motion-policy'),timeout=1)
        if not isinstance(data,dict) or data.get('contract_version')!=CONTRACT:
            raise ValueError('Unsupported native motion policy')
    except (AttributeError,OSError,TimeoutError,ValueError,httpx.HTTPError):
        data={}
    return {'contract_version':CONTRACT,'source':'Explorer /api/lab/motion-policy',
        'robots':{robot:native_row(data,robot) for robot in MOBILE}}


async def reason(lab, robot):
    if robot not in MOBILE:return None
    policy=(await snapshot(lab))['robots'][robot]
    return None if policy['motion_allowed'] else policy.get('reason') or robot.upper()+' motion is unavailable under native policy.'


async def require_motion(lab, robot):
    message=await reason(lab,robot)
    if message:raise PermissionError(message)
