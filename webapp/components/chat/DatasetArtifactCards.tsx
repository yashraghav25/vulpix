'use client';

import { Dataset, Artifact } from '@/lib/types';
import { FileText, Download, ExternalLink, CornerDownLeft } from 'lucide-react';

interface DatasetCardProps {
  dataset: Dataset;
  onInject?: (data: string | Dataset) => void;
}

export function DatasetCard({ dataset, onInject }: DatasetCardProps) {
  return (
    <div className="flex items-center gap-3 p-3 bg-blue-50 border border-blue-200 rounded-lg hover:bg-blue-100 transition-colors">
      <div className="shrink-0 w-10 h-10 bg-blue-500 rounded-lg flex items-center justify-center">
        <FileText className="text-white" size={20} />
      </div>
      <div className="flex-1 min-w-0">
        <h4 className="text-sm font-semibold text-blue-900 truncate">{dataset.name}</h4>
        {dataset.description && (
          <p className="text-xs text-blue-700 truncate">{dataset.description}</p>
        )}
        {dataset.rows && (
          <p className="text-xs text-blue-600 mt-0.5">{dataset.rows.toLocaleString()} rows</p>
        )}
      </div>
      {onInject && dataset.url && dataset.status !== 'uploading' && dataset.status !== 'error' && (
        <button
          onClick={(e) => {
            e.preventDefault();
            onInject(dataset);
          }}
          className="shrink-0 p-2 hover:bg-blue-200 rounded-lg transition-colors"
          title="Use in input"
        >
          <CornerDownLeft size={16} className="text-blue-700" />
        </button>
      )}
      <a
        href={dataset.url}
        target="_blank"
        rel="noopener noreferrer"
        className="shrink-0 p-2 hover:bg-blue-200 rounded-lg transition-colors"
        title="Download dataset"
      >
        <Download size={16} className="text-blue-700" />
      </a>
    </div>
  );
}

interface ArtifactCardProps {
  artifact: Artifact;
}

const ARTIFACT_COLORS: Record<string, { bg: string; border: string; iconBg: string; text: string; desc: string; hoverBg: string; linkHover: string }> = {
  purple: {
    bg: 'bg-purple-50', border: 'border-purple-200', iconBg: 'bg-purple-500',
    text: 'text-purple-900', desc: 'text-purple-700', hoverBg: 'hover:bg-purple-100', linkHover: 'hover:bg-purple-200',
  },
  green: {
    bg: 'bg-green-50', border: 'border-green-200', iconBg: 'bg-green-500',
    text: 'text-green-900', desc: 'text-green-700', hoverBg: 'hover:bg-green-100', linkHover: 'hover:bg-green-200',
  },
  orange: {
    bg: 'bg-orange-50', border: 'border-orange-200', iconBg: 'bg-orange-500',
    text: 'text-orange-900', desc: 'text-orange-700', hoverBg: 'hover:bg-orange-100', linkHover: 'hover:bg-orange-200',
  },
};

export function ArtifactCard({ artifact }: ArtifactCardProps) {
  const getColorKey = (type?: string): string => {
    if (!type) return 'orange';
    const lowerType = type.toLowerCase();
    if (lowerType.includes('chart') || lowerType.includes('viz')) return 'purple';
    if (lowerType.includes('model')) return 'green';
    return 'orange';
  };

  const c = ARTIFACT_COLORS[getColorKey(artifact.type)];

  return (
    <div className={`flex items-center gap-3 p-3 ${c.bg} border ${c.border} rounded-lg ${c.hoverBg} transition-colors`}>
      <div className={`shrink-0 w-10 h-10 ${c.iconBg} rounded-lg flex items-center justify-center`}>
        <FileText className="text-white" size={20} />
      </div>
      <div className="flex-1 min-w-0">
        <h4 className={`text-sm font-semibold ${c.text} truncate`}>{artifact.name}</h4>
        {artifact.description && (
          <p className={`text-xs ${c.desc} truncate`}>{artifact.description}</p>
        )}
        <p className="text-xs text-neutral-500 mt-0.5">{artifact.type}</p>
      </div>
      <a
        href={artifact.url}
        target="_blank"
        rel="noopener noreferrer"
        className={`shrink-0 p-2 ${c.linkHover} rounded-lg transition-colors`}
        title="View artifact"
      >
        <ExternalLink size={16} className={c.desc} />
      </a>
    </div>
  );
}
