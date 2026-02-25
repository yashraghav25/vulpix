'use client';

import { useState } from 'react';
import { WorkflowStep } from '@/lib/types';
import { CheckCircle, AlertCircle, ChevronDown, ChevronRight, Wrench, Clock, Terminal } from 'lucide-react';

interface WorkflowStepsSummaryProps {
    steps: WorkflowStep[];
}

function formatElapsed(ms?: number): string {
    if (!ms) return '';
    if (ms < 1000) return `${ms}ms`;
    return `${(ms / 1000).toFixed(1)}s`;
}

/**
 * Persistent, collapsible summary of workflow steps.
 * Rendered inside MessageBubble for assistant messages that have workflowSteps.
 */
export function WorkflowStepsSummary({ steps }: WorkflowStepsSummaryProps) {
    const [isExpanded, setIsExpanded] = useState(false);
    const [expandedTraces, setExpandedTraces] = useState<Set<number>>(new Set());

    if (!steps || steps.length === 0) return null;

    const completedCount = steps.filter(s => s.status === 'completed').length;
    const failedCount = steps.filter(s => s.status === 'failed').length;
    const totalTime = steps.reduce((acc, s) => acc + (s.elapsed_ms || 0), 0);
    const hasAnyTrace = steps.some(s => s.trace && s.trace.length > 0);

    const toggleTrace = (idx: number) => {
        setExpandedTraces(prev => {
            const next = new Set(prev);
            if (next.has(idx)) {
                next.delete(idx);
            } else {
                next.add(idx);
            }
            return next;
        });
    };

    return (
        <div className="mb-4 border border-neutral-200 rounded-xl overflow-hidden bg-neutral-50/60">
            {/* Header — always visible */}
            <button
                onClick={() => setIsExpanded(!isExpanded)}
                className="w-full flex items-center gap-2.5 px-4 py-2.5 text-left hover:bg-neutral-100 transition-colors"
            >
                <div className="w-6 h-6 rounded-md bg-violet-100 flex items-center justify-center shrink-0">
                    <Wrench className="w-3.5 h-3.5 text-violet-600" />
                </div>
                <span className="text-sm font-medium text-neutral-700 flex-1">
                    {completedCount} tool{completedCount !== 1 ? 's' : ''} used
                    {failedCount > 0 && (
                        <span className="text-red-500 ml-1">({failedCount} failed)</span>
                    )}
                </span>
                {totalTime > 0 && (
                    <span className="text-xs text-neutral-400 flex items-center gap-1">
                        <Clock className="w-3 h-3" />
                        {formatElapsed(totalTime)}
                    </span>
                )}
                {isExpanded ? (
                    <ChevronDown className="w-4 h-4 text-neutral-400 shrink-0" />
                ) : (
                    <ChevronRight className="w-4 h-4 text-neutral-400 shrink-0" />
                )}
            </button>

            {/* Expanded step list */}
            {isExpanded && (
                <div className="border-t border-neutral-200 divide-y divide-neutral-100">
                    {steps.map((step, idx) => (
                        <div key={idx}>
                            <div className="flex items-start gap-2.5 px-4 py-2.5">
                                {step.status === 'completed' ? (
                                    <CheckCircle className="w-4 h-4 text-green-500 mt-0.5 shrink-0" />
                                ) : step.status === 'failed' ? (
                                    <AlertCircle className="w-4 h-4 text-red-500 mt-0.5 shrink-0" />
                                ) : (
                                    <div className="w-4 h-4 rounded-full border-2 border-neutral-300 mt-0.5 shrink-0" />
                                )}
                                <div className="flex-1 min-w-0">
                                    <p className="text-sm text-neutral-800">
                                        {step.description || step.tool_name.replace(/_/g, ' ')}
                                    </p>
                                    {step.output_summary && (
                                        <p className="text-xs text-neutral-500 mt-0.5 truncate">
                                            {step.output_summary}
                                        </p>
                                    )}
                                </div>
                                <div className="flex items-center gap-1.5 shrink-0 mt-0.5">
                                    {step.elapsed_ms && step.elapsed_ms > 0 && (
                                        <span className="text-xs text-neutral-400 flex items-center gap-0.5">
                                            <Clock className="w-3 h-3" />
                                            {formatElapsed(step.elapsed_ms)}
                                        </span>
                                    )}
                                    {step.trace && step.trace.length > 0 && (
                                        <button
                                            onClick={(e) => { e.stopPropagation(); toggleTrace(idx); }}
                                            className="p-1 rounded hover:bg-neutral-200 transition-colors"
                                            title="View trace log"
                                        >
                                            <Terminal className={`w-3.5 h-3.5 ${expandedTraces.has(idx) ? 'text-violet-600' : 'text-neutral-400'}`} />
                                        </button>
                                    )}
                                </div>
                            </div>

                            {/* Per-step trace log */}
                            {expandedTraces.has(idx) && step.trace && step.trace.length > 0 && (
                                <div className="mx-4 mb-2.5 p-2.5 bg-neutral-900 rounded-lg overflow-x-auto">
                                    <div className="flex items-center gap-1.5 mb-1.5">
                                        <Terminal className="w-3 h-3 text-neutral-500" />
                                        <span className="text-[10px] font-mono text-neutral-500 uppercase tracking-wider">Trace</span>
                                    </div>
                                    {step.trace.map((entry, tidx) => (
                                        <p key={tidx} className="text-xs font-mono text-neutral-300 leading-relaxed">
                                            <span className="text-neutral-600 mr-1.5">{tidx + 1}.</span>
                                            {entry}
                                        </p>
                                    ))}
                                </div>
                            )}
                        </div>
                    ))}
                </div>
            )}
        </div>
    );
}
