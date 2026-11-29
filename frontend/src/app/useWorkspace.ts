import { useCallback, useEffect, useRef, useState } from 'react';
import { api, lab, type Session, type Task } from '@/lib/api';

export function useOverview() {
  const [overview, setOverview] = useState<any>(null);
  const [error, setError] = useState('');
  const refresh = useCallback(async () => {
    try { setOverview(await api(`${lab}/overview`)); }
    catch (failure) { setOverview(null); setError(String(failure)); }
  }, []);
  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 4000);
    return () => clearInterval(timer);
  }, [refresh]);
  return { overview, error, setError };
}

export function useTasks(project: string, group: string) {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [offset, setOffset] = useState(0);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState('');
  const cache = useRef(new Map<string, Task>());
  useEffect(() => setOffset(0), [project, group]);
  useEffect(() => {
    let active = true;
    const query = new URLSearchParams({project_id: project, offset: String(offset), limit: '50'});
    if (group) query.set('group', group);
    api(`${lab}/tasks?${query}`).then(data => {
      if (active) {
        setTasks(data.tasks); setTotal(data.total); setError('');
        data.tasks.forEach((task: Task) => cache.current.set(task.task_id, task));
      }
    }).catch(failure => { if (active) setError(String(failure)); });
    return () => { active = false; };
  }, [project, group, offset]);
  return { tasks, offset, setOffset, total, error, find: (id: string) => cache.current.get(id) };
}

export function useSession(storageKey = 'homebrain-session', eventName = 'homebrain-selected-session') {
  const [session, updateSession] = useState<Session | null>(null);
  const [loaded,setLoaded]=useState(false);
  const [error, setError] = useState('');
  const identity = useRef<string | null>(null);
  function setSession(value: Session | null, expected?: string) {
    if (expected !== undefined && identity.current !== expected) return;
    identity.current = value?.session_id || null;
    updateSession(value);
  }
  useEffect(() => {
    const saved = localStorage.getItem(storageKey);
    if (saved) {
      identity.current = saved;
      api<Session>(`${lab}/sessions/${saved}`).then(value => setSession(value, saved))
        .catch(() => {if (identity.current === saved) localStorage.removeItem(storageKey);}).finally(()=>setLoaded(true));
    }else setLoaded(true);
  }, []);
  useSessionPoll(session, identity, updateSession, setError);
  const retain = (value: Session) => {
    localStorage.setItem(storageKey, value.session_id);
    setError(''); setSession(value);
  };
  useEffect(() => {
    const select = (event: Event) => retain((event as CustomEvent).detail);
    window.addEventListener(eventName, select);
    return () => window.removeEventListener(eventName, select);
  }, []);
  return {session, setSession, retain, error,loaded};
}

function useSessionPoll(session: Session | null, identity: {current: string | null}, update: (value: Session) => void, error: (value: string) => void) {
  useEffect(() => {
    if (!session) return;
    let active = true;
    const id = session.session_id;
    const timer = setInterval(() => api<Session>(`${lab}/sessions/${id}`).then(value => {
      if (active && identity.current === id) update(value);
    }).catch(failure => {if (active && identity.current === id) error(String(failure));}), 1500);
    return () => {active = false; clearInterval(timer);};
  }, [session?.session_id]);
}

export function useAction(session: Session | null, setSession: (value: Session | null, expected?: string) => void, setError: (value: string) => void, storageKey = 'homebrain-session', inputProof?:()=>string|null) {
  const pending = useRef(false);
  const [busy, setBusy] = useState(false);
  async function act(action: string, args: any) {
    if (!session || pending.current) return;
    if(action==='start_recording'&&session.robot_id==='so101')window.dispatchEvent(new Event('homebrain-clear-control-inputs'));
    const fence={expected_native_generation:session.readiness.native_stop_generation,expected_input_epoch:inputProof?.()??session.readiness.input_epoch};
    pending.current = true; setBusy(true); setError('');
    try {
      const current = await api<Session>(`${lab}/sessions/${session.session_id}`);
      const result = await api(`${lab}/actions`, {
        action, project_id: current.project_id, session_id: current.session_id,
        target_id: current.task_id, expected_revision: current.revision,
        idempotency_key: crypto.randomUUID(), arguments: { ...args,
          ...(['enable_control', 'start_recording'].includes(action)
            ? fence : {}),
        },
      });
      if (['rejected', 'unknown'].includes(result.status)) setError(result.message);
      setSession(await api(`${lab}/sessions/${session.session_id}`), session.session_id);
      if (action === 'next_task' && localStorage.getItem(storageKey) === session.session_id) {
        setSession(null, session.session_id); localStorage.removeItem(storageKey);
      }
    } catch (failure) { setError(String(failure)); }
    finally { pending.current = false; setBusy(false); }
  }
  return { act, busy };
}

export function useTaskCard(session: Session | null) {
  const [task, setTask] = useState<Task | undefined>();
  useEffect(() => {
    setTask(undefined);
    let active = true;
    if (session) {
      const query = new URLSearchParams({project_id: session.project_id, task_id: session.task_id});
      api<Task>(`${lab}/task-card?${query}`).then(card => {if (active) setTask(card);}).catch(() => {});
    }
    return () => {active = false;};
  }, [session?.session_id]);
  return task;
}
