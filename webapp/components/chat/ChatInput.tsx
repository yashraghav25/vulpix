'use client';

import { useState, useRef, useEffect } from 'react';
import { Paperclip, ArrowRight, X, Square } from 'lucide-react';

interface ChatInputProps {
  onSend: (message: string, file?: File) => void;
  onStop?: () => void;
  placeholder?: string;
  disabled?: boolean;
  message?: string;
  onMessageChange?: (message: string) => void;
}

export function ChatInput({
  onSend,
  onStop,
  placeholder = 'Ask anything about your data, e.g. "Balance this dataset and train a model"...',
  disabled = false,
  message = '',
  onMessageChange
}: ChatInputProps) {
  // Use controlled state from parent or internal state if not provided (but prefer controlled for this feature)
  // For simplicity, let's assume if onMessageChange is provided, we use the prop 'message'.
  // But hooks can't be conditional.
  // Let's make it fully controlled or uncontrolled with initial value?
  // User wants parent to set it.

  const [internalMessage, setInternalMessage] = useState('');

  // Decide which value to use
  const isControlled = onMessageChange !== undefined;
  const displayMessage = isControlled ? message : internalMessage;

  const handleChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    const val = e.target.value;
    if (isControlled) {
      onMessageChange(val);
    } else {
      setInternalMessage(val);
    }
  };

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Auto resize textarea (max 4 lines)
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;

    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 96)}px`;
  }, [displayMessage]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if ((!displayMessage.trim() && !selectedFile) || disabled) return;
    onSend(displayMessage.trim(), selectedFile || undefined);

    if (isControlled) {
      onMessageChange('');
    } else {
      setInternalMessage('');
    }

    setSelectedFile(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    // Submit on Enter, newline on Shift+Enter
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      const validTypes = ['.csv'];
      const fileExtension = '.' + file.name.split('.').pop()?.toLowerCase();

      if (!validTypes.includes(fileExtension)) {
        alert('Upload Error: Only CSV files are allowed.');
        e.target.value = '';
        return;
      }

      if (file.size > 1024 * 1024) {
        alert('Upload Error: File size exceeds the 1MB maximum limit.');
        e.target.value = '';
        return;
      }

      const reader = new FileReader();
      reader.onload = (event) => {
        const text = event.target?.result as string;
        // Fast row counting for small files (1MB is tiny enough to split in memory)
        const rowCount = text.split('\n').filter(row => row.trim().length > 0).length;

        if (rowCount > 10001) { // 10k data rows + 1 header
          alert(`Upload Error: Dataset contains ${rowCount} rows, which exceeds the 10,000 row limit.`);
          if (fileInputRef.current) fileInputRef.current.value = '';
          return;
        }

        setSelectedFile(file);
      };
      reader.readAsText(file);
    }
  };

  const handleAttachClick = () => {
    fileInputRef.current?.click();
  };

  const handleRemoveFile = () => {
    setSelectedFile(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  return (
    <div className="border-t border-neutral-200 bg-white p-4">
      <form onSubmit={handleSubmit} className="mx-auto max-w-4xl">
        <div className="rounded-2xl border border-neutral-300 bg-white p-4 shadow-sm">
          {/* File preview */}
          {selectedFile && (
            <div className="mb-3 flex items-center gap-2 px-3 py-2 bg-blue-50 border border-blue-200 rounded-lg">
              <Paperclip size={16} className="text-blue-600" />
              <span className="text-sm text-blue-900 flex-1 truncate">{selectedFile.name}</span>
              <button
                onClick={handleRemoveFile}
                className="p-1 hover:bg-blue-100 rounded transition-colors"
                type="button"
              >
                <X size={16} className="text-blue-600" />
              </button>
            </div>
          )}

          {/* Top Row */}
          <div className="flex items-start gap-3">
            <textarea
              ref={textareaRef}
              value={displayMessage}
              onChange={handleChange}
              onKeyDown={handleKeyDown}
              placeholder={placeholder}
              rows={1}
              disabled={disabled}
              className="flex-1 resize-none bg-transparent text-base text-neutral-900 placeholder:text-neutral-400 focus:outline-none"
            />

            {/* Send / Stop Button */}
            {disabled && onStop ? (
              <button
                type="button"
                onClick={onStop}
                className="flex h-10 w-10 items-center justify-center rounded-full text-neutral-700 hover:bg-neutral-100"
                aria-label="Stop generating"
              >
                <Square size={18} fill="currentColor" />
              </button>
            ) : (
              <button
                type="submit"
                disabled={(!displayMessage.trim() && !selectedFile) || disabled}
                className="flex h-10 w-10 items-center justify-center rounded-full text-neutral-700 hover:bg-neutral-100 disabled:opacity-40"
                aria-label="Send"
              >
                <ArrowRight size={22} />
              </button>
            )}
          </div>

          {/* Bottom Row */}
          <div className="mt-3">
            {/* Hidden file input */}
            <input
              ref={fileInputRef}
              type="file"
              accept=".csv"
              onChange={handleFileSelect}
              className="hidden"
            />

            <button
              type="button"
              onClick={handleAttachClick}
              disabled={disabled}
              className="inline-flex items-center gap-2 rounded-lg border border-neutral-300 px-3 py-1.5 text-sm text-neutral-700 hover:bg-neutral-100 disabled:opacity-50"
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
