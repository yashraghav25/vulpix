'use client';

import { useState, useEffect, useCallback, useRef } from 'react';
import { CheckCircle, Loader2, AlertCircle, Circle, ChevronRight, Clock, Brain } from 'lucide-react';
import { WorkflowStep } from '@/lib/types';

interface Step {
    tool_name: string;
    description: string;
    status: 'pending' | 'running' | 'completed' | 'failed';
    output_summary?: string;
    elapsed_ms?: number;
    started_at?: number;
    metrics?: Record<string, any>;
    trace?: string[];
}

interface LiveStepsProps {
    isActive: boolean;
    requestPayload: {
        userId: string;
        threadId: string;
        prompt: string;
        datasetUrl?: string;
    } | null;
    abortSignal?: AbortSignal;
    onComplete: (response: {
        content: string;
        thread_id: string;
        datasets?: Record<string, any>;
        artifacts?: Record<string, any>;
        workflowSteps?: WorkflowStep[];
        consultantAdvice?: string;
        datasetCandidates?: any[]; // For dataset disambiguation
    }) => void;
    onError?: (error: string) => void;
}

function formatElapsed(ms: number): string {
    if (ms < 1000) return `${ms}ms`;
    return `${(ms / 1000).toFixed(1)}s`;
}

/**
 * LiveSteps component that shows streaming intermediate LLM steps via SSE.
 * Tracks elapsed time per step and passes completed steps to parent for persistence.
 */
