"""Reuse the native console's arm/base profile separation without changing limits."""


def channels(profiles):
    selected = [profile.removesuffix('_rgbd_lidar') for profile in profiles if isinstance(profile, str) and profile]
    return {'base': bool(selected) and all(profile in ('rosmaster_manual', 'rosmaster_dock') for profile in selected),
            'arm': bool(selected) and all(profile in ('rosmaster_manual', 'rosmaster_pick_place') for profile in selected)}


def mask(packet, entry):
    access = channels([entry.get('rosmaster_profile'), entry.get('state', {}).get('session_profile')])
    result = {key: packet[key] for key in ('drive', 'arm', 'pitch', 'roll', 'grip', 'slow') if key in packet}
    if not access['base']:
        result['drive'] = [0, 0, 0]
    if not access['arm']:
        result.update(arm=[0, 0, 0], pitch=0, roll=0, grip=0)
    return result
