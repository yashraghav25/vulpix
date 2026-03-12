'use client';

import { useState, useEffect } from 'react';
import { Artifact } from '@/lib/types';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { FileText, Loader2, ExternalLink } from 'lucide-react';

interface MarkdownArtifactViewerProps {
    artifacts: Artifact[];
}

export function MarkdownArtifactViewer({ artifacts }: MarkdownArtifactViewerProps) {
    // Filter relevant artifacts and ensure we only process actual arrays
    if (!Array.isArray(artifacts)) return null;

    const markdownArtifacts = artifacts.filter(
        (a) => a.type === 'markdown' || (a as any).filename?.endsWith('.md') || a.name?.endsWith('.md')
    );

    if (markdownArtifacts.length === 0) return null;

    const [activeIndex, setActiveIndex] = useState(0);
    const [contentCache, setContentCache] = useState<Record<string, string>>({});
    const [loading, setLoading] = useState(false);

    const activeArtifact = markdownArtifacts[activeIndex];

    // Sync content from artifacts into cache
    useEffect(() => {
        const updates: Record<string, string> = {};
        markdownArtifacts.forEach(a => {
            const content = (a as any).content;
            if (content && !contentCache[a.id]) {
                updates[a.id] = content;
            }
        });

        if (Object.keys(updates).length > 0) {
            setContentCache(prev => ({ ...prev, ...updates }));
        }
    }, [markdownArtifacts, contentCache]);

    useEffect(() => {
        if (!activeArtifact) return;

        // Skip fetching if already in cache or property exists
        if ((activeArtifact as any).content || contentCache[activeArtifact.id]) {
            return;
        }

        // If no URL, provide fallback
        if (!activeArtifact.url) {
            setContentCache(prev => ({
                ...prev,
                [activeArtifact.id]: '*No markdown content available*'
            }));
            return;
        }

        let isMounted = true;
        const fetchContent = async () => {
            setLoading(true);
            try {
                const res = await fetch(activeArtifact.url);
                if (!res.ok) throw new Error('Failed to fetch markdown');
                const text = await res.text();
                if (isMounted) {
                    setContentCache(prev => ({ ...prev, [activeArtifact.id]: text }));
                }
            } catch (err) {
                console.error('Markdown fetch failed:', err);
                if (isMounted) {
                    setContentCache(prev => ({
                        ...prev,
                        [activeArtifact.id]: '*Failed to load content*'
                    }));
                }
            } finally {
                if (isMounted) setLoading(false);
            }
        };

        fetchContent();
        return () => { isMounted = false; };
    }, [activeArtifact, contentCache]);

    if (!activeArtifact) return null;

    return (
        <div className="mt-4 border border-neutral-200 rounded-xl overflow-hidden bg-white shadow-sm">
            {/* Header/Tabs */}
            <div className="bg-neutral-50/80 border-b border-neutral-200 px-3 py-2 flex items-center gap-2 overflow-x-auto scrollbar-hide">
                <FileText className="w-4 h-4 text-neutral-500 shrink-0" />
                <span className="text-[11px] font-bold text-neutral-500 uppercase tracking-wider mr-2 shrink-0">Markdown Reports</span>
                {markdownArtifacts.map((art, idx) => (
                    <button
                        key={art.id}
                        onClick={() => setActiveIndex(idx)}
                        className={`px-3 py-1.5 text-xs font-medium rounded-md transition-all whitespace-nowrap border shrink-0 ${idx === activeIndex
                            ? 'bg-white text-violet-700 border-violet-200 shadow-sm'
                            : 'bg-transparent text-neutral-600 border-transparent hover:bg-neutral-200/50'
                            }`}
                    >
                        {art.name || art.type || 'Report'}
                    </button>
                ))}
            </div>

            {/* Content Area */}
            <div className="p-4 sm:p-5 max-h-[500px] overflow-y-auto bg-white">
                {loading && !contentCache[activeArtifact.id] ? (
                    <div className="flex flex-col items-center justify-center py-12 gap-3">
                        <Loader2 className="w-6 h-6 animate-spin text-violet-600" />
                        <span className="text-sm text-neutral-500">Loading markdown...</span>
                    </div>
                ) : (
                    <div className="prose prose-sm sm:prose-base prose-neutral max-w-none font-body leading-relaxed prose-headings:text-neutral-800 prose-a:text-violet-600">
                        <ReactMarkdown
                            remarkPlugins={[remarkGfm]}
                            components={{
                                code({ node, inline, className, children, ...props }: any) {
                                    const match = /language-(\w+)/.exec(className || '')
                                    return !inline && match ? (
                                        <pre className="bg-neutral-900 text-gray-100 rounded-md p-4 overflow-x-auto my-4 text-sm">
                                            <code className={className} {...props}>
                                                {children}
                                            </code>
                                        </pre>
                                    ) : (
                                        <code className="bg-neutral-100 text-neutral-800 px-1.5 py-0.5 rounded text-[13px] font-mono border border-neutral-200" {...props}>
                                            {children}
                                        </code>
                                    )
                                }
                            }}
                        >
                            {(activeArtifact as any).content || contentCache[activeArtifact.id] || ''}
                        </ReactMarkdown>
                    </div>
                )}
            </div>

            {/* Footer */}
            <div className="bg-neutral-50 border-t border-neutral-200 px-4 py-2.5 flex justify-end">
                <a
                    href={activeArtifact.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-xs flex items-center gap-1.5 text-violet-600 hover:text-violet-700 font-medium transition-colors"
                >
                    Download as .md <ExternalLink className="w-3.5 h-3.5" />
                </a>
            </div>
        </div>
    );
}
