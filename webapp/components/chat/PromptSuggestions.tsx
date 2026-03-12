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
      "Impute all missing values in my dataset, then detect and remove statistical outliers from the numeric columns",
      "Scan my healthcare CSV for PII columns like patient names and SSNs, then sanitize them before any further processing",
      "Filter rows where 'Status' equals 'Cancelled' using SQL, then impute the remaining missing values for modeling",
      "Detect outliers in the 'Transaction_Amount' column using Isolation Forest and flag them without deleting",
      "Balance the 'Diagnosis' column using SMOTE to fix the 95/5 class imbalance before I train a classifier",
      "First impute missing values in my sales data, then detect outliers in 'Revenue', and finally visualize the cleaned distributions"
    ]
  },
  {
    id: 'synthetic',
    label: 'Synthetic Generation',
    icon: <Sparkles size={16} />,
    prompts: [
      "Generate 5000 synthetic patient records that preserve the statistical distribution of my clinical trial data",
      "Sanitize all PII from my financial dataset, then generate 10000 privacy-safe synthetic rows for downstream testing",
      "Extend my current e-commerce dataset with 2000 additional synthetic orders that maintain feature correlations",
      "Generate synthetic data from my HR attrition records, then run a privacy evaluation to measure re-identification risk",
      "Create a synthetic version of my customer churn dataset, then evaluate its statistical quality against the original",
      "Produce 3000 synthetic insurance claims preserving the age, region, and claim_amount distributions exactly"
    ]
  },
  {
    id: 'viz',
    label: 'Insights & Viz',
    icon: <BarChart3 size={16} />,
    prompts: [
      "Run a complete EDA on my dataset with correlation matrices, distribution plots, and statistical hypothesis tests",
      "Visualize the top 10 products by revenue as a bar chart and show monthly sales trends as a line chart",
      "Profile my dataset to get column statistics and missing-value ratios, then generate executive-level business insights",
      "Query all transactions above 50000 using SQL, then visualize their distribution by region with charts",
      "Analyze my student performance data, run statistical pattern detection, and generate a markdown narrative report",
      "Show the relationship between 'Customer_Age' and 'Lifetime_Value' with scatter plots and correlation analysis"
    ]
  },
  {
    id: 'model',
    label: 'Intelligence',
    icon: <Database size={16} />,
    prompts: [
      "Impute missing values, balance the 'Churn' column, then train an XGBoost classifier to predict customer churn",
      "Calculate 'Profit_Margin' as (Revenue - Cost) / Revenue using Codebox, then train a regression model to forecast it",
      "Sanitize PII columns like 'Name' and 'Email', then train a fraud detection model on the 'Is_Fraud' target",
      "Add a 'Sentiment' column using an LLM to classify customer review text, then train a model to predict 'Rating'",
      "Filter 'Premium' tier customers using SQL, balance the 'Renewed' column, then train a renewal prediction model",
      "Detect and remove outliers from 'Salary', impute missing 'Department' values, then train a model to predict 'Attrition'"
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
