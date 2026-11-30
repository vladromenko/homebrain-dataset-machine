"""Current image warnings are transient; unverified registration remains blocked."""

REFERENCE_RECHECK=('The C920 workspace references require recheck. '
                   'Keep pickup, release and fixed references visible, then recheck the workspace.')


def reconcile(events,status):
    ready=status.get('state')=='Ready';scene=status.get('scene',{})
    if ready:events.resolve('camera_missing')
    if not ready or not scene.get('quality',{}).get('dark'):events.resolve('dark_view')
    outdated=any(event['key']=='viewpoint_changed' and event['text']!=REFERENCE_RECHECK for event in events.pending())
    if outdated:
        events.resolve('viewpoint_changed')
        if not scene.get('geometry_valid'):events.emit('viewpoint_changed',REFERENCE_RECHECK,1,0)
