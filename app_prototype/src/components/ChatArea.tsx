import { useEffect, useRef, useState } from 'react';
import { Cpu } from 'lucide-react';
import type { ChatMessage } from '../types/hardware';

interface ChatAreaProps {
  messages: ChatMessage[];
  pending?: { text: string; startedAt: number; command: boolean };
  error?: string;
}

function seconds(ms: number) {
  return `${(ms / 1000).toFixed(1)} s`;
}

function RunningTime({ startedAt }: { startedAt: number }) {
  const [elapsed, setElapsed] = useState(() => performance.now() - startedAt);
  useEffect(() => {
    const timer = window.setInterval(() => setElapsed(performance.now() - startedAt), 100);
    return () => window.clearInterval(timer);
  }, [startedAt]);
  return <span>{seconds(elapsed)} elapsed</span>;
}

export function ChatArea({ messages, pending, error }: ChatAreaProps) {
  const scroller = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const element = scroller.current;
    if (element) element.scrollTop = element.scrollHeight;
  }, [messages, pending, error]);

  return (
    <div ref={scroller} className="flex-1 overflow-y-auto px-4 py-8 sm:px-10">
      <div className="mx-auto max-w-4xl space-y-6">
        {!messages.length && (
          <div className="mt-20 text-center">
            <Cpu className="mx-auto mb-4 size-8 text-cyan-400" />
            <h1 className="mb-2 text-xl font-semibold">Hardware Copilot</h1>
            <p className="text-sm text-slate-400">Ask a firmware question about this project’s board.</p>
          </div>
        )}
        {messages.map(message => (
          <div key={message.id} className={`flex ${message.sender === 'user' ? 'justify-end' : ''}`}>
            <div className={`min-w-0 rounded-2xl border border-white/[0.08] px-4 py-3 ${
              message.sender === 'user' ? 'max-w-[85%] bg-[#141b25]' : 'w-full bg-[#10161f]'
            }`}>
              <div className="mb-1 font-mono text-[11px] text-slate-400">
                {message.sender === 'user' ? 'You' : message.command ? 'Context' : 'Hardware Copilot'} · {message.timestamp}
                {message.elapsedMs !== undefined && <> · {seconds(message.elapsedMs)} elapsed</>}
                {message.model && <> · {message.model}</>}
              </div>
              <div className="whitespace-pre-wrap wrap-anywhere text-sm leading-relaxed">{message.content}</div>
              {!!message.sources?.length && (
                <details className="mt-3 font-mono text-xs text-cyan-300">
                  <summary className="cursor-pointer">Retrieved sources ({message.sources.length})</summary>
                  <ul className="mt-1 space-y-1 pl-4 text-slate-300">
                    {message.sources.map(source => <li key={source}>{source}</li>)}
                  </ul>
                </details>
              )}
              {message.sources?.length === 0 && (
                <p className="mt-3 font-mono text-xs text-slate-400">No indexed sources retrieved</p>
              )}
            </div>
          </div>
        ))}
        {pending && (
          <div className="rounded-2xl border border-white/[0.08] bg-[#10161f] px-4 py-3">
            <div className="mb-1 font-mono text-[11px] text-cyan-400">
              {pending.command ? 'Context' : 'Hardware Copilot'} · <RunningTime startedAt={pending.startedAt} />
            </div>
            <div className="whitespace-pre-wrap wrap-anywhere text-sm leading-relaxed">
              {pending.text || (pending.command ? 'Running command…' : 'Waiting for the local model…')}
            </div>
          </div>
        )}
        {error && <p role="alert" className="rounded-lg bg-amber-950/30 p-3 text-sm text-amber-300">{error}</p>}
      </div>
    </div>
  );
}
