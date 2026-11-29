"""Task semantics select guidance; action-list order never assigns a next task."""


def next_step(session):
    state = session.get('state')
    if session.get('pending_work') or state in ('starting', 'saving', 'checking'):
        return 'Wait for the bound native operation to finish. Its receipt will reconcile automatically; do not repeat Start.'
    if state in ('unknown', 'incomplete'):
        return 'Use Reconcile and inspect the retained native receipt before selecting a new attempt. Start must not be repeated.'
    if session.get('blockers'):
        return 'Resolve: '+'; '.join(session['blockers'])
    if state == 'selected':
        return 'Prepare the selected task, inspect its required sources and scene, then explicitly enable control.'
    if state == 'prepared':
        return 'Press Start control after checking the selected control mode and motion area. Recording is optional.'
    if state == 'enabled':
        if session.get('project_state', {}).get('control_only'):
            return 'Manual control is active without a dataset. Use Record only when you intend to save a demonstration.'
        return 'Check the required camera views and scene, then press Start recording for this attempt.'
    if state == 'recording':
        return 'Perform the announced demonstration, then press Finish recording when this attempt ends.'
    if state == 'saved':
        return 'Inspect the saved native result and validation report, then confirm only the outcome you directly observed.'
    if state == 'needs_review':
        return 'Review the retained result and exact validation report. Resolve an unknown validation or deliberately select a new attempt.'
    if state in ('reviewed', 'complete', 'completed', 'stopped'):
        return 'Review the retained attempt, then select the next task explicitly when you are ready.'
    return 'Inspect the current native receipt and task instruction. No semantic next step is verified for this state.'


def project(session, operator):
    recommendation = operator.get('recommended_action') or {}
    label = recommendation.get('label') or recommendation.get('action') or 'Await the project readback'
    reason = recommendation.get('blocked_reason') or operator.get('blocked_reason')
    prerequisites = recommendation.get('prerequisites') or []
    details = (' '+str(reason)) if reason else ''
    if prerequisites:
        details += ' Required: '+'; '.join(str(value) for value in prerequisites)+'.'
    return session.get('instruction', '')+' Next: '+label+'.'+details
