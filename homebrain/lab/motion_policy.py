"""The local charging restriction can only narrow native physical authority."""
MOBILE = ('rosmaster','tank')


def reason(config, robot):
    inhibited=config.get('motion_inhibited_robots',())
    if not isinstance(inhibited,(list,tuple)) or any(value not in MOBILE for value in inhibited):
        inhibited=MOBILE
    if robot in MOBILE and robot in inhibited:
        return robot.upper()+' is charging. Physical motion is inhibited; sensors and stationary technical recording remain available.'
    return None


def require_motion(config, robot):
    message=reason(config,robot)
    if message:
        raise PermissionError(message)


def snapshot(config):
    return {'source':'Homebrain local physical restriction; native authority remains independent',
            'robots':{robot:{'motion_allowed':reason(config,robot) is None,
                             'state':'charging' if reason(config,robot) else 'native_authority_required',
                             'reason':reason(config,robot)} for robot in MOBILE}}
