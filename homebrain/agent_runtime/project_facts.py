"""Read project-owned collection facts without routing routine guidance through a model."""


async def inspect(lab, session=None, field='next_action', view=None):
    target = (view or {}).get('task_id') or (session or {}).get('task_id') or 'station-setup'
    if (session or {}).get('project_id')!='smart-swarm' and not (view or {}).get('project_id')=='smart-swarm':
        target='station-setup'
    evidence = await lab.swarm.call('inspect',{'target':target,'field':field})
    if (session or {}).get('project_state',{}).get('operator',{}).get('task_kind')=='motor_demonstration':
        evidence['collection_scope']='motor_development'
    if field=='next_action':
        explanation=await lab.swarm.call('inspect',{'target':target,'field':'explanation'})
        operator=explanation['value']['operator']
        next_task=operator.get('next_eligible_task')
        card=await lab.swarm.call('task_card',{'target':next_task['task_id']}) if next_task else None
        from .guidance import recording_prerequisite
        evidence.update(next_eligible_task=next_task,task_card=card,instruction=explanation['value']['instruction'],
                        native_prerequisite=recording_prerequisite(session or {},operator,{}))
    return evidence


def message(kind, evidence):
    value=evidence['value']
    if kind=='collection':
        task=evidence.get('next_eligible_task')
        if not task:return evidence.get('instruction','')+' No next eligible collection task is currently reported by the project.'
        card=evidence['task_card']
        step=evidence.get('native_prerequisite') or value.get('label',value.get('action','Await project readback'))
        return f"Next recording: {card['title']} ({task['task_id']}). Unmet collection requirement: {task.get('coverage_gap') or task.get('reason')}. {task.get('reason','')} Current step: {step}."
    if kind=='setup':
        instructions=value['operator'].get('instructions',{})
        return value['instruction']+' '+ ' '.join(str(text) for text in instructions.values())
    if kind=='progress' and evidence.get('collection_scope'):
        value=value.get('source_groups',{}).get('scopes',{}).get(evidence['collection_scope'],value)
    import json
    return ('Project collection progress: ' if kind=='progress' else 'Selected project capture evidence: ')+json.dumps(value,ensure_ascii=False)
