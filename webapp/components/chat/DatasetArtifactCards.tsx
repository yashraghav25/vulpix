'use client';

import { Dataset, Artifact } from '@/lib/types';
import { FileText, Download, ExternalLink } from 'lucide-react';

interface DatasetCardProps {
  dataset: Dataset;
}

export function DatasetCard({ dataset }: DatasetCardProps) {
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

export function ArtifactCard({ artifact }: ArtifactCardProps) {
  const getIconColor = (type: string) => {
    if (type.includes('chart') || type.includes('viz')) return 'purple';
    if (type.includes('model')) return 'green';
    return 'orange';
  };

  const color = getIconColor(artifact.type);
  const bgColor = `bg-${color}-50`;
  const borderColor = `border-${color}-200`;
  const iconBg = `bg-${color}-500`;
  const textColor = `text-${color}-900`;
  const descColor = `text-${color}-700`;

  return (
    <div className={`flex items-center gap-3 p-3 ${bgColor} border ${borderColor} rounded-lg hover:bg-${color}-100 transition-colors`}>
      <div className={`shrink-0 w-10 h-10 ${iconBg} rounded-lg flex items-center justify-center`}>
        <FileText className="text-white" size={20} />
      </div>
      <div className="flex-1 min-w-0">
        <h4 className={`text-sm font-semibold ${textColor} truncate`}>{artifact.name}</h4>
        {artifact.description && (
          <p className={`text-xs ${descColor} truncate`}>{artifact.description}</p>
        )}
        <p className="text-xs text-neutral-500 mt-0.5">{artifact.type}</p>
      </div>
      <a
        href={artifact.url}
        target="_blank"
        rel="noopener noreferrer"
        className={`shrink-0 p-2 hover:bg-${color}-200 rounded-lg transition-colors`}
        title="View artifact"
      >
        <ExternalLink size={16} className={descColor} />
      </a>
    </div>
  );
}
