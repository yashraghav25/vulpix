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
        label: 'Cleaning',
        icon: <Cog size={16} />,
        prompts: [
            "Fill in the missing values in my dataset using the most appropriate method",
            "Detect and remove outliers from my data",
            "Balance my imbalanced dataset for the target column",
            "Impute missing values in the Age and Income columns",
            "Find and handle outliers in the price column",
            "Clean my dataset and prepare it for machine learning"
        ]
    },
    {
        id: 'synthetic',
        label: 'Synthetic',
        icon: <Sparkles size={16} />,
        prompts: [
            "Generate 1000 synthetic rows that match my dataset's distribution",
            "Create synthetic data to augment my training set",
            "Generate realistic fake data based on my customer dataset",
            "Produce 500 synthetic samples for testing",
            "Create privacy-safe synthetic data from my sensitive dataset",
            "Generate synthetic data that preserves correlations between features",
            "Extend my dataset with 2000 synthetic rows"
        ]
    },
    // {
    //     id: 'analysis',
    //     label: 'Analysis',
    //     icon: <BarChart3 size={16} />,
    //     prompts: [
    //         "Give me a comprehensive statistical profile of my dataset",
    //         "Analyze the distribution of all columns in my data",
    //         "Show me the correlations between features",
    //         "Profile my dataset and identify data quality issues",
    //         "Analyze my data and tell me what stands out",
    //         "What are the key statistics and patterns in my dataset?",
    //         "Identify potential data quality problems"
    //     ]
    // },
    {
        id: 'viz',
        label: 'Viz',
        icon: <BarChart3 size={16} />,
        prompts: [
            "Create visualizations showing the distribution of my features",
            "Visualize the relationships between variables in my dataset",
            "Generate plots comparing real vs synthetic data quality",
            "Show me correlation heatmaps and distribution plots",
            "Create a comprehensive visual report of my data",
            "Visualize outliers and anomalies in my dataset",
            "Plot the distribution of my target variable"
        ]
    },
    {
        id: 'model',
        label: 'Model',
        icon: <Database size={16} />,
        prompts: [
            "Train a model to predict the target column",
            "Create a predictive model for customer churn",
            "Train a model to predict house prices",
            "Build and evaluate a classification model"
        ]
    },
    // {
    //     id: 'privacy',
    //     label: 'Privacy',
    //     icon: <Shield size={16} />,
    //     prompts: [
    //         "Evaluate the privacy risk of my synthetic data",
    //         "Check if my synthetic data is safe to share publicly",
    //         "Assess privacy preservation in my generated data",
    //         "Measure the privacy-utility tradeoff in my synthetic dataset",
    //         "Verify that my synthetic data doesn't leak sensitive information"
    //     ]
    // },
    // {
    //     id: 'discovery',
    //     label: 'Discovery',
    //     icon: <Search size={16} />,
    //     prompts: [
    //         "Find me datasets similar to customer churn prediction",
    //         "Discover public datasets about healthcare analytics",
    //         "Search for datasets related to financial fraud detection",
    //         "Find datasets for credit risk modeling",
    //         "Discover datasets about e-commerce transactions"
    //     ]
    // },
     {
        id: 'workflow',
        label: 'Workflow',
        icon: <Link2 size={16} />,
        prompts: [
            "Clean my data, balance it, generate synthetic samples, and train a model",
            "Impute missing values, detect outliers, and create a statistical report",
            "Balance my dataset, generate synthetic data, and evaluate privacy",
            "Clean, profile, and visualize my dataset",
            "Prepare my data for ML: impute, balance, and generate additional samples",
            "Full pipeline: clean, augment with synthetic data, train model, and visualize results",
            "Detect outliers, remove them, balance classes, and generate synthetic data"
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
        <div className="space-y-3 max-h-[400px] overflow-y-auto pr-2">
          {promptsToShow.map((prompt, idx) => (
            <button
              key={idx}
              onClick={() => {
                  onSelectPrompt(prompt); // Populates input
                  setActivePromptIndex(idx);
              }}
              className={`w-full text-left px-4 py-3 rounded-xl transition-colors group ${
                  activePromptIndex === idx ? 'bg-violet-50 ring-1 ring-violet-200' : 'bg-neutral-50 hover:bg-neutral-100'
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
