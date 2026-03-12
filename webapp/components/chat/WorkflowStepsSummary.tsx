'use client';

import { useState, useEffect, useRef } from 'react';
import { WorkflowStep } from '@/lib/types';
import {
    CheckCircle, AlertCircle, ChevronDown, ChevronUp, Clock,
    Terminal, BarChart3, Wrench, TrendingUp, Database, Zap,
    Shield, Eye, Table2, ArrowRight, Sparkles
} from 'lucide-react';

interface WorkflowStepsSummaryProps {
    steps: WorkflowStep[];
}

function formatElapsed(ms?: number): string {
    if (!ms) return '';
    if (ms < 1000) return `${ms}ms`;
    return `${(ms / 1000).toFixed(1)}s`;
}

// ══════════════════════════════════════════════════════════════════════════════
// COLOR THEMES PER TOOL TYPE
// ══════════════════════════════════════════════════════════════════════════════
function getToolTheme(toolName: string) {
    const n = toolName.toLowerCase();
    if (n.includes('eda') || n.includes('analyze'))
        return { gradient: 'from-blue-500 to-cyan-500', bg: 'bg-blue-50', border: 'border-blue-200', title: 'text-blue-900', desc: 'text-blue-700', pill: 'bg-blue-100 text-blue-700 border-blue-200', pillAccent: 'bg-blue-500 text-white' };
    if (n.includes('balance'))
        return { gradient: 'from-emerald-500 to-teal-500', bg: 'bg-emerald-50', border: 'border-emerald-200', title: 'text-emerald-900', desc: 'text-emerald-700', pill: 'bg-emerald-100 text-emerald-700 border-emerald-200', pillAccent: 'bg-emerald-500 text-white' };
    if (n.includes('train') || n.includes('model') || n.includes('predict'))
        return { gradient: 'from-amber-500 to-orange-500', bg: 'bg-amber-50', border: 'border-amber-200', title: 'text-amber-900', desc: 'text-amber-700', pill: 'bg-amber-100 text-amber-700 border-amber-200', pillAccent: 'bg-amber-500 text-white' };
    if (n.includes('generate') || n.includes('synthetic'))
        return { gradient: 'from-purple-500 to-fuchsia-500', bg: 'bg-purple-50', border: 'border-purple-200', title: 'text-purple-900', desc: 'text-purple-700', pill: 'bg-purple-100 text-purple-700 border-purple-200', pillAccent: 'bg-purple-500 text-white' };
    if (n.includes('impute'))
        return { gradient: 'from-teal-500 to-cyan-500', bg: 'bg-teal-50', border: 'border-teal-200', title: 'text-teal-900', desc: 'text-teal-700', pill: 'bg-teal-100 text-teal-700 border-teal-200', pillAccent: 'bg-teal-500 text-white' };
    if (n.includes('outlier'))
        return { gradient: 'from-rose-500 to-pink-500', bg: 'bg-rose-50', border: 'border-rose-200', title: 'text-rose-900', desc: 'text-rose-700', pill: 'bg-rose-100 text-rose-700 border-rose-200', pillAccent: 'bg-rose-500 text-white' };
    if (n.includes('visualize') || n.includes('chart'))
        return { gradient: 'from-indigo-500 to-violet-500', bg: 'bg-indigo-50', border: 'border-indigo-200', title: 'text-indigo-900', desc: 'text-indigo-700', pill: 'bg-indigo-100 text-indigo-700 border-indigo-200', pillAccent: 'bg-indigo-500 text-white' };
    if (n.includes('insight'))
        return { gradient: 'from-pink-500 to-rose-500', bg: 'bg-pink-50', border: 'border-pink-200', title: 'text-pink-900', desc: 'text-pink-700', pill: 'bg-pink-100 text-pink-700 border-pink-200', pillAccent: 'bg-pink-500 text-white' };
    if (n.includes('sql') || n.includes('query'))
        return { gradient: 'from-cyan-500 to-sky-500', bg: 'bg-cyan-50', border: 'border-cyan-200', title: 'text-cyan-900', desc: 'text-cyan-700', pill: 'bg-cyan-100 text-cyan-700 border-cyan-200', pillAccent: 'bg-cyan-500 text-white' };
    if (n.includes('pii') || n.includes('sanitize'))
        return { gradient: 'from-orange-500 to-amber-500', bg: 'bg-orange-50', border: 'border-orange-200', title: 'text-orange-900', desc: 'text-orange-700', pill: 'bg-orange-100 text-orange-700 border-orange-200', pillAccent: 'bg-orange-500 text-white' };
    return { gradient: 'from-violet-500 to-purple-500', bg: 'bg-violet-50', border: 'border-violet-200', title: 'text-violet-900', desc: 'text-violet-700', pill: 'bg-violet-100 text-violet-700 border-violet-200', pillAccent: 'bg-violet-500 text-white' };
}

