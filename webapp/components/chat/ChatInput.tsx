'use client';

import { useState, useRef, useEffect } from 'react';
import { Paperclip, ArrowRight } from 'lucide-react';

interface ChatInputProps {
  onSend: (message: string) => void;
  placeholder?: string;
  disabled?: boolean;
}

export function ChatInput({
  onSend,
  placeholder = 'Generate a dataset calculating the weather...',
  disabled = false,
}: ChatInputProps) {
  const [message, setMessage] = useState('');
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto resize textarea (max 4 lines)
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;

    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 96)}px`;
  }, [message]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!message.trim() || disabled) return;
    onSend(message.trim());
    setMessage('');
  };

  return (
    <div className="border-t border-neutral-200 bg-white p-4">
      <form onSubmit={handleSubmit} className="mx-auto max-w-4xl">
        <div className="rounded-2xl border border-neutral-300 bg-white p-4 shadow-sm">

          {/* Top Row */}
          <div className="flex items-start gap-3">
            <textarea
              ref={textareaRef}
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder={placeholder}
              rows={1}
              disabled={disabled}
              className="flex-1 resize-none bg-transparent text-base text-neutral-900 placeholder:text-neutral-400 focus:outline-none"
            />

            {/* Send Button */}
            <button
              type="submit"
              disabled={!message.trim() || disabled}
              className="flex h-10 w-10 items-center justify-center rounded-full text-neutral-700 hover:bg-neutral-100 disabled:opacity-40"
              aria-label="Send"
            >
              <ArrowRight size={22} />
            </button>
          </div>

          {/* Bottom Row */}
          <div className="mt-3">
            <button
              type="button"
              className="inline-flex items-center gap-2 rounded-lg border border-neutral-300 px-3 py-1.5 text-sm text-neutral-700 hover:bg-neutral-100"
            >
              <Paperclip size={16} />
              Attach files
            </button>
          </div>

        </div>
      </form>
    </div>
  );
}
