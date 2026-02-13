'use client';

import { useState, useEffect, useCallback, useRef } from 'react';
import { CheckCircle, Loader2, AlertCircle, Circle, ChevronRight } from 'lucide-react';

interface Step {
    tool_name: string;
    description: string;
    status: 'pending' | 'running' | 'completed' | 'failed';
    output_summary?: string;
}

interface LiveStepsProps {
    isActive: boolean;
    requestPayload: {
        userId: string;
        threadId: string;
        prompt: string;
        datasetUrl?: string;
    } | null;
    onComplete: (response: {
        content: string;
        thread_id: string;
        datasets?: Record<string, any>;
        artifacts?: Record<string, any>;
    }) => void;
    onError?: (error: string) => void;
}

/**
 * LiveSteps component that shows streaming intermediate LLM steps via SSE
 * Similar to how Antigravity shows progress through execution
 */
export function LiveSteps({ isActive, requestPayload, onComplete, onError }: LiveStepsProps) {
    const [status, setStatus] = useState<string>('');
    const [plan, setPlan] = useState<Step[]>([]);
    const [currentStep, setCurrentStep] = useState<number>(-1);
    const [traces, setTraces] = useState<string[]>([]);
    const [isConnected, setIsConnected] = useState(false);

    const connectSSE = useCallback(async () => {
        if (!requestPayload) return;

        setIsConnected(true);
        setStatus('Connecting...');
        setPlan([]);
        setTraces([]);
        setCurrentStep(-1);

        try {
            // Use fetch with POST for SSE (EventSource only supports GET)
            const response = await fetch('/api/chat/stream', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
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
                        // Format error as "Rate limit reached|resetTime"
                        if (errorData.resetTime) {
                            throw new Error(`Rate limit reached|${errorData.resetTime}`);
                        }
                    } catch (e) {
                         // Fallback if json parse fails or resetTime missing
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

            while (true) {
                const { done, value } = await reader.read();

                if (done) break;

                buffer += decoder.decode(value, { stream: true });

                // Process complete SSE events
                const events = buffer.split('\n\n');
                buffer = events.pop() || ''; // Keep incomplete event in buffer

                for (const eventStr of events) {
                    if (!eventStr.startsWith('data: ')) continue;

                    try {
                        const jsonStr = eventStr.slice(6); // Remove 'data: '
                        const data = JSON.parse(jsonStr);

                        switch (data.type) {
                            case 'status':
                                setStatus(data.message);
                                break;

                            case 'plan':
                                setPlan(data.steps.map((s: any) => ({
                                    tool_name: s.tool_name,
                                    description: s.description,
                                    status: 'pending',
                                })));
                                break;

                            case 'step':
                                setCurrentStep(data.step_index);
                                setPlan(prev => prev.map((s, i) => ({
                                    ...s,
                                    status: i < data.step_index ? 'completed' :
                                        i === data.step_index ? data.status : 'pending',
                                    output_summary: i === data.step_index ? data.output_summary : s.output_summary,
                                })));
                                if (data.status === 'running') {
                                    setStatus(`Running: ${data.tool_name}...`);
                                }
                                break;

                            case 'trace':
                                setTraces(prev => [...prev.slice(-4), data.message]);
                                break;

                            case 'response':
                                console.log('[LiveSteps] Received response:', data);
                                console.log('[LiveSteps] Datasets:', data.datasets);
                                console.log('[LiveSteps] Artifacts:', data.artifacts);
                                setIsConnected(false);
                                onComplete({
                                    content: data.content,
                                    thread_id: data.thread_id,
                                    datasets: data.datasets,
                                    artifacts: data.artifacts,
                                });
                                return;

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
        } catch (error) {
            console.error('SSE connection error:', error);
            setIsConnected(false);
            onError?.(error instanceof Error ? error.message : 'Connection failed');
        }
    }, [requestPayload, onComplete, onError]);

    // Use ref to prevent re-triggering connection on re-renders
    const hasConnected = useRef(false);

    useEffect(() => {
        if (isActive && requestPayload && !hasConnected.current) {
            hasConnected.current = true;
            connectSSE();
        } 
        
        // Reset on unmount or when isActive becomes false
        return () => {
            if (!isActive) {
                hasConnected.current = false;
            }
        };
    }, [isActive, requestPayload]); // Removed connectSSE from dependencies

    if (!isActive || !isConnected) return null;

    const completedCount = plan.filter(s => s.status === 'completed').length;
    const progress = plan.length > 0 ? (completedCount / plan.length) * 100 : 0;

    return (
        <div className="bg-gradient-to-r from-violet-50 to-fuchsia-50 border border-violet-200 rounded-xl p-4 mb-4 shadow-sm animate-in fade-in duration-300">
            {/* Status Header */}
            <div className="flex items-center gap-3 mb-3">
                <div className="w-8 h-8 rounded-full bg-violet-100 flex items-center justify-center">
                    <Loader2 className="w-4 h-4 animate-spin text-violet-600" />
                </div>
                <div className="flex-1">
                    <p className="text-sm font-medium text-violet-900">{status}</p>
                    {plan.length > 0 && (
                        <p className="text-xs text-violet-600">
                            Step {currentStep + 1} of {plan.length}
                        </p>
                    )}
                </div>
            </div>

            {/* Execution Plan */}
            {plan.length > 0 && (
                <div className="space-y-2 mb-3">
                    {plan.map((step, idx) => (
                        <div
                            key={idx}
                            className={`flex items-center gap-2 text-sm px-3 py-2 rounded-lg transition-all duration-200 ${step.status === 'running'
                                    ? 'bg-violet-100 border border-violet-300'
                                    : step.status === 'completed'
                                        ? 'bg-green-50'
                                        : 'bg-white/50'
                                }`}
                        >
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

                            <span
                                className={`flex-1 ${step.status === 'running'
                                        ? 'text-violet-800 font-medium'
                                        : step.status === 'completed'
                                            ? 'text-green-700'
                                            : 'text-neutral-500'
                                    }`}
                            >
                                {step.description || step.tool_name.replace(/_/g, ' ')}
                            </span>

                            {step.output_summary && step.status === 'completed' && (
                                <span className="text-xs text-neutral-400 truncate max-w-[150px]">
                                    {step.output_summary}
                                </span>
                            )}
                        </div>
                    ))}
                </div>
            )}

            {/* Progress Bar */}
            {plan.length > 0 && (
                <div className="h-1.5 bg-violet-100 rounded-full overflow-hidden mb-3">
                    <div
                        className="h-full bg-gradient-to-r from-violet-500 to-fuchsia-500 transition-all duration-500 ease-out"
                        style={{ width: `${progress}%` }}
                    />
                </div>
            )}

            {/* Trace Messages (collapsible) */}
            {traces.length > 0 && (
                <div className="border-t border-violet-200 pt-2 mt-2">
                    <p className="text-xs font-medium text-violet-600 mb-1 flex items-center gap-1">
                        <ChevronRight className="w-3 h-3" />
                        Recent Activity
                    </p>
                    <div className="space-y-1">
                        {traces.slice(-3).map((trace, idx) => (
                            <p key={idx} className="text-xs text-neutral-500 truncate">
                                {trace}
                            </p>
                        ))}
                    </div>
                </div>
            )}
        </div>
    );
}
