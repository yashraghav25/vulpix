'use client';

import React from 'react';
import { Sparkles, Cog, Shield, BarChart3, Link2 } from 'lucide-react';

interface PromptCategory {
  id: string;
  label: string;
  icon: React.ReactNode;
}

interface PromptItem {
  id: string;
  category: string;
  text: string;
}

const categories: PromptCategory[] = [
  { id: 'generate', label: 'Generate', icon: <Sparkles size={16} /> },
  { id: 'process', label: 'Process', icon: <Cog size={16} /> },
  { id: 'secure', label: 'Secure', icon: <Shield size={16} /> },
  { id: 'analyze', label: 'Analyze', icon: <BarChart3 size={16} /> },
  { id: 'connect', label: 'Connect', icon: <Link2 size={16} /> },
];

const prompts: PromptItem[] = [
  {
    id: '1',
    category: 'generate',
    text: 'Synthetic Data Generation',
  },
  {
    id: '2',
    category: 'generate',
    text: 'LLM-Powered Transformations',
  },
  {
    id: '3',
    category: 'generate',
    text: 'Schema Inference',
  },
];

interface PromptSuggestionsProps {
  onSelectPrompt: (prompt: string) => void;
}

export function PromptSuggestions({ onSelectPrompt }: PromptSuggestionsProps) {
  const [activeCategory, setActiveCategory] = React.useState('generate');

  const filteredPrompts = prompts.filter((p) => p.category === activeCategory);

  return (
    <div className="w-full max-w-4xl mx-auto mt-8">
      <h3 className="text-sm font-medium text-neutral-500 mb-4 text-center font-body">
        Try out these dataset prompts
      </h3>

      {/* Category Tabs */}
      <div className="flex items-center justify-center gap-2 mb-6 flex-wrap">
        {categories.map((cat) => (
          <button
            key={cat.id}
            onClick={() => setActiveCategory(cat.id)}
            className={`flex items-center gap-2 px-4 py-2 rounded-full text-sm font-medium transition-all ${
              activeCategory === cat.id
                ? 'bg-violet-600 text-white shadow-md'
                : 'bg-white text-neutral-600 border border-neutral-200 hover:border-violet-300'
            }`}
          >
            {cat.icon}
            {cat.label}
          </button>
        ))}
      </div>

      {/* Prompt List */}
      <div className="bg-white border border-neutral-200 rounded-2xl p-6 shadow-sm">
        <div className="space-y-3">
          {filteredPrompts.map((prompt) => (
            <button
              key={prompt.id}
              onClick={() => onSelectPrompt(prompt.text)}
              className="w-full text-left px-4 py-3 bg-neutral-50 hover:bg-neutral-100 rounded-xl transition-colors group"
            >
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium text-neutral-900 font-body">
                  {prompt.text}
                </span>
                <svg
                  className="w-4 h-4 text-neutral-400 group-hover:text-violet-600 transition-colors"
                  fill="none"
                  viewBox="0 0 24 24"
                  stroke="currentColor"
                >
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                </svg>
              </div>
            </button>
          ))}
        </div>

        {/* Copy Prompt Button */}
        <div className="mt-4 pt-4 border-t border-neutral-200">
          <div className="bg-neutral-50 rounded-lg p-4">
            <p className="text-xs text-neutral-500 mb-2 font-mono leading-relaxed">
              Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat.
            </p>
            <button className="mt-2 px-4 py-2 bg-violet-600 hover:bg-violet-700 text-white text-sm font-medium rounded-lg transition-colors">
              Copy Prompt
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
