export async function api<T = any>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const response = await fetch(path, { credentials: 'same-origin',
    method: body === undefined ? 'GET' : 'POST',
    headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body), signal });
  const data = await response.json();
  if (!response.ok) throw new Error(response.status === 401 ? 'Session expired. Reopen Homebrain from the Mac icon or pair this device again.' : data.detail || data.error || 'Request failed');
  return data;
}
export const lab = '/api/lab/v1';
export type { SessionSnapshot as Session, TaskCard as Task } from './generated';
