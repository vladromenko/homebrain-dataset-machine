import { api, lab, type Session } from '@/lib/api';

const tasks: Record<string, string> = {so101: 'so101-placement', tank: 'tank-docking', rosmaster: 'rosmaster-docking'};

export function blocksNewControl(session: Session | null) {
  return !!(session && (['enabled', 'starting', 'recording', 'saving', 'checking', 'incomplete','unknown'].includes(session.state)
    || session.recording.active || session.pending_work.length));
}

export async function prepareControl(robot: string, retain: (session: Session) => void) {
  if (!tasks[robot]) throw new Error('Unknown native robot');
  const session = await api<Session>(`${lab}/select`, {project_id: 'demonstrations', task_id: tasks[robot]});
  retain(session);
  if(robot==='so101')return;
  const result = await api(`${lab}/actions`, {action: 'prepare_session', project_id: session.project_id,
    session_id: session.session_id, target_id: session.task_id, expected_revision: session.revision,
    idempotency_key: crypto.randomUUID(), arguments: {}});
  if (['rejected', 'unknown'].includes(result.status)) throw new Error(result.message);
  retain(await api<Session>(`${lab}/sessions/${session.session_id}`));
}