function getToolIcon(toolName: string) {
    const n = toolName.toLowerCase();
    if (n.includes('eda') || n.includes('analyze')) return <Eye className="w-4 h-4 text-white" />;
    if (n.includes('balance')) return <BarChart3 className="w-4 h-4 text-white" />;
    if (n.includes('train') || n.includes('model')) return <Zap className="w-4 h-4 text-white" />;
    if (n.includes('generate') || n.includes('synthetic')) return <Database className="w-4 h-4 text-white" />;
    if (n.includes('outlier')) return <AlertCircle className="w-4 h-4 text-white" />;
    if (n.includes('sql') || n.includes('query')) return <Table2 className="w-4 h-4 text-white" />;
    if (n.includes('pii') || n.includes('sanitize')) return <Shield className="w-4 h-4 text-white" />;
    if (n.includes('visualize') || n.includes('insight')) return <TrendingUp className="w-4 h-4 text-white" />;
    return <Wrench className="w-4 h-4 text-white" />;
}

// ══════════════════════════════════════════════════════════════════════════════
// SUB-COMPONENTS: BEFORE/AFTER BAR
// ══════════════════════════════════════════════════════════════════════════════
function BeforeAfterBar({ label, before, after, color }: { label: string; before: Record<string, number>; after: Record<string, number>; color: string; }) {
    if (!before || !after || Object.keys(before).length === 0) return null;

    const allKeys = [...new Set([...Object.keys(before), ...Object.keys(after)])];
    const maxVal = Math.max(...Object.values(before), ...Object.values(after), 1);

    return (
        <div className="mt-3 p-3 rounded-lg bg-white/60 border border-neutral-100">
            <p className="text-[10px] font-semibold text-neutral-500 uppercase tracking-wider mb-2">{label}</p>
            <div className="space-y-2">
                {allKeys.map(key => {
                    const bVal = before[key] || 0;
                    const aVal = after[key] || 0;
                    const bPct = (bVal / maxVal) * 100;
                    const aPct = (aVal / maxVal) * 100;
                    return (
                        <div key={key} className="space-y-1">
                            <div className="flex items-center justify-between text-[11px]">
                                <span className="font-medium text-neutral-700">{key}</span>
                                <span className="text-neutral-400">{bVal} <ArrowRight className="w-3 h-3 inline" /> {aVal}</span>
                            </div>
                            <div className="flex gap-1 h-2">
                                <div className="flex-1 bg-neutral-200 rounded-full overflow-hidden">
                                    <div className="h-full bg-neutral-400 rounded-full transition-all duration-700" style={{ width: `${bPct}%` }} />
                                </div>
                                <div className="flex-1 bg-neutral-200 rounded-full overflow-hidden">
                                    <div className={`h-full rounded-full transition-all duration-700 ${color}`} style={{ width: `${aPct}%` }} />
                                </div>
                            </div>
                            <div className="flex text-[9px] text-neutral-400 justify-between">
                                <span>Before</span>
                                <span>After</span>
                            </div>
                        </div>
                    );
                })}
            </div>
        </div>
    );
}