export function LiveSteps({ isActive, requestPayload, abortSignal, onComplete, onError }: LiveStepsProps) {
    const [status, setStatus] = useState<string>('');
    const [plan, setPlan] = useState<Step[]>([]);
    const [currentStep, setCurrentStep] = useState<number>(-1);
    const [traces, setTraces] = useState<string[]>([]);
    const [isConnected, setIsConnected] = useState(false);
    const [consultantAdvice, setConsultantAdvice] = useState<string>('');
    const [isConsultantThinking, setIsConsultantThinking] = useState(false);
    const [elapsedTick, setElapsedTick] = useState(0);

    // Tick every second to update running timer display
    useEffect(() => {
        if (!isConnected) return;
        const interval = setInterval(() => setElapsedTick(t => t + 1), 1000);
        return () => clearInterval(interval);
    }, [isConnected]);

    const connectSSE = useCallback(async () => {
        if (!requestPayload) return;

        setIsConnected(true);
        setStatus('Connecting...');
        setPlan([]);
        setTraces([]);
        setCurrentStep(-1);
        setIsConsultantThinking(true);

        try {
            const response = await fetch('/api/chat/stream', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                signal: abortSignal,
                body: JSON.stringify({
                    input: requestPayload.prompt,
                    thread_id: requestPayload.threadId,
                    user_id: requestPayload.userId,
                    dataset_url: requestPayload.datasetUrl,
                }),
            });

            if (!response.ok) {
                if (response.status === 429) {
                    try {
                        const errorData = await response.json();
                        if (errorData.resetTime) {
                            throw new Error(`Rate limit reached|${errorData.resetTime}`);
                        }
                    } catch (e) {
                        if (e instanceof Error && e.message.includes('|')) throw e;
                    }
                    throw new Error("Daily limit reached. Please try again later.");
                }
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            const reader = response.body?.getReader();
            const decoder = new TextDecoder();

            if (!reader) {
                throw new Error('No response body');
            }

            let buffer = '';
            // Track step timing locally
            let localPlan: Step[] = [];

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;

                buffer += decoder.decode(value, { stream: true });

                const events = buffer.split('\n\n');
                buffer = events.pop() || '';

                for (const eventStr of events) {
                    if (!eventStr.startsWith('data: ')) continue;

                    try {
                        const jsonStr = eventStr.slice(6);
                        const data = JSON.parse(jsonStr);

                        switch (data.type) {
                            case 'status':
                                setStatus(data.message);
                                break;

                            case 'plan':
                                setIsConsultantThinking(false);
                                localPlan = data.steps.map((s: any) => ({
                                    tool_name: s.tool_name,
                                    description: s.description,
                                    status: 'pending' as const,
                                }));
                                setPlan([...localPlan]);
                                break;

                            case 'step': {
                                const idx = data.step_index;

                                if (data.status === 'running') {
                                    if (localPlan[idx]) {
                                        localPlan[idx] = {
                                            ...localPlan[idx],
                                            status: 'running',
                                            started_at: Date.now(),
                                        };
                                    }
                                    for (let i = 0; i < idx; i++) {
                                        if (localPlan[i] && localPlan[i].status !== 'completed' && localPlan[i].status !== 'failed') {
                                            localPlan[i] = { ...localPlan[i], status: 'completed' };
                                        }
                                    }
                                    setStatus(`Running: ${data.tool_name || data.description}...`);
                                } else {
                                    if (localPlan[idx]) {
                                        const startedAt = localPlan[idx].started_at;
                                        const elapsed = startedAt ? Date.now() - startedAt : (data.elapsed_ms || undefined);
                                        localPlan[idx] = {
                                            ...localPlan[idx],
                                            status: data.status || 'completed',
                                            output_summary: data.output_summary || localPlan[idx].output_summary,
                                            elapsed_ms: elapsed,
                                            metrics: data.metrics || localPlan[idx].metrics,
                                            trace: data.trace || localPlan[idx].trace,
                                        };
                                    }
                                }

                                setCurrentStep(idx);
                                setPlan([...localPlan]);
                                break;
                            }

                            case 'trace':
                                setTraces(prev => [...prev.slice(-4), data.message]);
                                break;

                            case 'consultant_advice':
                                setConsultantAdvice(data.content || '');
                                setIsConsultantThinking(false);
                                setStatus('Data Consultant analysis complete');
                                break;

                            case 'dataset_suggestion':
                                setIsConnected(false);
                                onComplete({
                                    content: data.message || "I found multiple datasets that might match your request. Please select which one you'd like to use.",
                                    thread_id: requestPayload.threadId,
                                    datasetCandidates: data.candidates // Pass candidates to parent
                                });
                                return;

                            case 'response': {
                                const finalSteps: WorkflowStep[] = localPlan.map(s => ({
                                    tool_name: s.tool_name,
                                    description: s.description,
                                    status: s.status === 'running' ? 'completed' : s.status,
                                    output_summary: s.output_summary,
                                    elapsed_ms: s.elapsed_ms,
                                    metrics: s.metrics,
                                    trace: s.trace,
                                }));

                                setIsConnected(false);
                                onComplete({
                                    content: data.content,
                                    thread_id: data.thread_id,
                                    datasets: data.datasets,
                                    artifacts: data.artifacts,
                                    workflowSteps: finalSteps.length > 0 ? finalSteps : undefined,
                                    consultantAdvice: data.consultant_advice || consultantAdvice || undefined,
                                });
                                return;
                            }

                            case 'error':
                                setIsConnected(false);
                                onError?.(data.message);
                                return;
                        }
                    } catch (e) {
                        console.warn('Failed to parse SSE event:', e);
                    }
                }
            }
        } catch (error: any) {
            if (error.name === 'AbortError') {
                console.log('Stream aborted by user');
                setIsConnected(false);
                return;
            }
            console.error('SSE connection error:', error);
            setIsConnected(false);

            // Transform common error messages for user empathy
            let userFriendlyError = error instanceof Error ? error.message : 'Connection failed';
            if (userFriendlyError.includes('429')) userFriendlyError = "Daily analysis limit reached. Please try again tomorrow.";
            if (userFriendlyError.includes('fetch')) userFriendlyError = "Network hiccup. Let's try that again.";

            onError?.(userFriendlyError);
        }
    }, [requestPayload, abortSignal, onComplete, onError]);

    const hasConnected = useRef(false);

    useEffect(() => {
        if (isActive && requestPayload && !hasConnected.current) {
            hasConnected.current = true;
            connectSSE();
        }
        return () => {
            if (!isActive) {
                hasConnected.current = false;
            }
        };
    }, [isActive, requestPayload]);

    if (!isActive || !isConnected) return null;

    const completedCount = plan.filter(s => s.status === 'completed').length;
    const progress = plan.length > 0 ? (completedCount / plan.length) * 100 : 0;

    // Compute running step's live elapsed
    const runningStep = plan.find(s => s.status === 'running');
    const runningElapsed = runningStep?.started_at ? Date.now() - runningStep.started_at : 0;

    return (
        <div className="bg-gradient-to-r from-violet-50 to-fuchsia-50 border border-violet-200 rounded-xl p-4 mb-4 shadow-sm animate-in fade-in duration-300">
            {/* Status Header */}
            <div className="flex items-center gap-3 mb-3">
                <div className="w-8 h-8 rounded-full bg-violet-100 flex items-center justify-center">
                    <Loader2 className="w-4 h-4 animate-spin text-violet-600" />
                </div>
                <div className="flex-1">
                    <p className="text-sm font-semibold text-violet-900 leading-tight">
                        {currentStep === -1 ? "Analyzing your request..." : status}
                    </p>
                    {plan.length > 0 && (
                        <p className="text-[11px] text-violet-600/80 font-medium uppercase tracking-wider">
                            Step {Math.min(currentStep + 1, plan.length)} of {plan.length} • {Math.floor(progress)}% Complete
                        </p>
                    )}
                </div>
            </div>

            {/* Progress Bar */}
            {plan.length > 0 && (
                <div className="h-1.5 bg-violet-100 rounded-full overflow-hidden mb-3">
                    <div
                        className="h-full bg-gradient-to-r from-violet-500 to-fuchsia-500 transition-all duration-500 ease-out"
                        style={{ width: `${progress}%` }}
                    />
                </div>
            )}

            {/* Data Consultant Thinking Card */}
            {isConsultantThinking && plan.length === 0 && (
                <div className="flex items-center gap-3 mb-3 px-3 py-3 rounded-lg bg-amber-50 border border-amber-200 animate-pulse">
                    <div className="w-8 h-8 rounded-full bg-amber-100 flex items-center justify-center shrink-0">
                        <Brain className="w-4 h-4 text-amber-600" />
                    </div>
                    <div className="flex-1">
                        <p className="text-sm font-semibold text-amber-900">Data Consultant is thinking...</p>
                        <p className="text-[11px] text-amber-600/80">Analyzing your request and enriching it with expert context</p>
                    </div>
                </div>
            )}

            {/* Execution Plan */}
            {plan.length > 0 && (
                <div className="space-y-1.5 mb-3">
                    {plan.map((step, idx) => (
                        <div key={idx}>
                            <div
                                className={`flex items-center gap-2.5 text-sm px-3 py-2 rounded-lg transition-all duration-200 ${step.status === 'running'
                                    ? 'bg-violet-100 border border-violet-300'
                                    : step.status === 'completed'
                                        ? 'bg-green-50/80'
                                        : step.status === 'failed'
                                            ? 'bg-red-50/80'
                                            : 'bg-white/50'
                                    }`}
                            >
                                {/* Status Icon */}
                                {step.status === 'completed' && (
                                    <CheckCircle className="w-4 h-4 text-green-500 shrink-0" />
                                )}
                                {step.status === 'running' && (
                                    <Loader2 className="w-4 h-4 animate-spin text-violet-600 shrink-0" />
                                )}
                                {step.status === 'pending' && (
                                    <Circle className="w-4 h-4 text-neutral-300 shrink-0" />
                                )}
                                {step.status === 'failed' && (
                                    <AlertCircle className="w-4 h-4 text-red-500 shrink-0" />
                                )}

                                {/* Step Description */}
                                <span
                                    className={`flex-1 ${step.status === 'running'
                                        ? 'text-violet-800 font-medium'
                                        : step.status === 'completed'
                                            ? 'text-green-700'
                                            : step.status === 'failed'
                                                ? 'text-red-700'
                                                : 'text-neutral-500'
                                        }`}
                                >
                                    {step.description || step.tool_name.replace(/_/g, ' ')}
                                </span>

                                {/* Output Summary */}
                                {step.output_summary && step.status === 'completed' && (
                                    <span className="text-xs text-neutral-400 truncate max-w-[150px]">
                                        {step.output_summary}
                                    </span>
                                )}

                                {/* Elapsed Time */}
                                {step.status === 'completed' && step.elapsed_ms && (
                                    <span className="text-xs text-green-600 shrink-0 flex items-center gap-0.5">
                                        <Clock className="w-3 h-3" />
                                        {formatElapsed(step.elapsed_ms)}
                                    </span>
                                )}
                                {step.status === 'running' && runningElapsed > 0 && (
                                    <span className="text-xs text-violet-500 shrink-0 flex items-center gap-0.5 tabular-nums">
                                        <Clock className="w-3 h-3" />
                                        {formatElapsed(runningElapsed)}
                                    </span>
                                )}
                            </div>

                            {/* Mini ResultCard — Metrics pills for completed steps */}
                            {
                                step.status === 'completed' && step.metrics && Object.keys(step.metrics).length > 0 && (
                                    <div className="flex flex-wrap gap-1.5 pl-7 mt-1 mb-1">
                                        {Object.entries(step.metrics).map(([key, value]) => {
                                            if (value === null || value === undefined || value === '') return null;
                                            const label = key.replace(/_/g, ' ');
                                            return (
                                                <span
                                                    key={key}
                                                    className="inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium bg-violet-100 text-violet-700 border border-violet-200"
                                                >
                                                    {label}: {typeof value === 'object' ? JSON.stringify(value) : String(value)}
                                                </span>
                                            );
                                        })}
                                    </div>
                                )
                            }
                        </div>
                    ))}
                </div>
            )}

            {/* Trace Messages */}
            {traces.length > 0 && (
                <div className="border-t border-violet-200 pt-2 mt-2">
                    <p className="text-xs font-medium text-violet-600 mb-1 flex items-center gap-1">
                        <ChevronRight className="w-3 h-3" />
                        Recent Activity
                    </p>
                    <div className="space-y-1">
                        {traces.slice(-3).map((trace, idx) => (
                            <p key={idx} className="text-xs text-neutral-500 whitespace-pre-wrap break-words leading-relaxed">
                                {trace}
                            </p>
                        ))}
                    </div>
                </div>
            )}
        </div>
    );
}
