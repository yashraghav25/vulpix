'use client';

import { Message } from '@/lib/types';
import Image from 'next/image';
import { DatasetCard, ArtifactCard } from './DatasetArtifactCards';
import { ExternalLink, Paperclip } from 'lucide-react';
import { useState, useEffect, useRef } from 'react';

interface MessageBubbleProps {
  message: Message;
  isLoading?: boolean;
}

export function MessageBubble({ message, isLoading = false }: MessageBubbleProps) {
  const isUser = message.role === 'user';
  const isAssistant = message.role === 'assistant';

  return (
    <div className={`flex gap-4 ${isUser ? 'justify-end' : 'justify-start'} mb-6`}>
      {/* Assistant Avatar (left side) */}
      {isAssistant && (
        <div className="shrink-0 w-8 h-8 rounded-lg bg-linear-to-br ">
          <Image
            src="/genuity-favicon.png"
            alt="Vulpix"
            width={24}
            height={24}
            className="object-contain"
          />
        </div>
      )}

      <div className={`flex flex-col gap-2 ${isUser ? 'items-end' : 'items-start'} max-w-[70%]`}>
        {/* Dataset preview above user message (GPT-like UI) */}
        {isUser && message.datasets && message.datasets.length > 0 && (
          <div className="w-full space-y-2">
            {message.datasets.map((dataset) => (
              <div
                key={dataset.id}
                className="flex items-center gap-2 px-3 py-2 bg-violet-100 border border-violet-200 rounded-lg"
              >
                {dataset.status === 'uploading' ? (
                   <div className="w-4 h-4 border-2 border-violet-600 border-t-transparent rounded-full animate-spin" />
                ) : dataset.status === 'error' ? (
                   <ExternalLink size={16} className="text-red-500" />
                ) : (
                   <Paperclip size={16} className="text-violet-600" />
                )}
                
                <span className="text-sm text-violet-900 flex-1 truncate">
                    {dataset.name} 
                    {dataset.status === 'uploading' && ' (Uploading...)'}
                    {dataset.status === 'error' && ' (Upload Failed)'}
                </span>
                
                {dataset.status !== 'uploading' && dataset.status !== 'error' && (
                    <a
                      href={dataset.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-violet-600 hover:text-violet-800"
                      title="View dataset"
                    >
                      <ExternalLink size={14} />
                    </a>
                )}
              </div>
            ))}
          </div>
        )}

      {/* Message Content */}
      <div
        className={`max-w-[70%] ${
          isUser
            ? 'bg-violet-600 text-white rounded-2xl rounded-tr-sm px-4 py-3 shadow-sm'
            : 'bg-neutral-100 text-neutral-800 rounded-2xl rounded-tl-sm px-4 py-3'
        }`}
      >
        {isLoading ? (
          <div className="flex items-center gap-2">
            <div className="flex gap-1">
              <div className="w-2 h-2 bg-neutral-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
              <div className="w-2 h-2 bg-neutral-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
              <div className="w-2 h-2 bg-neutral-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
            </div>
            <span className="text-sm text-neutral-500">Synthesizing 10,000 rows...</span>
          </div>
        ) : (
          <>
            <TypewriterContent content={message.content} animate={!!message.animate} />
            
            {/* Datasets Section */}
            {message.datasets && message.datasets.length > 0 && (
              <div className="mt-4 space-y-2">
                <h4 className="text-xs font-semibold text-neutral-600 uppercase tracking-wide">Datasets</h4>
                {message.datasets.map((dataset) => (
                  <DatasetCard key={dataset.id} dataset={dataset} />
                ))}
              </div>
            )}
            
            {/* Artifacts Section */}
            {message.artifacts && message.artifacts.length > 0 && (
              <div className="mt-4 space-y-2">
                <h4 className="text-xs font-semibold text-neutral-600 uppercase tracking-wide">Artifacts</h4>
                {message.artifacts.map((artifact) => (
                  <ArtifactCard key={artifact.id} artifact={artifact} />
                ))}
              </div>
            )}
          </>
        )}
      </div>
      </div>

      {/* User Avatar (right side) */}
      {isUser && (
        <div className="shrink-0 w-8 h-8 rounded-full bg-linear-to-br from-violet-500 to-fuchsia-500 flex items-center justify-center text-white text-xs font-semibold shadow-sm">
          JD
        </div>
      )}
    </div>
  );
}

function TypewriterContent({ content, animate }: { content: string; animate: boolean }) {
  return (
      <div className="text-sm font-body whitespace-pre-wrap wrap-break-word">
         {animate ? (
             <TypewriterInner content={content} />
         ) : content}
      </div>
  );
}

function TypewriterInner({ content }: { content: string }) {
    const [text, setText] = useState('');
    const index = useRef(0);

    useEffect(() => {
        index.current = 0;
        setText('');
        
        const intervalId = setInterval(() => {
            if (index.current < content.length) {
                // Use charAt to handle characters safely
                const char = content.charAt(index.current);
                setText((prev: string) => prev + char);
                index.current++;
            } else {
                clearInterval(intervalId);
            }
        }, 10); // Adjust speed here: lower is faster

        return () => clearInterval(intervalId);
    }, [content]);

    return <>{text}</>;
}
