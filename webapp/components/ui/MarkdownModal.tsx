'use client';

import React, { useEffect, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import { X, Loader2 } from 'lucide-react';

import remarkGfm from 'remark-gfm';

interface MarkdownModalProps {
  isOpen: boolean;
  onClose: () => void;
  title: string;
  fileName: string; // Filename in /public folder
}

export function MarkdownModal({ isOpen, onClose, title, fileName }: MarkdownModalProps) {
  const [content, setContent] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (isOpen && fileName) {
      setLoading(true);
      fetch(`/${fileName}`)
        .then((res) => {
            if (!res.ok) throw new Error('Failed to load content');
            return res.text();
        })
        .then((text) => setContent(text))
        .catch((err) => setContent('Failed to load content.'))
        .finally(() => setLoading(false));
    }
  }, [isOpen, fileName]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="bg-white rounded-2xl w-full max-w-3xl max-h-[85vh] flex flex-col shadow-2xl animate-in zoom-in-95 duration-200">
        
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-neutral-100">
          <h2 className="text-xl font-bold text-neutral-900">{title}</h2>
          <button 
            onClick={onClose}
            className="p-2 text-neutral-400 hover:text-neutral-900 hover:bg-neutral-100 rounded-lg transition-colors"
          >
            <X size={20} />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-6 md:p-8 scrollbar-thin scrollbar-thumb-neutral-200">
          {loading ? (
            <div className="flex items-center justify-center h-48">
              <Loader2 className="w-8 h-8 text-violet-600 animate-spin" />
            </div>
          ) : (
            <article className="prose prose-neutral max-w-none prose-headings:font-bold prose-headings:text-neutral-900 prose-p:text-neutral-600 prose-pre:bg-neutral-900 prose-pre:text-white prose-code:text-violet-600 prose-code:bg-violet-50 prose-code:px-1 prose-code:py-0.5 prose-code:rounded prose-code:font-medium prose-code:before:content-[''] prose-code:after:content-['']">
              <ReactMarkdown 
                remarkPlugins={[remarkGfm]}
                components={{
                    pre: ({node, ...props}) => (
                        <div className="relative my-4 rounded-lg overflow-hidden bg-[#1e1e1e] border border-neutral-800 shadow-sm">
                            <div className="flex items-center gap-1.5 px-4 py-2 bg-[#2d2d2d] border-b border-neutral-700">
                                <div className="w-3 h-3 rounded-full bg-red-500/80" />
                                <div className="w-3 h-3 rounded-full bg-yellow-500/80" />
                                <div className="w-3 h-3 rounded-full bg-green-500/80" />
                            </div>
                            <pre className="p-4 overflow-x-auto text-sm text-neutral-300 font-mono leading-relaxed" {...props} />
                        </div>
                    ),
                    code: ({node, className, children, ...props}) => {
                        const match = /language-(\w+)/.exec(className || '');
                        const isInline = !match && !String(children).includes('\n');
                        return isInline ? (
                            <code className="bg-neutral-100 text-violet-700 px-1.5 py-0.5 rounded-md font-mono text-sm border border-neutral-200" {...props}>
                                {children}
                            </code>
                        ) : (
                            <code className="block font-mono text-sm" {...props}>
                                {children}
                            </code>
                        );
                    },
                    h1: ({node, ...props}) => <h1 className="text-3xl font-bold mt-8 mb-4 border-b border-neutral-200 pb-2" {...props} />,
                    h2: ({node, ...props}) => <h2 className="text-2xl font-bold mt-8 mb-4 text-neutral-800" {...props} />,
                    h3: ({node, ...props}) => <h3 className="text-xl font-bold mt-6 mb-3 text-neutral-800" {...props} />,
                    ul: ({node, ...props}) => <ul className="list-disc list-outside ml-6 space-y-1 my-4 marker:text-neutral-400" {...props} />,
                    ol: ({node, ...props}) => <ol className="list-decimal list-outside ml-6 space-y-1 my-4 marker:text-neutral-500" {...props} />,
                    li: ({node, ...props}) => <li className="pl-1" {...props} />,
                    a: ({node, ...props}) => <a className="text-violet-600 hover:underline font-medium" {...props} />,
                    blockquote: ({node, ...props}) => <blockquote className="border-l-4 border-violet-200 pl-4 py-1 my-4 bg-violet-50/50 italic text-neutral-600 rounded-r-lg" {...props} />,
                }}
              >
                {content}
              </ReactMarkdown>
            </article>
          )}

        {/* Footer */}
        <div className="p-4 border-t border-neutral-100 bg-neutral-50 rounded-b-2xl flex justify-end">
          <button
            onClick={onClose}
            className="px-4 py-2 bg-white border border-neutral-200 text-neutral-700 font-medium rounded-lg hover:bg-neutral-50 transition-colors shadow-sm"
          >
            Close
          </button>
        </div>
      </div>
      </div>
    </div>
  );
}
