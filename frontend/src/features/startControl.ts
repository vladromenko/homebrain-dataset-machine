import { api, lab, type Session } from '@/lib/api';
import {releaseControlEditor} from './controlEditor';

export async function startControl(robot: string, current: Session | null, callbacks: any, signal: AbortSignal) {
  releaseControlEditor();
  focused(signal);
  let session = current?.permitted_actions.includes('enable_control') ? current :
    await api<Session>(`${lab}/control-sessions`, {robot_id: robot}, signal);
  callbacks.retain(session);
  session = await api<Session>(`${lab}/sessions/${session.session_id}`, undefined, signal);
  const generation = session.readiness.native_stop_generation;
  if (!Number.isInteger(generation)) throw new Error('Native control is unavailable. Check the device connection.');
  callbacks.phase('Checking devices…');
  if (!session.permitted_actions.includes('enable_control')) throw new Error('This attempt needs review before control can start. Open the retained task.');
  callbacks.phase('Connecting control…');
  await waitFor(() => !!callbacks.ready(), signal);
  focused(signal);
  const epoch = callbacks.ready();
  callbacks.phase('Starting control…');
  await operation(session, 'enable_control', {expected_native_generation: generation, expected_input_epoch: epoch,
    ...(robot==='so101'?{input_mode:callbacks.inputMode||session.project_state.input_mode||'manual'}:{})}, signal);
  callbacks.retain(await api<Session>(`${lab}/sessions/${session.session_id}`, undefined, signal));
}

export async function recordFromControl(session: Session, callbacks: any, signal: AbortSignal) {
  releaseControlEditor();
  focused(signal);
  const generation = session.readiness.native_stop_generation;
  if(typeof generation!=='number'||!Number.isInteger(generation))throw new Error('Fresh native control status is required before Record.');
  await waitFor(() => !!callbacks.ready(),signal);
  const proof = {expected_native_generation:generation,expected_input_epoch:callbacks.ready()};
  if (session.project_state.control_only) {
    await operation(session,'prepare_recording',{...proof,...(callbacks.datasetChoice?{dataset_choice:callbacks.datasetChoice}:{})},signal);
    session = await api<Session>(`${lab}/sessions/${session.session_id}`,undefined,signal);
    const handover=session.project_state.control_handover as any;
    if(handover?.from_generation===generation && handover.to_generation===generation+1) proof.expected_native_generation=handover.to_generation;
    callbacks.retain(session);
  }
  focused(signal);
  await operation(session,'start_recording',proof,signal);
  callbacks.retain(await api<Session>(`${lab}/sessions/${session.session_id}`,undefined,signal));
}

export async function operation(session: Session, action: string, arguments_: any, signal?: AbortSignal) {
  if(['enable_control','start_recording'].includes(action))releaseControlEditor();
  let result = await api(`${lab}/actions`, {action, project_id: session.project_id, session_id: session.session_id,
    target_id: session.task_id, expected_revision: session.revision, idempotency_key: crypto.randomUUID(), arguments: arguments_}, signal);
  const operationId = result.operation_id;
  const deadline = Date.now() + 20000;
  while (result.status === 'pending' && Date.now() < deadline) {
    await delay(signal);
    result = await api(`${lab}/operations/${operationId}`, undefined, signal);
  }
  if(result.status==='pending')throw new Error('Native operation is still pending. No request was repeated. Await authoritative status before another action.');
  if (result.status !== 'accepted') throw new Error(result.message || 'Control request needs native reconciliation. No request was repeated.');
}

function focused(signal: AbortSignal) {
  signal.throwIfAborted();
  if (document.hidden || !document.hasFocus() || document.querySelector('[role=dialog]')) throw new Error('Control cancelled. Keep this page focused and press Start control again.');
}

async function waitFor(ready: () => boolean, signal: AbortSignal) {
  const deadline = Date.now() + 8000;
  while (!ready() && Date.now() < deadline) {focused(signal); await delay(signal);}
  if (!ready()) throw new Error('Control link is unavailable. Close another control tab and retry.');
}

async function delay(signal?: AbortSignal) {
  signal?.throwIfAborted();
  await new Promise(resolve => setTimeout(resolve, 100));
  signal?.throwIfAborted();
}
