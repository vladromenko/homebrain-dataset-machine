"""Native contract data for inert, outbound-network-denied tests only."""


def policy(states=None):
    states=states or {'tank':'released','rosmaster':'released'}
    return {'contract_version':'homebrain.motion-policy.v1','robots':{robot:{
        'state':state,'motion_allowed':state=='released','source':'synthetic_test',
        'reason':'Charging: physical motion inhibited; explicit release requires charging cables removed.'
            if state=='charging' else 'Explicit native enable permitted.',
        'stationary_capture_allowed':True,'requires_explicit_enable':True} for robot,state in states.items()}}
