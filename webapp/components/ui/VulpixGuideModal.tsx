'use client';

import React, { useState } from 'react';
import {
  X,
  Search,
  Database,
  BarChart3,
  Shield,
  Cog,
  Brain,
  FileText,
  ChevronRight,
  Sparkles,
  ArrowRight,
} from 'lucide-react';

interface VulpixGuideModalProps {
  isOpen: boolean;
  onClose: () => void;
}

/* ------------------------------------------------------------------ */
/*  Data                                                               */
/* ------------------------------------------------------------------ */

const CAPABILITY_GROUPS = [
  {
    id: 'explore',
    label: 'Explore',
    icon: Search,
    color: 'from-blue-500 to-cyan-500',
    bg: 'bg-blue-50',
    text: 'text-blue-700',
    border: 'border-blue-200',
    items: [
      { name: 'Dataset Profiling', desc: 'Column statistics, correlations, missing-value ratios' },
      { name: 'Exploratory Analysis', desc: 'Hypothesis testing, distribution checks, validity audits' },
      { name: 'Visualization', desc: 'Auto-selected histograms, boxplots and heatmaps' },
    ],
  },
  {
    id: 'clean',
    label: 'Clean & Enrich',
    icon: Database,
    color: 'from-emerald-500 to-teal-500',
    bg: 'bg-emerald-50',
    text: 'text-emerald-700',
    border: 'border-emerald-200',
    items: [
      { name: 'Missing-Value Imputation', desc: 'Context-aware fill strategies beyond brute-force medians' },
      { name: 'Outlier Detection', desc: 'Z-score and Isolation Forest anomaly flagging' },
      { name: 'Natural-Language SQL', desc: 'Filter, aggregate and segment with plain English via DuckDB' },
      { name: 'Dataset Joining', desc: 'Merge fragmented tables on shared keys automatically' },
    ],
  },
  {
    id: 'engineer',
    label: 'Feature Engineering',
    icon: Cog,
    color: 'from-amber-500 to-orange-500',
    bg: 'bg-amber-50',
    text: 'text-amber-700',
    border: 'border-amber-200',
    items: [
      { name: 'Codebox Processing', desc: 'Safe Python execution for arithmetic, dates and string ops' },
      { name: 'LLM Pattern Recognition', desc: 'Generate categorical labels or summaries from free-form text' },
    ],
  },
  {
    id: 'privacy',
    label: 'Privacy & Synthesis',
    icon: Shield,
    color: 'from-violet-500 to-purple-500',
    bg: 'bg-violet-50',
    text: 'text-violet-700',
    border: 'border-violet-200',
    items: [
      { name: 'Synthetic Data Generation', desc: 'Statistically faithful datasets without exposing real records' },
      { name: 'PII Detection & Sanitization', desc: 'Flag, hash or redact personal identifiers before processing' },
      { name: 'Privacy Evaluation', desc: 'Simulated re-identification attacks and vulnerability scoring' },
    ],
  },
  {
    id: 'model',
    label: 'Model & Predict',
    icon: Brain,
    color: 'from-rose-500 to-pink-500',
    bg: 'bg-rose-50',
    text: 'text-rose-700',
    border: 'border-rose-200',
    items: [
      { name: 'Class Balancing', desc: 'SMOTE, oversampling and undersampling for skewed targets' },
      { name: 'Model Training', desc: 'Auto-detect task type; train XGBoost, Random Forest and more' },
      { name: 'Model Inference', desc: 'Apply a trained model to new batches instantly' },
      { name: 'Business Insights', desc: 'Executive-ready summaries synthesized from analysis outputs' },
    ],
  },
];

