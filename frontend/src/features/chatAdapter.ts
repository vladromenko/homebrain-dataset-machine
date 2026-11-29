import { type ChatModelAdapter, type ChatModelRunOptions, type ChatModelRunResult } from '@assistant-ui/react';
import { lab } from '@/lib/api';
import { speak } from '@/lib/speech';
import {operatorIntent} from './operatorIntent';

async function* events(response: Response) {
  if (!response.ok || !response.body) throw new Error('Assistant connection unavailable');
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '', finished = false;
  while (!finished) {
    const chunk = await reader.read(); finished = chunk.done;
    buffer += decoder.decode(chunk.value, { stream: !finished });
    const lines = buffer.split('\n'); buffer = lines.pop() || '';
    for (const line of lines.filter(Boolean)) yield JSON.parse(line);
  }
  if (buffer.trim()) yield JSON.parse(buffer);
}

export function chatAdapter(context: any, voice: any, setSources: (sources: any[]) => void,utterance?:any): ChatModelAdapter {
  return { async *run({ messages, abortSignal }: ChatModelRunOptions): AsyncGenerator<ChatModelRunResult, void> {
    const parts = messages[messages.length - 1].content as ReadonlyArray<{type: string; text?: string}>;
    const text = parts.filter(part => part.type === 'text').map(part => part.text || '').join(' ');
    const speech=utterance?.current?.text===text?utterance.current:null;
    if(utterance)utterance.current=null;
    const fence=speech||await operatorIntent(context.current);
    const response = await fetch(`${lab}/chat`, {
      method: 'POST', credentials: 'same-origin', signal: abortSignal,
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({text, conversation:'operator',selection:context.current?.session?.session_id||null,
        view_context:fence.view_context,intent_token:fence.intent_token}),
    });
    let answer = '';
    setSources([]);
    for await (const event of events(response)) {
      if (event.type === 'answer') answer += event.text;
      if (event.type === 'sources') setSources(event.sources);
      if (event.type === 'tool') yield {content: [{type: 'text', text: answer || `Checking evidence · ${event.tool}…`}]};
      if (answer) yield {content: [{type: 'text', text: answer}]};
    }
    if (voice.current && answer) await speak(answer);
  }};
}
