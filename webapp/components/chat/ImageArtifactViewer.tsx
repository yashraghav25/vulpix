'use client';

import { useState } from 'react';
import { Artifact } from '@/lib/types';
import { Image as ImageIcon, ExternalLink } from 'lucide-react';

interface ImageArtifactViewerProps {
    artifacts: Artifact[];
}

export function ImageArtifactViewer({ artifacts }: ImageArtifactViewerProps) {
    if (!Array.isArray(artifacts)) return null;

    const imageArtifacts = artifacts.filter(
        (a) => a.type?.includes('visualization') ||
            a.type?.includes('image') ||
            a.type?.includes('chart') ||
            (a as any).filename?.endsWith('.png') ||
            a.name?.endsWith('.png') ||
            a.name?.endsWith('.jpg') ||
            a.name?.endsWith('.jpeg') ||
            (a as any).filename?.endsWith('.jpg') ||
            (a as any).filename?.endsWith('.jpeg')
    );

    if (imageArtifacts.length === 0) return null;

    const [activeIndex, setActiveIndex] = useState(0);
    const activeArtifact = imageArtifacts[activeIndex];

    if (!activeArtifact) return null;

    return (
        <div className="mt-4 border border-neutral-200 rounded-xl overflow-hidden bg-white shadow-sm">
            {/* Header/Tabs */}
            <div className="bg-neutral-50/80 border-b border-neutral-200 px-3 py-2 flex items-center gap-2 overflow-x-auto scrollbar-hide">
                <ImageIcon className="w-4 h-4 text-neutral-500 shrink-0" />
                <span className="text-[11px] font-bold text-neutral-500 uppercase tracking-wider mr-2 shrink-0">Visualizations</span>
                {imageArtifacts.map((art, idx) => (
                    <button
                        key={art.id}
                        onClick={() => setActiveIndex(idx)}
                        className={`px-3 py-1.5 text-xs font-medium rounded-md transition-all whitespace-nowrap border shrink-0 ${idx === activeIndex
                            ? 'bg-white text-purple-700 border-purple-200 shadow-sm'
                            : 'bg-transparent text-neutral-600 border-transparent hover:bg-neutral-200/50'
                            }`}
                    >
                        {art.name || art.type || 'Image'}
                    </button>
                ))}
            </div>

            {/* Content Area */}
            <div className="p-4 sm:p-5 flex flex-col items-center justify-center bg-neutral-100 min-h-[300px]">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                    src={activeArtifact.url}
                    alt={activeArtifact.name || 'Visualization'}
                    className="max-w-full max-h-[500px] object-contain rounded-md shadow-sm bg-white"
                />
            </div>

            {/* Footer */}
            <div className="bg-neutral-50 border-t border-neutral-200 px-4 py-2.5 flex justify-end">
                <a
                    href={activeArtifact.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-xs flex items-center gap-1.5 text-purple-600 hover:text-purple-700 font-medium transition-colors"
                >
                    Download Image <ExternalLink className="w-3.5 h-3.5" />
                </a>
            </div>
        </div>
    );
}
