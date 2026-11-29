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
  const [session, setSession] = useState<Session | null>(null);
  const [error, setError] = useState('');
  useEffect(() => {
    const saved = localStorage.getItem(storageKey);
    if (saved) api<Session>(`${lab}/sessions/${saved}`).then(setSession)
      .catch(() => localStorage.removeItem(storageKey));
  }, []);
  useEffect(() => {
    if (!session) return;
    const timer = setInterval(() => api<Session>(`${lab}/sessions/${session.session_id}`)
      .then(setSession).catch(failure => setError(String(failure))), 1500);
    return () => clearInterval(timer);
  }, [session?.session_id]);
  const retain = (value: Session) => {
    localStorage.setItem(storageKey, value.session_id);
    setSession(value);
  };
  useEffect(() => {
    const select = (event: Event) => retain((event as CustomEvent).detail);
    window.addEventListener(eventName, select);
    return () => window.removeEventListener(eventName, select);
  }, []);
  return { session, setSession, retain, error };
}

export function useAction(session: Session | null, setSession: (value: Session | null) => void, setError: (value: string) => void, storageKey = 'homebrain-session', inputProof?:()=>string|null) {
  const pending = useRef(false);
  const [busy, setBusy] = useState(false);
  async function act(action: string, args: any) {
    if (!session || pending.current) return;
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
      setSession(await api(`${lab}/sessions/${session.session_id}`));
      if (action === 'next_task') {
        setSession(null); localStorage.removeItem(storageKey);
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
