import { useRef, useState } from 'react';
import { ArrowUp } from 'lucide-react';

interface MessageInputProps {
  onSendMessage: (text: string) => void;
  busyLabel?: string;
}

const commands = [
  { name: '/add', insert: '/add ESP32.pdf', description: 'Index a PDF from RAG/datasheets' },
  { name: '/code', insert: '/code RAG/demo/esp32_pwm', description: 'Index C files from a repository folder' },
  { name: '/list', insert: '/list', description: 'Show indexed sources for this board' },
  { name: '/remember', insert: '/remember ', description: 'Save a confirmed board fact as key=value' },
];

export function MessageInput({ onSendMessage, busyLabel }: MessageInputProps) {
  const [input, setInput] = useState('');
  const [showCommands, setShowCommands] = useState(false);
  const editor = useRef<HTMLTextAreaElement>(null);
  const prefix = /^\/[a-z]*$/i.test(input) ? input.toLowerCase() : '/';
  const suggestions = commands.filter(command => command.name.startsWith(prefix));
  const menuOpen = showCommands && !busyLabel && suggestions.length > 0;

  function submit() {
    if (busyLabel || !input.trim()) return;
    onSendMessage(input.trim());
    setInput('');
    setShowCommands(false);
  }

  return (
    <form className="shrink-0 px-4 pb-4 sm:px-10" onSubmit={event => {
      event.preventDefault();
      submit();
    }} onKeyDown={event => {
      if (event.key === 'Escape' && menuOpen) {
        event.preventDefault();
        setShowCommands(false);
        editor.current?.focus();
      }
    }} onBlur={event => {
      if (!event.currentTarget.contains(event.relatedTarget)) setShowCommands(false);
    }}>
      <div className="relative mx-auto max-w-4xl">
        {menuOpen && (
          <div id="context-commands" role="group" aria-label="Context commands"
            className="absolute bottom-full z-10 mb-2 w-full max-w-sm rounded-xl border border-white/10 bg-[#141b25] p-1 shadow-xl">
            {suggestions.map(command => (
              <button type="button" key={command.name}
                className="flex w-full items-baseline gap-3 rounded-lg px-3 py-2 text-left hover:bg-white/10 focus-visible:bg-white/10"
                onClick={() => {
                  setInput(command.insert);
                  setShowCommands(false);
                  editor.current?.focus();
                }}>
                <span className="font-mono text-sm text-cyan-300">{command.name}</span>
                <span className="text-xs text-slate-300">{command.description}</span>
              </button>
            ))}
          </div>
        )}
        <div className="flex items-end gap-2 rounded-2xl border border-white/10 bg-[#141b25] p-3 shadow-2xl focus-within:border-cyan-500/50">
          <textarea ref={editor} rows={2} value={input} onChange={event => {
            setInput(event.target.value);
            setShowCommands(/^\/[a-z]*$/i.test(event.target.value));
          }} aria-label="Message" placeholder="Ask a firmware question or type / for commands…"
            onKeyDown={event => {
              if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault();
                submit();
              }
            }}
            className="min-w-0 flex-1 resize-y bg-transparent px-1 text-sm text-slate-100 placeholder-slate-400 focus:outline-none" />
          <button type="button" aria-label="Context commands" aria-expanded={menuOpen}
            disabled={!!busyLabel} onClick={() => setShowCommands(!menuOpen)} className="rounded-md px-2 py-1 font-mono text-sm text-cyan-300 hover:bg-white/10 disabled:opacity-30">
            /
          </button>
          <button type="submit" aria-label="Send message" disabled={!!busyLabel || !input.trim()}
            className="flex size-8 shrink-0 items-center justify-center rounded-full bg-white text-slate-950 disabled:opacity-30">
            <ArrowUp className="size-4" />
          </button>
        </div>
        <p role="status" className="px-2 pt-2 font-mono text-[11px] text-slate-400">
          {busyLabel ?? 'Enter to send · Shift+Enter for a new line'}
        </p>
      </div>
    </form>
  );
}