// ══════════════════════════════════════════════════════════════════════════════
// SUB-COMPONENT: MINI DATA TABLE (for SQL results)
// ══════════════════════════════════════════════════════════════════════════════
function MiniDataTable({ columns, rows }: { columns: string[] | string; rows: any[] | string }) {
    let parsedCols = columns;
    if (typeof columns === 'string') {
        try { parsedCols = JSON.parse(columns); } catch (e) { }
    }
    let parsedRows = rows;
    if (typeof rows === 'string') {
        try { parsedRows = JSON.parse(rows); } catch (e) { return null; }
    }
    if (!Array.isArray(parsedCols) || !Array.isArray(parsedRows) || parsedRows.length === 0) return null;

    const displayCols = parsedCols.slice(0, 6);
    const displayRows = parsedRows.slice(0, 5);
    const hasMoreCols = parsedCols.length > 6;
    const hasMoreRows = parsedRows.length > 5;

    return (
        <div className="mt-3 rounded-lg overflow-hidden border border-neutral-200">
            <div className="overflow-x-auto">
                <table className="w-full text-[11px]">
                    <thead>
                        <tr className="bg-neutral-100">
                            {displayCols.map((col, i) => (
                                <th key={i} className="px-2.5 py-1.5 text-left font-semibold text-neutral-600 whitespace-nowrap">
                                    {col}
                                </th>
                            ))}
                            {hasMoreCols && (
                                <th className="px-2 py-1.5 text-neutral-400">+{columns.length - 6}</th>
                            )}
                        </tr>
                    </thead>
                    <tbody>
                        {displayRows.map((row, ri) => (
                            <tr key={ri} className={ri % 2 === 0 ? 'bg-white' : 'bg-neutral-50/50'}>
                                {displayCols.map((col, ci) => {
                                    const val = Array.isArray(row) ? row[ci] : row[col];
                                    return (
                                        <td key={ci} className="px-2.5 py-1.5 text-neutral-700 whitespace-nowrap max-w-[120px] truncate">
                                            {val !== null && val !== undefined ? String(val) : '—'}
                                        </td>
                                    );
                                })}
                                {hasMoreCols && <td className="px-2 py-1.5 text-neutral-300">…</td>}
                            </tr>
                        ))}
                    </tbody>
                </table>
            </div>
            {hasMoreRows && (
                <div className="text-center text-[10px] text-neutral-400 py-1.5 bg-neutral-50 border-t border-neutral-100">
                    +{rows.length - 5} more rows
                </div>
            )}
        </div>
    );
}