const PIPELINES = [
  {
    title: 'PII-Safe Data Generation',
    subtitle: 'Healthcare, Finance & HR',
    prompt:
      '"Sanitize PII from my clinical trial data, then generate 8 000 synthetic rows preserving the patient distribution."',
    steps: ['Sanitize PII', 'Generate Synthetic Data'],
    accent: 'violet',
  },
  {
    title: 'End-to-End Data Science',
    subtitle: 'Clean, balance and model in one prompt',
    prompt:
      '"Impute missing manager names, calculate tenure from hire_date, balance the left_company column, then train a predictive model."',
    steps: ['Impute Missing', 'Codebox Math', 'Balance Classes', 'Train Model'],
    accent: 'blue',
  },
  {
    title: 'Executive Intelligence',
    subtitle: 'From raw data to board-ready insights',
    prompt:
      '"Profile my e-commerce dataset, run full EDA with a correlation matrix, generate business insights, and visualize the top 5 categories by revenue."',
    steps: ['Profile', 'EDA', 'Insights', 'Visualize'],
    accent: 'emerald',
  },
];

const BEST_PRACTICES = [
  {
    number: '01',
    title: 'Name your columns explicitly',
    desc: 'Specify exact column names so the orchestrator resolves them without ambiguity.',
    example: '"Balance the Survived column"',
  },
  {
    number: '02',
    title: 'Provide exact formulas for derived values',
    desc: 'When creating computed columns, state the arithmetic clearly.',
    example: '"tax = price * 0.18"',
  },
  {
    number: '03',
    title: 'Use sequential language',
    desc: 'Words like first, then, next and finally help the orchestrator order tools correctly.',
    example: '"First impute, then balance, finally train"',
  },
  {
    number: '04',
    title: 'Separate text tasks from math tasks',
    desc: 'Request LLMs for reading text and creating summaries; request Codebox for arithmetic and date parsing.',
    example: '"Use an LLM to label sentiment; use Codebox to calculate totals"',
  },
];

/* ------------------------------------------------------------------ */
/*  Sub-components                                                     */
/* ------------------------------------------------------------------ */

function TabButton({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      onClick={onClick}
      className={`relative px-5 py-2.5 text-sm font-semibold rounded-lg transition-all duration-200 ${
        active
          ? 'bg-neutral-900 text-white shadow-lg shadow-neutral-900/20'
          : 'text-neutral-500 hover:text-neutral-800 hover:bg-neutral-100'
      }`}
    >
      {children}
    </button>
  );
}

