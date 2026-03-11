'use client';

import { Message, Dataset } from '@/lib/types';
import Image from 'next/image';
import { DatasetCard, ArtifactCard } from './DatasetArtifactCards';
import { WorkflowStepsSummary } from './WorkflowStepsSummary';
import { MarkdownArtifactViewer } from './MarkdownArtifactViewer';
import { HtmlArtifactViewer } from './HtmlArtifactViewer';
import { ImageArtifactViewer } from './ImageArtifactViewer';
import { ExternalLink, Paperclip, Sparkles, ChevronDown, ChevronUp, Copy, Check, Pencil } from 'lucide-react';
import { useState, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';

interface MessageBubbleProps {
  message: Message;
  isLoading?: boolean;
  onDatasetSelect?: (datasetName: string) => void;
  onInjectInput?: (data: string | Dataset) => void;
  onEditPrompt?: (content: string) => void;
}

// ── Dataset Disambiguation Modal ─────────────────────────
function DatasetSelectorModal({ candidates, onSelect }: { candidates: any[], onSelect: (name: string) => void }) {
  if (!candidates || candidates.length === 0) return null;

  return (
    <div className="mt-4 border border-violet-200 bg-violet-50/50 rounded-xl overflow-hidden shadow-xs">
      <div className="p-4 border-b border-violet-100 bg-white/50 flex items-start gap-3">
        <div className="w-8 h-8 rounded-full bg-violet-100 flex items-center justify-center shrink-0">
          <Sparkles className="w-4 h-4 text-violet-600" />
        </div>
        <div>
          <h4 className="text-sm font-semibold text-violet-900">Multiple Datasets Found</h4>
          <p className="text-xs text-violet-700 mt-0.5">I found a few datasets that match your request. Which one should I use?</p>
        </div>
      </div>

      <div className="p-3 divide-y divide-violet-100/50">
        {candidates.map((cand, i) => (
          <div key={cand.id || i} className="py-3 first:pt-1 last:pb-1 flex items-center justify-between gap-4 group">
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2">
                <span className="text-sm font-medium text-neutral-800 truncate">{cand.name || cand.id}</span>
              </div>
              {cand.summary && (
                <p className="text-xs text-neutral-500 line-clamp-1 mt-1">{cand.summary}</p>
              )}
              {cand.columns && cand.columns.length > 0 && (
                <div className="flex flex-wrap gap-1 mt-1.5">
                  {cand.columns.slice(0, 4).map((col: string) => (
                    <span key={col} className="text-[10px] bg-white border border-neutral-200 text-neutral-600 px-1.5 py-0.5 rounded">
                      {col}
                    </span>
                  ))}
                  {cand.columns.length > 4 && (
                    <span className="text-[10px] text-neutral-400 px-1 py-0.5">+{cand.columns.length - 4} more</span>
                  )}
                </div>
              )}
            </div>
            <button
              onClick={() => onSelect(cand.name || cand.id)}
              className="shrink-0 px-3 py-1.5 bg-white border border-violet-200 text-violet-700 text-xs font-medium rounded-lg shadow-xs hover:bg-violet-50 hover:border-violet-300 transition-colors"
            >
              Use this
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}

// ── Data Consultant Advice Card ─────────────────────────
function ConsultantAdviceCard({ advice }: { advice: string }) {
  const [isExpanded, setIsExpanded] = useState(false);

  return (
    <div className="mb-4 rounded-xl overflow-hidden border border-amber-200 bg-amber-50/50 shadow-sm">
      {/* Gradient header bar */}
      <div className="h-1 bg-gradient-to-r from-amber-400 via-orange-400 to-rose-400" />

      {/* Header button */}
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full flex items-center gap-2.5 px-4 py-2.5 text-left hover:bg-amber-100/50 transition-colors"
      >
        <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-amber-500 to-orange-500 flex items-center justify-center shrink-0 shadow-sm">
          <Sparkles className="w-3.5 h-3.5 text-white" />
        </div>
        <div className="flex-1 min-w-0">
          <span className="text-sm font-semibold text-amber-900">Data Consultant Analysis</span>
          <span className="text-xs text-amber-600 ml-2">AI-enhanced plan guidelines</span>
        </div>
        {isExpanded
          ? <ChevronUp className="w-4 h-4 text-amber-500 shrink-0" />
          : <ChevronDown className="w-4 h-4 text-amber-500 shrink-0" />
        }
      </button>

      {/* Expandable content with rendered markdown */}
      {isExpanded && (
        <div className="px-4 pb-4 border-t border-amber-200/60">
          <div className="mt-3 prose prose-neutral prose-sm max-w-none text-amber-950 leading-relaxed prose-headings:text-amber-900 prose-headings:text-sm prose-headings:font-semibold prose-headings:mt-3 prose-headings:mb-1 prose-p:my-1 prose-ul:my-1 prose-li:my-0.5 prose-strong:text-amber-900 prose-code:text-amber-800 prose-code:bg-amber-100 prose-code:px-1 prose-code:rounded">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {advice}
            </ReactMarkdown>
          </div>
        </div>
      )}
    </div>
  );
}

export function MessageBubble({ message, isLoading = false, onDatasetSelect, onInjectInput, onEditPrompt }: MessageBubbleProps) {
  const isUser = message.role === 'user';
  const isAssistant = message.role === 'assistant';
  const [isCopied, setIsCopied] = useState(false);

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
        className={`flex flex-col gap-2 group ${isUser ? 'items-end max-w-[70%]' : 'items-start w-full max-w-none'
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
              {/* Data Consultant Advice Card (persistent, rendered markdown) */}
              {isAssistant && message.consultantAdvice && (
                <ConsultantAdviceCard advice={message.consultantAdvice} />
              )}

              {/* Dataset Disambiguation Modal */}
              {isAssistant && message.datasetCandidates && message.datasetCandidates.length > 0 && (
                <DatasetSelectorModal
                  candidates={message.datasetCandidates}
                  onSelect={(name) => {
                    if (onDatasetSelect) onDatasetSelect(name);
                  }}
                />
              )}

              {/* Workflow Steps Summary (persisted after streaming) */}
              {isAssistant && message.workflowSteps && message.workflowSteps.length > 0 && (
                <WorkflowStepsSummary steps={message.workflowSteps} />
              )}
              {/* Content Rendering */}
              {isUser ? (
                <div className="flex flex-col gap-1 items-end">
                  <div className="text-sm font-body whitespace-pre-wrap wrap-break-word">
                    {message.content}
                  </div>
                  
                  {/* Actions Row (Hover to show) */}
                  <div className="flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity mt-1">
                    <button
                      onClick={() => {
                        navigator.clipboard.writeText(message.content);
                        setIsCopied(true);
                        setTimeout(() => setIsCopied(false), 2000);
                      }}
                      className="p-1 px-[5px] text-neutral-400 hover:text-neutral-700 hover:bg-neutral-200 rounded transition-colors flex items-center gap-1"
                      title="Copy Prompt"
                    >
                      {isCopied ? <Check size={14} className="text-green-600" /> : <Copy size={14} />}
                    </button>
                    {onEditPrompt && (
                      <button
                        onClick={() => onEditPrompt(message.content)}
                        className="p-1 px-[5px] text-neutral-400 hover:text-neutral-700 hover:bg-neutral-200 rounded transition-colors flex items-center gap-1"
                        title="Edit Prompt"
                      >
                        <Pencil size={14} />
                      </button>
                    )}
                  </div>
                </div>
              ) : message.workflowSteps && message.workflowSteps.length > 0 ? (
                <div className="rounded-xl border border-neutral-200 bg-white overflow-hidden shadow-sm">
                  <div className="h-1 bg-gradient-to-r from-violet-500 via-fuchsia-500 to-pink-500" />
                  <div className="px-5 py-4 prose prose-neutral max-w-none text-sm font-body leading-relaxed prose-headings:text-base prose-headings:font-semibold prose-headings:mt-4 prose-headings:mb-2 prose-p:my-1.5 prose-ul:my-1.5 prose-li:my-0.5 prose-blockquote:border-violet-300 prose-blockquote:bg-violet-50/50 prose-blockquote:rounded-r-lg prose-blockquote:py-1 prose-blockquote:px-3 prose-strong:text-neutral-900">
                    <ReactMarkdown
                      remarkPlugins={[remarkGfm]}
                      components={{
                        table: ({ node, ...props }: any) => (
                          <div className="my-6 w-full overflow-hidden rounded-xl border border-violet-100 shadow-sm bg-white">
                            <div className="overflow-x-auto">
                              <table className="w-full text-left text-sm" {...props} />
                            </div>
                          </div>
                        ),
                        thead: ({ node, ...props }: any) => <thead className="bg-violet-50/80 border-b border-violet-100 text-violet-900" {...props} />,
                        tbody: ({ node, ...props }: any) => <tbody className="divide-y divide-violet-50/50" {...props} />,
                        tr: ({ node, ...props }: any) => <tr className="hover:bg-violet-50/30 transition-colors" {...props} />,
                        th: ({ node, ...props }: any) => <th className="px-5 py-3.5 font-semibold tracking-wide" {...props} />,
                        td: ({ node, ...props }: any) => <td className="px-5 py-3 text-neutral-700" {...props} />,
                        h4: ({ node, ...props }: any) => (
                          <h4 className="flex items-center gap-2 text-[15px] font-semibold text-violet-900 mt-8 mb-4 border-b border-violet-100 pb-2" {...props}>
                            <div className="w-1.5 h-4 rounded-full bg-violet-400" />
                            {props.children}
                          </h4>
                        ),
                        ul: ({ node, ...props }: any) => <ul className="space-y-2 my-4" {...props} />,
                        li: ({ node, ...props }: any) => (
                          <li className="flex items-start gap-2.5 text-neutral-700" {...props}>
                            <div className="mt-[6px] w-[5px] h-[5px] shrink-0 rounded-full bg-violet-400" />
                            <span className="flex-1 min-w-0 leading-relaxed">{props.children}</span>
                          </li>
                        ),
                        p: ({ node, ...props }: any) => <p className="leading-relaxed text-neutral-700 my-3" {...props} />,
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
                </div>
              ) : (
                <div className="prose prose-neutral max-w-none text-sm font-body leading-relaxed">
                  <ReactMarkdown
                    remarkPlugins={[remarkGfm]}
                    components={{
                      table: ({ node, ...props }: any) => (
                        <div className="my-6 w-full overflow-hidden rounded-xl border border-violet-100 shadow-sm bg-white">
                          <div className="overflow-x-auto">
                            <table className="w-full text-left text-sm" {...props} />
                          </div>
                        </div>
                      ),
                      thead: ({ node, ...props }: any) => <thead className="bg-violet-50/80 border-b border-violet-100 text-violet-900" {...props} />,
                      tbody: ({ node, ...props }: any) => <tbody className="divide-y divide-violet-50/50" {...props} />,
                      tr: ({ node, ...props }: any) => <tr className="hover:bg-violet-50/30 transition-colors" {...props} />,
                      th: ({ node, ...props }: any) => <th className="px-5 py-3.5 font-semibold tracking-wide" {...props} />,
                      td: ({ node, ...props }: any) => <td className="px-5 py-3 text-neutral-700" {...props} />,
                      h4: ({ node, ...props }: any) => (
                        <h4 className="flex items-center gap-2 text-[15px] font-semibold text-violet-900 mt-8 mb-4 border-b border-violet-100 pb-2" {...props}>
                          <div className="w-1.5 h-4 rounded-full bg-violet-400" />
                          {props.children}
                        </h4>
                      ),
                      ul: ({ node, ...props }: any) => <ul className="space-y-2 my-4" {...props} />,
                      li: ({ node, ...props }: any) => (
                        <li className="flex items-start gap-2.5 text-neutral-700" {...props}>
                          <div className="mt-[6px] w-[5px] h-[5px] shrink-0 rounded-full bg-violet-400" />
                          <span className="flex-1 min-w-0 leading-relaxed">{props.children}</span>
                        </li>
                      ),
                      p: ({ node, ...props }: any) => <p className="leading-relaxed text-neutral-700 my-3" {...props} />,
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
                      <DatasetCard key={dataset.id} dataset={dataset} onInject={onInjectInput} />
                    ))}
                  </div>
                </div>
              )}

              {/* Artifacts Section (Assistant) */}
              {message.artifacts && message.artifacts.length > 0 && (
                <div className="mt-6 space-y-3">
                  {message.artifacts.filter(a =>
                    !(a.type && a.type.includes('markdown')) && !a.name?.endsWith('.md') && !(a as any).filename?.endsWith('.md') &&
                    !(a.type && a.type.includes('html')) && !a.name?.endsWith('.html') && !(a as any).filename?.endsWith('.html') &&
                    !(a.type && a.type.includes('visualization')) && !(a.type && a.type.includes('image')) && !(a.type && a.type.includes('chart')) &&
                    !a.name?.endsWith('.png') && !a.name?.endsWith('.jpg') && !a.name?.endsWith('.jpeg') &&
                    !(a as any).filename?.endsWith('.png') && !(a as any).filename?.endsWith('.jpg') && !(a as any).filename?.endsWith('.jpeg')
                  ).length > 0 && (
                      <>
                        <h4 className="text-xs font-semibold text-neutral-500 uppercase tracking-wider">Artifacts</h4>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                          {message.artifacts.filter(a =>
                            !(a.type && a.type.includes('markdown')) && !a.name?.endsWith('.md') && !(a as any).filename?.endsWith('.md') &&
                            !(a.type && a.type.includes('html')) && !a.name?.endsWith('.html') && !(a as any).filename?.endsWith('.html') &&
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
                  <HtmlArtifactViewer artifacts={message.artifacts} />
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