// ══════════════════════════════════════════════════════════════════════════════
// SUB-COMPONENT: CHART THUMBNAILS (for EDA/Visualize with chart URLs)
// ══════════════════════════════════════════════════════════════════════════════
function ChartThumbnails({ chartUrls }: { chartUrls: string[] | string }) {
    let parsedUrls = chartUrls;
    if (typeof chartUrls === 'string') {
        try { parsedUrls = JSON.parse(chartUrls); } catch (e) { return null; }
    }
    if (!Array.isArray(parsedUrls) || parsedUrls.length === 0) return null;

    return (
        <div className="mt-3">
            <p className="text-[10px] font-semibold text-neutral-500 uppercase tracking-wider mb-2">Generated Charts</p>
            <div className="grid grid-cols-3 gap-2">
                {parsedUrls.slice(0, 6).map((url: string, i: number) => (
                    <a
                        key={i}
                        href={url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="block aspect-square rounded-lg overflow-hidden border border-neutral-200 bg-white hover:border-violet-400 hover:shadow-md transition-all duration-200 group"
                    >
                        <img
                            src={url}
                            alt={`Chart ${i + 1}`}
                            className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-200"
                            onError={(e) => {
                                (e.target as HTMLImageElement).style.display = 'none';
                            }}
                        />
                    </a>
                ))}
            </div>
        </div>
    );
}

// ══════════════════════════════════════════════════════════════════════════════
// SUB-COMPONENT: MODEL CARD (for train_prediction_model)
// ══════════════════════════════════════════════════════════════════════════════
function ModelCard({ metrics }: { metrics: Record<string, any> }) {
    const { model_type, task_type, target_column, accuracy, f1, precision, recall, r2, rmse } = metrics;

    return (
        <div className="mt-3 p-3 rounded-lg bg-white/60 border border-neutral-100 space-y-2">
            <div className="grid grid-cols-2 gap-2">
                {model_type && (
                    <div className="p-2 rounded-md bg-amber-100/50">
                        <p className="text-[9px] uppercase text-amber-600 font-semibold tracking-wider">Model</p>
                        <p className="text-sm font-bold text-amber-900">{model_type}</p>
                    </div>
                )}
                {(accuracy || r2) && (
                    <div className="p-2 rounded-md bg-green-100/50">
                        <p className="text-[9px] uppercase text-green-600 font-semibold tracking-wider">
                            {task_type === 'regression' ? 'R²' : 'Accuracy'}
                        </p>
                        <p className="text-sm font-bold text-green-900">
                            {accuracy ? `${(Number(accuracy) * 100).toFixed(1)}%` : r2 ? String(r2) : 'N/A'}
                        </p>
                    </div>
                )}
                {target_column && (
                    <div className="p-2 rounded-md bg-blue-100/50">
                        <p className="text-[9px] uppercase text-blue-600 font-semibold tracking-wider">Target</p>
                        <p className="text-xs font-semibold text-blue-900">{target_column}</p>
                    </div>
                )}
                {(f1 || rmse) && (
                    <div className="p-2 rounded-md bg-purple-100/50">
                        <p className="text-[9px] uppercase text-purple-600 font-semibold tracking-wider">
                            {task_type === 'regression' ? 'RMSE' : 'F1 Score'}
                        </p>
                        <p className="text-xs font-semibold text-purple-900">
                            {f1 ? `${(Number(f1) * 100).toFixed(1)}%` : rmse ? String(rmse) : 'N/A'}
                        </p>
                    </div>
                )}
            </div>
        </div>
    );
}


// ══════════════════════════════════════════════════════════════════════════════
// SUB-COMPONENT: ANIMATED METRIC COUNTER
// ══════════════════════════════════════════════════════════════════════════════
function AnimatedMetric({ value, label, className }: { value: string | number; label: string; className?: string }) {
    const [displayed, setDisplayed] = useState<string | number>(0);
    const ref = useRef<HTMLDivElement>(null);

    useEffect(() => {
        if (typeof value === 'number') {
            const duration = 800;
            const start = performance.now();
            const animate = (now: number) => {
                const progress = Math.min((now - start) / duration, 1);
                // Ease out expo
                const eased = progress === 1 ? 1 : 1 - Math.pow(2, -10 * progress);
                setDisplayed(Number((eased * value).toFixed(1)));
                if (progress < 1) requestAnimationFrame(animate);
            };
            requestAnimationFrame(animate);
        } else {
            setDisplayed(value);
        }
    }, [value]);

    return (
        <div ref={ref} className={`flex flex-col items-center justify-center ${className || ''}`}>
            <p className="text-xl font-black tracking-tight">{displayed}{typeof value === 'number' ? '%' : ''}</p>
            <p className="text-[9px] uppercase tracking-widest opacity-80 font-bold mt-0.5">{label}</p>
        </div>
    );
}

// ══════════════════════════════════════════════════════════════════════════════
// NEW SUB-COMPONENTS: CONFIDENCE BADGE & STANDARD METRICS CARD
// ══════════════════════════════════════════════════════════════════════════════

function ConfidenceBadge({ score }: { score: number }) {
    if (score >= 90) {
        return (
            <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-green-100/80 border border-green-200">
                <div className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
                <span className="text-[10px] font-bold text-green-800 uppercase tracking-widest">High Confidence</span>
            </div>
        );
    } else if (score >= 75) {
        return (
            <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-amber-100/80 border border-amber-200">
                 <div className="w-2 h-2 rounded-full bg-amber-500" />
                 <span className="text-[10px] font-bold text-amber-800 uppercase tracking-widest">Moderate</span>
            </div>
        );
    } else {
        return (
            <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-red-100/80 border border-red-200">
                 <div className="w-2 h-2 rounded-full bg-red-500" />
                 <span className="text-[10px] font-bold text-red-800 uppercase tracking-widest">Low Confidence</span>
            </div>
        );
    }
}

function StandardMetricsCard({ quality, confidence, coverage }: { quality?: number, confidence?: number, coverage?: number }) {
    if (quality === undefined && confidence === undefined && coverage === undefined) return null;
    
    return (
        <div className="mt-3 p-3.5 rounded-xl bg-gradient-to-br from-white to-neutral-50/50 border border-neutral-200 shadow-xs space-y-3">
            <div className="flex items-center justify-between">
                <p className="text-[10px] font-bold text-neutral-500 uppercase tracking-widest flex items-center gap-1.5">
                    <Sparkles className="w-3.5 h-3.5 text-violet-500" />
                    System Analysis
                </p>
                {confidence !== undefined && <ConfidenceBadge score={confidence} />}
            </div>
            
            <div className="grid grid-cols-3 gap-0 divide-x divide-neutral-100/80 border-t border-neutral-100/80 pt-3">
                {quality !== undefined && (
                    <div className="px-2 text-center">
                        <AnimatedMetric value={quality} label="Quality" className="text-violet-600" />
                    </div>
                )}
                {confidence !== undefined && (
                    <div className="px-2 text-center">
                        <AnimatedMetric value={confidence} label="Confidence" className="text-blue-600" />
                    </div>
                )}
                {coverage !== undefined && (
                    <div className="px-2 text-center">
                        <AnimatedMetric value={coverage} label="Coverage" className="text-emerald-600" />
                    </div>
                )}
            </div>
        </div>
    );
}



// ══════════════════════════════════════════════════════════════════════════════
// TOOL-SPECIFIC DETAILS RENDERER
// ══════════════════════════════════════════════════════════════════════════════
function ToolSpecificDetails({ toolName, metrics, theme }: { toolName: string; metrics: Record<string, any>; theme: any }) {
    const n = toolName.toLowerCase();

    // ─── BALANCE: Before/After bar chart ───
    if (n.includes('balance') && (metrics.original_counts || metrics.new_counts)) {
        return (
            <BeforeAfterBar
                label="Class Distribution"
                before={metrics.original_counts || {}}
                after={metrics.new_counts || {}}
                color="bg-emerald-500"
            />
        );
    }

    // ─── TRAIN MODEL: Model card ───
    if ((n.includes('train') || n.includes('model')) && (metrics.model_type || metrics.accuracy || metrics.r2)) {
        return <ModelCard metrics={metrics} />;
    }

    // ─── SQL QUERY: Data table ───
    const previewRows = metrics.preview_rows || metrics['preview rows'];
    if ((n.includes('sql') || n.includes('query')) && previewRows?.length > 0) {
        return (
            <div className="space-y-2 mt-2">
                {(metrics.query_executed || metrics['query executed']) && (
                    <div className="p-2.5 bg-neutral-900 rounded-lg overflow-x-auto border border-neutral-800">
                        <code className="text-xs font-mono text-cyan-400">
                            {metrics.query_executed || metrics['query executed']}
                        </code>
                    </div>
                )}
                <MiniDataTable
                    columns={metrics.columns || []}
                    rows={previewRows}
                />
            </div>
        );
    }

    // ─── VISUALIZE / EDA: Chart thumbnails + chart_type/columns_used pills ───
    if ((n.includes('visualize') || n.includes('eda') || n.includes('analyze'))) {
        const chartUrls = metrics.chart_urls || metrics['chart urls'];
        const analysesRun = metrics.analyses_run || metrics['analyses run'];
        return (
            <div className="space-y-2">
                {/* Chart type + columns used pills */}
                {(metrics.chart_type || metrics.columns_used || analysesRun) && (
                    <div className="flex flex-wrap gap-1.5 mt-2">
                        {analysesRun && (
                            <span className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-medium border ${theme.pill}`}>
                                {analysesRun} analyses run
                            </span>
                        )}
                        {metrics.chart_type && (
                            <span className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-medium border ${theme.pillAccent}`}>
                                {metrics.chart_type}
                            </span>
                        )}
                        {Array.isArray(metrics.columns_used) && metrics.columns_used.map((col: string) => (
                            <span key={col} className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-medium border ${theme.pill}`}>
                                {col}
                            </span>
                        ))}
                    </div>
                )}
                {/* Chart thumbnails */}
                {chartUrls?.length > 0 && <ChartThumbnails chartUrls={chartUrls} />}
            </div>
        );
    }

    // ─── IMPUTE: Missing values per column (single-sided bar) ───
    if (n.includes('impute') && metrics.missing_before && typeof metrics.missing_before === 'object') {
        const entries = Object.entries(metrics.missing_before as Record<string, number>);
        if (entries.length > 0) {
            const max = Math.max(...entries.map(([, v]) => Number(v) || 0), 1);
            return (
                <div className="mt-3 p-3 rounded-lg bg-white/60 border border-neutral-100">
                    <p className="text-[10px] font-semibold text-neutral-500 uppercase tracking-wider mb-2">Missing Values by Column (Before Imputation)</p>
                    <div className="space-y-1.5">
                        {entries.slice(0, 8).map(([col, val]) => {
                            const pct = (Number(val) / max) * 100;
                            return (
                                <div key={col} className="flex items-center gap-2">
                                    <span className="text-[11px] text-neutral-600 w-24 truncate font-medium">{col}</span>
                                    <div className="flex-1 h-2 bg-neutral-100 rounded-full overflow-hidden">
                                        <div className="h-full bg-teal-400 rounded-full transition-all" style={{ width: `${pct}%` }} />
                                    </div>
                                    <span className="text-[10px] text-neutral-500 w-8 text-right font-mono">{val}</span>
                                </div>
                            );
                        })}
                    </div>
                </div>
            );
        }
    }

    // ─── OUTLIERS: Per-column bar chart ───
    if (n.includes('outlier') && metrics.outliers_by_column && typeof metrics.outliers_by_column === 'object') {
        const entries = Object.entries(metrics.outliers_by_column as Record<string, number>);
        if (entries.length > 0) {
            const max = Math.max(...entries.map(([, v]) => Number(v) || 0), 1);
            return (
                <div className="mt-3 p-3 rounded-lg bg-white/60 border border-neutral-100">
                    <p className="text-[10px] font-semibold text-neutral-500 uppercase tracking-wider mb-2">Outliers by Column</p>
                    <div className="space-y-1.5">
                        {entries.slice(0, 10).map(([col, val]) => {
                            const pct = (Number(val) / max) * 100;
                            return (
                                <div key={col} className="flex items-center gap-2">
                                    <span className="text-[11px] text-neutral-600 w-24 truncate font-medium">{col}</span>
                                    <div className="flex-1 h-2 bg-neutral-100 rounded-full overflow-hidden">
                                        <div className="h-full bg-rose-400 rounded-full transition-all" style={{ width: `${pct}%` }} />
                                    </div>
                                    <span className="text-[10px] text-neutral-500 w-8 text-right font-mono">{val}</span>
                                </div>
                            );
                        })}
                    </div>
                    {metrics.outlier_percentage != null && (
                        <p className="text-[11px] text-rose-600 font-semibold mt-2">
                            {metrics.outlier_percentage}% of rows contain outliers
                        </p>
                    )}
                </div>
            );
        }
    }

    // ─── PII: Shield badge + columns + reasons ───
    if ((n.includes('pii') || n.includes('sanitize')) && (metrics.pii_detected != null || metrics.pii_columns || metrics.columns_removed)) {
        const detected = metrics.pii_detected;
        const cols = metrics.pii_columns || [];
        const removed = metrics.columns_removed || [];
        const reasons = metrics.reasons || {};
        return (
            <div className="mt-3 p-3 rounded-lg bg-white/60 border border-neutral-100 space-y-2">
                {/* Shield badge */}
                <div className="flex items-center gap-2">
                    <div className={`w-6 h-6 rounded-full flex items-center justify-center ${detected ? 'bg-red-100' : 'bg-green-100'}`}>
                        <Shield className={`w-3.5 h-3.5 ${detected ? 'text-red-600' : 'text-green-600'}`} />
                    </div>
                    <span className={`text-sm font-semibold ${detected ? 'text-red-800' : 'text-green-800'}`}>
                        {detected ? 'PII Detected' : 'No PII Found'}
                    </span>
                </div>

                {/* PII columns as pills */}
                {cols.length > 0 && (
                    <div className="flex flex-wrap gap-1">
                        {cols.map((col: string) => (
                            <span key={col} className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-medium bg-red-100 text-red-700 border border-red-200">
                                ⚠ {col}
                            </span>
                        ))}
                    </div>
                )}

                {/* Removed columns */}
                {removed.length > 0 && (
                    <div>
                        <p className="text-[10px] font-semibold text-neutral-500 uppercase tracking-wider mb-1">Removed</p>
                        <div className="flex flex-wrap gap-1">
                            {removed.map((col: string) => (
                                <span key={col} className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-medium bg-red-50 text-red-600 border border-red-200 line-through">
                                    {col}
                                </span>
                            ))}
                        </div>
                    </div>
                )}

                {/* Reasons table */}
                {Object.keys(reasons).length > 0 && (
                    <div className="mt-1">
                        <p className="text-[10px] font-semibold text-neutral-500 uppercase tracking-wider mb-1">Reasons</p>
                        <div className="space-y-0.5">
                            {Object.entries(reasons).slice(0, 5).map(([col, reason]) => (
                                <div key={col} className="flex gap-2 text-[11px]">
                                    <span className="text-neutral-500 font-medium shrink-0">{col}:</span>
                                    <span className="text-neutral-700">{String(reason)}</span>
                                </div>
                            ))}
                        </div>
                    </div>
                )}
            </div>
        );
    }

    // ─── PRIVACY EVAL: Risk level badge ───
    if (n.includes('privacy') && metrics.risk_level) {
        const riskColors: Record<string, string> = {
            low: 'bg-green-100 text-green-800 border-green-200',
            medium: 'bg-yellow-100 text-yellow-800 border-yellow-200',
            high: 'bg-red-100 text-red-800 border-red-200',
        };
        const color = riskColors[metrics.risk_level.toLowerCase()] || riskColors.medium;
        return (
            <div className="mt-3 flex items-center gap-3">
                <span className={`inline-flex items-center px-3 py-1.5 rounded-full text-xs font-bold border ${color}`}>
                    Risk: {metrics.risk_level.toUpperCase()}
                </span>
                {metrics.privacy_score != null && (
                    <span className="text-sm text-neutral-600 font-medium">
                        Score: {metrics.privacy_score}
                    </span>
                )}
            </div>
        );
    }

    return null;
}


// ══════════════════════════════════════════════════════════════════════════════
// GENERIC METRICS PILLS (fallback for tools without specific renderers)
// ══════════════════════════════════════════════════════════════════════════════
function GenericMetricsPills({ metrics, theme }: { metrics: Record<string, any>; theme: any }) {
    // Filter out complex data already handled by specific renderers
    const skipExact = new Set([
        'original_counts', 'new_counts', 'preview_rows', 'chart_urls', 'feature_importance', 
        'columns', 'columns_used', 'missing_before', 'missing_after', 'train_test_split', 
        'outliers_by_column', 'pii_columns', 'columns_removed', 'reasons', 'vulpix_quality', 
        'vulpix_confidence', 'vulpix_coverage', 'analyses_run', 'analyses run', 'chart urls', 
        'preview rows', 'query executed', 'rows returned', 'dataset_url', 'output_summary'
    ]);
    
    const entries = Object.entries(metrics).filter(([k, v]) => {
        // Aggressively filter out unformatted URLs, preview arrays, and explicit skips
        const kLower = k.toLowerCase().trim();
        if (skipExact.has(kLower) || skipExact.has(kLower.replace(/ /g, '_'))) return false;
        
        // Exclude specific fragments that point to visually distinct components we don't want as pills
        if (
            kLower.includes("url") || 
            kLower.includes("preview") || 
            kLower.includes("column") || 
            kLower.includes("analyses_run") || 
            kLower.includes("analyses run") ||
            kLower.includes("query executed")
        ) {
            return false; 
        }

        if (v === null || v === undefined || v === '') return false;
        
        // Treat strings that look like arrays or objects as objects
        if (typeof v === 'string' && ((v.startsWith('[') && v.endsWith(']')) || (v.startsWith('{') && v.endsWith('}')))) {
            return false;
        }
        
        return typeof v !== 'object';
    });

    if (entries.length === 0) return null;

    return (
        <div className="flex flex-wrap gap-1.5 mt-2.5">
            {entries.map(([key, value]) => (
                <span
                    key={key}
                    className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-medium border ${theme.pill}`}
                >
                    {key.replace(/_/g, ' ')}: {String(value)}
                </span>
            ))}
        </div>
    );
}


// ══════════════════════════════════════════════════════════════════════════════
// MAIN COMPONENT
// ══════════════════════════════════════════════════════════════════════════════
export function WorkflowStepsSummary({ steps }: WorkflowStepsSummaryProps) {
    const [isCollapsed, setIsCollapsed] = useState(false);
    const [expandedTraces, setExpandedTraces] = useState<Set<number>>(new Set());

    if (!steps || steps.length === 0) return null;

    const completedCount = steps.filter(s => s.status === 'completed').length;
    const failedCount = steps.filter(s => s.status === 'failed').length;
    const totalTime = steps.reduce((acc, s) => acc + (s.elapsed_ms || 0), 0);

    const toggleTrace = (idx: number) => {
        setExpandedTraces(prev => {
            const next = new Set(prev);
            next.has(idx) ? next.delete(idx) : next.add(idx);
            return next;
        });
    };

    return (
        <div className="mb-5">
            {/* ── Header bar ── */}
            <button
                onClick={() => setIsCollapsed(!isCollapsed)}
                className="w-full flex items-center gap-2.5 px-3 py-2 text-left hover:bg-neutral-50 rounded-lg transition-colors mb-2"
            >
                <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-violet-500 to-fuchsia-500 flex items-center justify-center shrink-0 shadow-sm">
                    <Wrench className="w-3.5 h-3.5 text-white" />
                </div>
                <span className="text-sm font-semibold text-neutral-700 flex-1">
                    {completedCount} tool{completedCount !== 1 ? 's' : ''} executed
                    {failedCount > 0 && <span className="text-red-500 ml-1 font-normal">({failedCount} failed)</span>}
                </span>
                {totalTime > 0 && (
                    <span className="text-xs text-neutral-400 flex items-center gap-1">
                        <Clock className="w-3 h-3" />
                        {formatElapsed(totalTime)} total
                    </span>
                )}
                {isCollapsed
                    ? <ChevronDown className="w-4 h-4 text-neutral-400 shrink-0" />
                    : <ChevronUp className="w-4 h-4 text-neutral-400 shrink-0" />
                }
            </button>

            {/* ── ResultCards ── */}
            {!isCollapsed && (
                <div className="space-y-3">
                    {steps.map((step, idx) => {
                        const theme = getToolTheme(step.tool_name);
                        const isFailed = step.status === 'failed';

                        return (
                            <div
                                key={idx}
                                className={`rounded-xl overflow-hidden border transition-all duration-300 animate-in fade-in slide-in-from-bottom-2 ${isFailed ? 'bg-red-50 border-red-200' : `${theme.bg} ${theme.border}`
                                    }`}
                                style={{ animationDelay: `${idx * 80}ms` }}
                            >
                                {/* ▸ Gradient Header Bar */}
                                <div className={`h-1 bg-gradient-to-r ${isFailed ? 'from-red-500 to-rose-500' : theme.gradient}`} />

                                {/* ▸ Card Content */}
                                <div className="px-4 py-3">
                                    <div className="flex items-start gap-3">
                                        {/* Status Icon */}
                                        <div className={`shrink-0 w-8 h-8 rounded-lg flex items-center justify-center mt-0.5 bg-gradient-to-br ${isFailed ? 'from-red-500 to-rose-500' : theme.gradient
                                            } shadow-sm`}>
                                            {isFailed
                                                ? <AlertCircle className="w-4 h-4 text-white" />
                                                : getToolIcon(step.tool_name)
                                            }
                                        </div>

                                        {/* Text Content */}
                                        <div className="flex-1 min-w-0">
                                            <h4 className={`text-sm font-semibold leading-tight ${isFailed ? 'text-red-900' : theme.title}`}>
                                                {step.description || step.tool_name.replace(/_/g, ' ')}
                                            </h4>

                                            {/* Output Summary — medium sized, fully visible */}
                                            {step.output_summary && (
                                                <p className={`text-xs mt-1.5 leading-relaxed ${isFailed ? 'text-red-700' : theme.desc}`}>
                                                    {step.output_summary}
                                                </p>
                                            )}

                                            {/* Generic Metrics Pills */}
                                            {step.metrics && <GenericMetricsPills metrics={step.metrics} theme={theme} />}
                                        </div>

                                        {/* Elapsed + Trace toggle */}
                                        <div className="flex items-center gap-1.5 shrink-0 mt-1">
                                            {step.elapsed_ms && step.elapsed_ms > 0 && (
                                                <span className="text-[11px] text-neutral-400 flex items-center gap-0.5 tabular-nums">
                                                    <Clock className="w-3 h-3" />
                                                    {formatElapsed(step.elapsed_ms)}
                                                </span>
                                            )}
                                            {step.trace && step.trace.length > 0 && (
                                                <button
                                                    onClick={() => toggleTrace(idx)}
                                                    className="p-1.5 rounded-lg hover:bg-black/5 transition-colors"
                                                    title="View execution trace"
                                                >
                                                    <Terminal className={`w-3.5 h-3.5 ${expandedTraces.has(idx) ? 'text-violet-600' : 'text-neutral-400'}`} />
                                                </button>
                                            )}
                                        </div>
                                    </div>

                                    {/* ▸ Tool-Specific Rich Details */}
                                    {step.metrics && (
                                        <>
                                            <ToolSpecificDetails toolName={step.tool_name} metrics={step.metrics} theme={theme} />
                                            {/* Standard Metrics Card */}
                                            <StandardMetricsCard 
                                                quality={step.metrics.vulpix_quality}
                                                confidence={step.metrics.vulpix_confidence}
                                                coverage={step.metrics.vulpix_coverage}
                                            />
                                        </>
                                    )}
                                </div>

                                {/* ▸ Trace Log (expandable) */}
                                {expandedTraces.has(idx) && step.trace && step.trace.length > 0 && (
                                    <div className="mx-3 mb-3 p-3 bg-neutral-900 rounded-lg overflow-x-auto">
                                        <div className="flex items-center gap-1.5 mb-2">
                                            <Terminal className="w-3 h-3 text-neutral-500" />
                                            <span className="text-[10px] font-mono text-neutral-500 uppercase tracking-wider">Execution Trace</span>
                                        </div>
                                        {step.trace.map((entry: string, tidx: number) => (
                                            <p key={tidx} className="text-xs font-mono text-neutral-300 leading-relaxed">
                                                <span className="text-neutral-600 mr-2">{tidx + 1}.</span>
                                                {entry}
                                            </p>
                                        ))}
                                    </div>
                                )}
                            </div>
                        );
                    })}
                </div>
            )}
        </div>
    );
}