function PipelineCard({
  title,
  subtitle,
  prompt,
  steps,
  accent,
}: (typeof PIPELINES)[number]) {
  const accentMap: Record<string, { bg: string; text: string; dot: string; border: string }> = {
    violet: { bg: 'bg-violet-50', text: 'text-violet-700', dot: 'bg-violet-400', border: 'border-violet-200' },
    blue: { bg: 'bg-blue-50', text: 'text-blue-700', dot: 'bg-blue-400', border: 'border-blue-200' },
    emerald: { bg: 'bg-emerald-50', text: 'text-emerald-700', dot: 'bg-emerald-400', border: 'border-emerald-200' },
  };
  const a = accentMap[accent] ?? accentMap.violet;

  return (
    <div className={`rounded-xl border ${a.border} ${a.bg}/40 p-5 flex flex-col gap-3 hover:shadow-md transition-shadow`}>
      <div>
        <h4 className="text-base font-bold text-neutral-900">{title}</h4>
        <p className="text-xs text-neutral-500 mt-0.5">{subtitle}</p>
      </div>
      <p className="text-sm italic text-neutral-600 leading-relaxed border-l-2 border-neutral-300 pl-3">
        {prompt}
      </p>
      <div className="flex items-center gap-1.5 flex-wrap mt-auto pt-2">
        {steps.map((s, i) => (
          <React.Fragment key={s}>
            <span className={`text-xs font-semibold ${a.text} ${a.bg} px-2.5 py-1 rounded-md`}>
              {s}
            </span>
            {i < steps.length - 1 && <ArrowRight size={12} className="text-neutral-400 shrink-0" />}
          </React.Fragment>
        ))}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Main Component                                                     */
/* ------------------------------------------------------------------ */

export function VulpixGuideModal({ isOpen, onClose }: VulpixGuideModalProps) {
  const [tab, setTab] = useState<'capabilities' | 'pipelines' | 'practices'>('capabilities');
  const [expandedGroup, setExpandedGroup] = useState<string | null>('explore');

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="bg-white rounded-2xl w-full max-w-4xl max-h-[88vh] flex flex-col shadow-2xl animate-in zoom-in-95 duration-200 overflow-hidden">

        {/* ── Header ─────────────────────────────────────── */}
        <div className="relative px-8 pt-8 pb-5 border-b border-neutral-100">
          {/* subtle gradient line at top */}
          <div className="absolute top-0 left-0 right-0 h-[3px] bg-gradient-to-r from-violet-500 via-blue-500 to-emerald-400" />

          <div className="flex items-start justify-between">
            <div>
              <h2 className="text-2xl font-extrabold text-neutral-900 tracking-tight">
                Vulpix Platform Guide
              </h2>
              <p className="text-sm text-neutral-500 mt-1 max-w-lg leading-relaxed">
                A concise reference for every capability available through natural-language prompts.
                Chain tools together to build production-ready data pipelines in seconds.
              </p>
            </div>
            <button
              onClick={onClose}
              className="p-2 text-neutral-400 hover:text-neutral-900 hover:bg-neutral-100 rounded-lg transition-colors shrink-0"
            >
              <X size={20} />
            </button>
          </div>

          {/* Tabs */}
          <div className="flex gap-1.5 mt-5">
            <TabButton active={tab === 'capabilities'} onClick={() => setTab('capabilities')}>
              Capabilities
            </TabButton>
            <TabButton active={tab === 'pipelines'} onClick={() => setTab('pipelines')}>
              Pipeline Blueprints
            </TabButton>
            <TabButton active={tab === 'practices'} onClick={() => setTab('practices')}>
              Best Practices
            </TabButton>
          </div>
        </div>

        {/* ── Content ────────────────────────────────────── */}
        <div className="flex-1 overflow-y-auto p-8 scrollbar-thin scrollbar-thumb-neutral-200">

          {/* ---------- TAB: Capabilities ---------- */}
          {tab === 'capabilities' && (
            <div className="space-y-3">
              {CAPABILITY_GROUPS.map((group) => {
                const Icon = group.icon;
                const open = expandedGroup === group.id;
                return (
                  <div
                    key={group.id}
                    className={`rounded-xl border transition-all duration-200 ${
                      open ? `${group.border} shadow-sm` : 'border-neutral-200'
                    }`}
                  >
                    <button
                      onClick={() => setExpandedGroup(open ? null : group.id)}
                      className="flex items-center gap-3 w-full p-4 text-left group"
                    >
                      <div
                        className={`w-9 h-9 rounded-lg bg-gradient-to-br ${group.color} flex items-center justify-center shadow-sm`}
                      >
                        <Icon size={18} className="text-white" />
                      </div>
                      <span className="text-sm font-bold text-neutral-900 flex-1">{group.label}</span>
                      <span className="text-xs text-neutral-400 mr-2">
                        {group.items.length} tool{group.items.length > 1 ? 's' : ''}
                      </span>
                      <ChevronRight
                        size={16}
                        className={`text-neutral-400 transition-transform duration-200 ${open ? 'rotate-90' : ''}`}
                      />
                    </button>

                    {open && (
                      <div className="px-4 pb-4 pt-1 grid sm:grid-cols-2 gap-2.5">
                        {group.items.map((item) => (
                          <div
                            key={item.name}
                            className={`${group.bg} rounded-lg p-3.5 border ${group.border}/60`}
                          >
                            <h4 className={`text-sm font-semibold ${group.text}`}>{item.name}</h4>
                            <p className="text-xs text-neutral-600 mt-1 leading-relaxed">{item.desc}</p>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          {/* ---------- TAB: Pipelines ---------- */}
          {tab === 'pipelines' && (
            <div className="space-y-6">
              <div>
                <h3 className="text-lg font-bold text-neutral-900">Ready-Made Pipeline Blueprints</h3>
                <p className="text-sm text-neutral-500 mt-1">
                  Copy a prompt below, adapt column names to your dataset, and Vulpix will orchestrate every step automatically.
                </p>
              </div>
              <div className="grid gap-4">
                {PIPELINES.map((p) => (
                  <PipelineCard key={p.title} {...p} />
                ))}
              </div>

              {/* Feature engineering callout */}
              <div className="rounded-xl border border-neutral-200 bg-neutral-50 p-5">
                <h4 className="text-sm font-bold text-neutral-900 mb-3">
                  Code vs. LLM  --  choosing the right tool
                </h4>
                <div className="grid sm:grid-cols-2 gap-3">
                  <div className="bg-white rounded-lg p-4 border border-neutral-200">
                    <p className="text-xs font-semibold text-amber-700 mb-1.5">Codebox  --  for math and dates</p>
                    <p className="text-xs text-neutral-600 italic">
                      "Calculate total_cost by multiplying unit_price by quantity, then add shipping_fee."
                    </p>
                  </div>
                  <div className="bg-white rounded-lg p-4 border border-neutral-200">
                    <p className="text-xs font-semibold text-violet-700 mb-1.5">LLM  --  for text and classification</p>
                    <p className="text-xs text-neutral-600 italic">
                      "Add a risk_category column using an LLM to label each transaction description as low, medium or high."
                    </p>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* ---------- TAB: Best Practices ---------- */}
          {tab === 'practices' && (
            <div className="space-y-6">
              <div>
                <h3 className="text-lg font-bold text-neutral-900">Prompting Best Practices</h3>
                <p className="text-sm text-neutral-500 mt-1">
                  Small adjustments in phrasing can dramatically improve results.
                  Follow these guidelines to get the most out of every prompt.
                </p>
              </div>

              <div className="space-y-4">
                {BEST_PRACTICES.map((bp) => (
                  <div
                    key={bp.number}
                    className="flex gap-5 group"
                  >
                    <div className="flex flex-col items-center shrink-0">
                      <span className="w-10 h-10 rounded-full bg-neutral-900 text-white flex items-center justify-center text-sm font-bold">
                        {bp.number}
                      </span>
                      <div className="flex-1 w-px bg-neutral-200 mt-2 group-last:hidden" />
                    </div>
                    <div className="pb-6">
                      <h4 className="text-sm font-bold text-neutral-900">{bp.title}</h4>
                      <p className="text-sm text-neutral-600 mt-1 leading-relaxed">{bp.desc}</p>
                      <p className="text-xs text-violet-600 italic mt-2 bg-violet-50 px-3 py-1.5 rounded-md inline-block border border-violet-200/60">
                        {bp.example}
                      </p>
                    </div>
                  </div>
                ))}
              </div>

              {/* Architecture callout */}
              <div className="rounded-xl bg-gradient-to-br from-neutral-900 to-neutral-800 p-6 text-white">
                <h4 className="text-sm font-bold mb-2 tracking-wide">How does it work?</h4>
                <p className="text-sm text-neutral-300 leading-relaxed">
                  When you submit a prompt, the Orchestrator analyses your intent and chains specialised
                  sub-agents together dynamically. Each agent transforms the data and hands the result to
                  the next, producing a fully traced, auditable pipeline -- all from a single sentence.
                </p>
                <div className="flex items-center gap-2 mt-4">
                  <Sparkles size={14} className="text-violet-400" />
                  <span className="text-xs text-neutral-400">Thinking-Agent Architecture</span>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* ── Footer ─────────────────────────────────────── */}
        <div className="p-4 border-t border-neutral-100 bg-neutral-50/80 rounded-b-2xl flex items-center justify-between">
          <p className="text-xs text-neutral-400">
            Vulpix adapts tools automatically. You focus on the question -- we handle the engineering.
          </p>
          <button
            onClick={onClose}
            className="px-5 py-2 bg-neutral-900 text-white text-sm font-semibold rounded-lg hover:bg-neutral-800 transition-colors shadow-sm"
          >
            Got it
          </button>
        </div>
      </div>
    </div>
  );
}
