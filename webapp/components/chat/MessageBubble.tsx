'use client';

import { Message } from '@/lib/types';
import Image from 'next/image';
import { DatasetCard, ArtifactCard } from './DatasetArtifactCards';
import { WorkflowStepsSummary } from './WorkflowStepsSummary';
import { MarkdownArtifactViewer } from './MarkdownArtifactViewer';
import { ImageArtifactViewer } from './ImageArtifactViewer';
import { ExternalLink, Paperclip } from 'lucide-react';
import { useState, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

interface MessageBubbleProps {
  message: Message;
  isLoading?: boolean;
}

export function MessageBubble({ message, isLoading = false }: MessageBubbleProps) {
  const isUser = message.role === 'user';
  const isAssistant = message.role === 'assistant';

  return (
    <div className={`flex gap-4 ${isUser ? 'justify-end' : 'justify-start w-full'} mb-8`}>
      {/* Assistant Avatar (left side) */}
      {isAssistant && (
        <div className="shrink-0 w-8 h-8 rounded-lg bg-linear-to-br ">
          <Image
            src="/genuity-favicon.png"
            alt="Vulpix"
            width={28}
            height={28}
            className="object-contain"
          />
        </div>
      )}

      {/* Message Container */}
      <div
        className={`flex flex-col gap-2 ${isUser ? 'items-end max-w-[70%]' : 'items-start w-full max-w-none'
          }`}
      >
        {/* Dataset preview above user message (GPT-like UI) */}
        {isUser && message.datasets && message.datasets.length > 0 && (
          <div className="w-full space-y-2">
            {message.datasets.map((dataset) => (
              <div
                key={dataset.id}
                className="flex items-center gap-2 px-3 py-2 bg-neutral-100 border border-neutral-200 rounded-lg"
              >
                {dataset.status === 'uploading' ? (
                  <div className="w-4 h-4 border-2 border-neutral-600 border-t-transparent rounded-full animate-spin" />
                ) : dataset.status === 'error' ? (
                  <ExternalLink size={16} className="text-red-500" />
                ) : (
                  <Paperclip size={16} className="text-neutral-600" />
                )}

                <span className="text-sm text-neutral-900 flex-1 truncate">
                  {dataset.name}
                  {dataset.status === 'uploading' && ' (Uploading...)'}
                  {dataset.status === 'error' && ' (Upload Failed)'}
                </span>

                {dataset.status !== 'uploading' && dataset.status !== 'error' && (
                  <a
                    href={dataset.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-neutral-600 hover:text-neutral-800"
                    title="View dataset"
                  >
                    <ExternalLink size={14} />
                  </a>
                )}
              </div>
            ))}
          </div>
        )}

        {/* Message Content Bubble */}
        <div
          className={`
                ${isUser
              ? 'bg-neutral-100 text-neutral-900 rounded-2xl rounded-tr-sm px-5 py-3.5'
              : 'bg-transparent text-neutral-900 w-full px-0 py-0'
            }
            `}
        >
          {isLoading ? (
            <div className="flex items-center gap-2">
              <div className="flex gap-1">
                <div className="w-2 h-2 bg-neutral-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                <div className="w-2 h-2 bg-neutral-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                <div className="w-2 h-2 bg-neutral-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
              </div>
              <span className="text-sm text-neutral-500">Thinking...</span>
            </div>
          ) : (
            <>
              {/* Workflow Steps Summary (persisted after streaming) */}
              {isAssistant && message.workflowSteps && message.workflowSteps.length > 0 && (
                <WorkflowStepsSummary steps={message.workflowSteps} />
              )}
              {/* Content Rendering */}
              {isUser ? (
                <div className="text-sm font-body whitespace-pre-wrap wrap-break-word">
                  {message.content}
                </div>
              ) : (
                <div className="prose prose-neutral max-w-none text-sm font-body leading-relaxed">
                  <ReactMarkdown
                    remarkPlugins={[remarkGfm]}
                    components={{
                      code({ node, inline, className, children, ...props }: any) {
                        const match = /language-(\w+)/.exec(className || '')
                        return !inline && match ? (
                          <pre className="bg-neutral-900 text-gray-100 rounded-md p-4 overflow-x-auto my-4">
                            <code className={className} {...props}>
                              {children}
                            </code>
                          </pre>
                        ) : (
                          <code className="bg-neutral-200 text-neutral-800 px-1.5 py-0.5 rounded text-xs font-mono" {...props}>
                            {children}
                          </code>
                        )
                      }
                    }}
                  >
                    {message.content}
                  </ReactMarkdown>
                </div>
              )}

              {/* Datasets Section (Assistant) */}
              {message.datasets && message.datasets.length > 0 && (
                <div className="mt-6 space-y-3">
                  <h4 className="text-xs font-semibold text-neutral-500 uppercase tracking-wider">Datasets</h4>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {message.datasets.map((dataset) => (
                      <DatasetCard key={dataset.id} dataset={dataset} />
                    ))}
                  </div>
                </div>
              )}

              {/* Artifacts Section (Assistant) */}
              {message.artifacts && message.artifacts.length > 0 && (
                <div className="mt-6 space-y-3">
                  {message.artifacts.filter(a =>
                    !(a.type && a.type.includes('markdown')) && !a.name?.endsWith('.md') && !(a as any).filename?.endsWith('.md') &&
                    !(a.type && a.type.includes('visualization')) && !(a.type && a.type.includes('image')) && !(a.type && a.type.includes('chart')) &&
                    !a.name?.endsWith('.png') && !a.name?.endsWith('.jpg') && !a.name?.endsWith('.jpeg') &&
                    !(a as any).filename?.endsWith('.png') && !(a as any).filename?.endsWith('.jpg') && !(a as any).filename?.endsWith('.jpeg')
                  ).length > 0 && (
                      <>
                        <h4 className="text-xs font-semibold text-neutral-500 uppercase tracking-wider">Artifacts</h4>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                          {message.artifacts.filter(a =>
                            !(a.type && a.type.includes('markdown')) && !a.name?.endsWith('.md') && !(a as any).filename?.endsWith('.md') &&
                            !(a.type && a.type.includes('visualization')) && !(a.type && a.type.includes('image')) && !(a.type && a.type.includes('chart')) &&
                            !a.name?.endsWith('.png') && !a.name?.endsWith('.jpg') && !a.name?.endsWith('.jpeg') &&
                            !(a as any).filename?.endsWith('.png') && !(a as any).filename?.endsWith('.jpg') && !(a as any).filename?.endsWith('.jpeg')
                          ).map((artifact) => (
                            <ArtifactCard key={artifact.id} artifact={artifact} />
                          ))}
                        </div>
                      </>
                    )}
                  <MarkdownArtifactViewer artifacts={message.artifacts} />
                  <ImageArtifactViewer artifacts={message.artifacts} />
                </div>
              )}
            </>
          )}
        </div>
      </div>

    </div>
  );
}
