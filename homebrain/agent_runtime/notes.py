"""Explicit operator note requests; model tools cannot write or delete memory."""
import json
import re
from typing import Literal
from pydantic import BaseModel, Field
from ..memory_context import attach, initialize, supersede
from .context_scope import robot_device


class MemoryIntent(BaseModel):
    operation: Literal['remember', 'correct', 'forget']
    text: str = Field(default='', max_length=2000)
    identifier: int | None = Field(default=None, ge=1)
    scope: Literal['lab', 'preference', 'project', 'task', 'device'] = 'lab'


def parse(text):
    remember = re.fullmatch(r'(?:please\s+)?remember(?:\s+that)?(?:\s+for\s+(this\s+(?:robot|project|task)))?\s*:?\s+(.+)',text.strip(),re.I|re.S)
    if remember:
        scope = {'this robot':'device', 'this project':'project', 'this task':'task'}.get(re.sub(r'\s+',' ',remember[1] or '').lower(),'lab')
        if scope=='lab' and re.match(r'I\s+(?:prefer|like|want)\b',remember[2],re.I):scope = 'preference'
        return MemoryIntent(operation='remember',text=remember[2].strip(),scope=scope)
    change = re.fullmatch(r'(?:please\s+)?(correct|forget)\s+note\s+(\d+)(?:\s*:\s*(.+))?',text.strip(),re.I|re.S)
    if change:
        return MemoryIntent(operation=change[1].lower(),identifier=int(change[2]),text=(change[3] or '').strip())
    return None


def selected_note(store, identifier, session):
    initialize(store)
    with store.db() as db:
        row = db.execute('''SELECT m.*,e.project_id,e.device_id,e.dependencies FROM memory m
            LEFT JOIN memory_evidence e ON e.memory_id=m.id WHERE m.id=?''',(identifier,)).fetchone()
    if row is None:raise ValueError('That note no longer exists.')
    note = dict(row);task = json.loads(note['dependencies'] or '{}').get('task_id')
    if note['project_id'] not in (None,session.get('project_id')) or note['device_id'] not in (None,robot_device(session)) or task not in (None,session.get('task_id')):
        raise PermissionError('Open the project, robot and task shown on that note before changing it.')
    return note


def apply(store, intent, session):
    if intent.operation in ('correct','forget') and intent.identifier is None:raise ValueError('Choose the note to change.')
    old = selected_note(store,intent.identifier,session) if intent.identifier else None
    if intent.operation == 'forget':
        store.forget(intent.identifier)
        store.audit('operator_memory_forgotten',{'id':intent.identifier})
        return {'message':f'Forgot note {intent.identifier}. Native state and procedures are unchanged.'}
    if not intent.text:raise ValueError('Include the corrected note after a colon.')
    scope = old['scope'] if old else intent.scope
    project = old['project_id'] if old else session.get('project_id') if scope in ('project','task') else None
    device = old['device_id'] if old else robot_device(session) if scope=='device' else None
    dependencies = json.loads(old['dependencies'] or '{}') if old else {'task_id':session.get('task_id')} if scope=='task' else {}
    if scope in ('project','task') and not project or scope=='device' and not device or scope=='task' and not dependencies.get('task_id'):
        raise ValueError('Select the note’s project, robot or task first.')
    identifier = store.remember(scope,intent.text,'explicit_operator_note')
    attach(store,identifier,project=project,device=device,verification='operator_confirmed_note',confidence=1,dependencies=dependencies)
    if old:supersede(store,old['id'],identifier)
    label = ' · '.join(str(value) for value in (scope,project,device,dependencies.get('task_id')) if value)
    store.audit('operator_memory_saved',{'id':identifier,'scope':label,'supersedes':intent.identifier})
    return {'message':f'Saved note {identifier} · {label}: {intent.text} You can say “Correct note {identifier}: …” or “Forget note {identifier}”. This is an operator note, not live robot state.',
            'sources':[{'tool':'operator memory','result':{'id':identifier,'scope':label,'verification':'operator_confirmed_note'}}]}


async def execute(runtime, text, selection, view_context=None):
    intent = parse(text)
    if intent is None:return None
    from .context_scope import information
    session = information({},view_context) if view_context is not None else await runtime.lab.snapshot(selection) if selection else {}
    return apply(runtime.store,intent,session)
