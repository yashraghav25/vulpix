'use client';

import React from 'react';
import { Sparkles, Cog, Shield, BarChart3, Link2, Search, Database } from 'lucide-react';
import { toast } from 'sonner';

interface PromptCategory {
  id: string;
  label: string;
  icon: React.ReactNode;
  prompts: string[];
}

const categories: PromptCategory[] = [
  {
    id: 'cleaning',
    label: 'Data Integrity',
    icon: <Cog size={16} />,
    prompts: [
      "Fill in the missing values in my dataset using the smartest method possible",
      "Find weird anomalous values in the 'Income' column and remove the outliers",
      "Balance my imbalanced 'Target' column to prepare for training",
      "Impute missing patient lab results and detects potential data quality issues",
      "Clean my messy sales dataset and prepare it for premium modeling",
      "Scan my CSV and automatically handle outliers, missing values, and skewed distributions"
    ]
  },
  {
    id: 'synthetic',
    label: 'Synthetic Generation',
    icon: <Sparkles size={16} />,
    prompts: [
      "Generate a completely new dataset of 5000 fake bank customers with age and balance",
      "Create 2500 more synthetic rows that preserve the statistical distribution of my current data",
      "Assess privacy risks and re-identification vulnerabilities on my synthetic dataset",
      "Produce privacy-safe synthetic samples that maintain all feature correlations",
      "Extend my e-commerce dataset with 1000 synthetic orders for testing",
      "Evaluate the statistical quality of my synthetic data against the original ground truth"
    ]
  },
  {
    id: 'viz',
    label: 'Insights & Viz',
    icon: <BarChart3 size={16} />,
    prompts: [
      "Run full Exploratory Data Analysis including correlation matrices and histograms",
      "Give me clear business insights and key takeaways in markdown from my Q4 sales",
      "Visualize top 5 product categories by revenue with high-fidelity charts",
      "Show me the relationship between customer age and total spend with plots",
      "Analyze my university student grades and identify significant statistical patterns",
      "Generate a narrative report of my data's demographics and performance trends"
    ]
  },
  {
    id: 'model',
    label: 'Intelligence',
    icon: <Database size={16} />,
    prompts: [
      "Train a high-performance model to predict customer churn based on history",
      "Calculate 'Net Profit' by subtracting expenses from revenue then train a model",
      "Build a classification pipeline: query 'Active' users -> balance -> train classifier",
      "Sanitize PII names and emails then train a fraud detection XGBoost model",
      "Train a regression model to forecast stock prices after removing price outliers",
      "Build a complete ML pipeline to predict 'Risk Category' from transaction text"
    ]
  }
];

interface PromptSuggestionsProps {
  onSelectPrompt: (prompt: string) => void;
}

export function PromptSuggestions({ onSelectPrompt }: PromptSuggestionsProps) {
  const [activeCategory, setActiveCategory] = React.useState('cleaning');
  const [activePromptIndex, setActivePromptIndex] = React.useState<number | null>(null);

  const activeCategoryData = categories.find(c => c.id === activeCategory);

  // To show text for the copy box, we need a selected prompt text. 
  // Let's just track the last clicked one or default to first?
  // Or maybe user clicks a list item and it populates the input AND updates the "preview" box?
  // The design shown in previous turn had a list and a copy box below. 
  // I will make clicking the list item select it (and populate input via onSelectPrompt).

  const promptsToShow = activeCategoryData?.prompts || [];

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
            onClick={() => {
              setActiveCategory(cat.id);
              setActivePromptIndex(null);
            }}
            className={`flex items-center gap-2 px-4 py-2 rounded-full text-sm font-medium transition-all ${activeCategory === cat.id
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
        <div className="space-y-3 max-h-[400px] overflow-y-auto pr-2">
          {promptsToShow.map((prompt, idx) => (
            <button
              key={idx}
              onClick={() => {
                onSelectPrompt(prompt); // Populates input
                setActivePromptIndex(idx);
              }}
              className={`w-full text-left px-4 py-3 rounded-xl transition-colors group ${activePromptIndex === idx ? 'bg-violet-50 ring-1 ring-violet-200' : 'bg-neutral-50 hover:bg-neutral-100'
                }`}
            >
              <div className="flex items-center justify-between">
                <span className={`text-sm font-medium font-body ${activePromptIndex === idx ? 'text-violet-900' : 'text-neutral-900'}`}>
                  {prompt}
                </span>
                <Sparkles
                  size={16}
                  className={`transition-colors ${activePromptIndex === idx ? 'text-violet-600' : 'text-neutral-400 group-hover:text-violet-600'}`}
                />
              </div>
            </button>
          ))}
        </div>

        {/* Copy Prompt Button */}
        {activePromptIndex !== null && (
          <div className="mt-4 pt-4 border-t border-neutral-200 animate-in fade-in slide-in-from-top-2">
            <div className="bg-neutral-50 rounded-lg p-4">
              <p className="text-xs text-neutral-600 mb-2 font-mono leading-relaxed break-words">
                {promptsToShow[activePromptIndex]}
              </p>
              <button
                onClick={() => {
                  navigator.clipboard.writeText(promptsToShow[activePromptIndex]);
                  toast.success("Prompt copied to clipboard!");
                }}
                className="mt-2 px-4 py-2 bg-violet-600 hover:bg-violet-700 text-white text-sm font-medium rounded-lg transition-colors flex items-center gap-2"
              >
                Copy Prompt
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
