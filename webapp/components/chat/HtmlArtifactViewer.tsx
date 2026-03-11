'use client';

import { useState, useEffect, useRef } from 'react';
import { Artifact } from '@/lib/types';
import { Layout, Loader2, ExternalLink, Maximize2, Minimize2 } from 'lucide-react';

interface HtmlArtifactViewerProps {
    artifacts: Artifact[];
}

export function HtmlArtifactViewer({ artifacts }: HtmlArtifactViewerProps) {
    if (!Array.isArray(artifacts)) return null;

    const htmlArtifacts = artifacts.filter(
        (a) => a.type === 'html' || (a as any).filename?.endsWith('.html') || a.name?.endsWith('.html')
    );

    if (htmlArtifacts.length === 0) return null;

    const [activeIndex, setActiveIndex] = useState(0);
    const [contentCache, setContentCache] = useState<Record<string, string>>({});
    const [loading, setLoading] = useState(false);
    const [isFullscreen, setIsFullscreen] = useState(false);
    const iframeRef = useRef<HTMLIFrameElement>(null);

    const activeArtifact = htmlArtifacts[activeIndex];

    // Sync content from artifacts into cache
    useEffect(() => {
        const updates: Record<string, string> = {};
        htmlArtifacts.forEach(a => {
            const content = (a as any).content;
            if (content && !contentCache[a.id]) {
                updates[a.id] = content;
            }
        });

        if (Object.keys(updates).length > 0) {
            setContentCache(prev => ({ ...prev, ...updates }));
        }
    }, [htmlArtifacts, contentCache]);

    useEffect(() => {
        if (!activeArtifact) return;

        if ((activeArtifact as any).content || contentCache[activeArtifact.id]) {
            return;
        }

        if (!activeArtifact.url) {
            setContentCache(prev => ({
                ...prev,
                [activeArtifact.id]: '<html><body><p>No content available</p></body></html>'
            }));
            return;
        }

        let isMounted = true;
        const fetchContent = async () => {
            setLoading(true);
            try {
                const res = await fetch(activeArtifact.url);
                if (!res.ok) throw new Error('Failed to fetch HTML');
                const text = await res.text();
                if (isMounted) {
                    setContentCache(prev => ({ ...prev, [activeArtifact.id]: text }));
                }
            } catch (err) {
                console.error('HTML fetch failed:', err);
                if (isMounted) {
                    setContentCache(prev => ({
                        ...prev,
                        [activeArtifact.id]: '<html><body><p>Failed to load content</p></body></html>'
                    }));
                }
            } finally {
                if (isMounted) setLoading(false);
            }
        };

        fetchContent();
        return () => { isMounted = false; };
    }, [activeArtifact, contentCache]);

    const currentHtml = (activeArtifact as any).content || contentCache[activeArtifact.id] || '';
    const [blobUrl, setBlobUrl] = useState<string | null>(null);

    useEffect(() => {
        if (!currentHtml) {
            setBlobUrl(null);
            return;
        }

        const blob = new Blob([currentHtml], { type: 'text/html' });
        const url = URL.createObjectURL(blob);
        setBlobUrl(url);

        return () => {
            URL.revokeObjectURL(url);
        };
    }, [currentHtml]);

    if (!activeArtifact) return null;

    return (
        <div className={`mt-4 border border-indigo-200 rounded-2xl overflow-hidden bg-white shadow-lg transition-all duration-300 ${isFullscreen ? 'fixed inset-4 z-50 flex flex-col' : 'relative'}`}>
            {/* Header/Tabs */}
            <div className="bg-indigo-50/50 border-b border-indigo-100 px-4 py-3 flex items-center justify-between overflow-x-auto scrollbar-hide">
                <div className="flex items-center gap-3">
                    <div className="p-1.5 bg-indigo-600 rounded-lg shadow-sm">
                        <Layout className="w-4 h-4 text-white" />
                    </div>
                    <span className="text-[11px] font-bold text-indigo-900 uppercase tracking-[0.2em] mr-4 shrink-0">Premium Reports</span>
                    <div className="flex items-center gap-2">
                        {htmlArtifacts.map((art, idx) => (
                            <button
                                key={art.id}
                                onClick={() => setActiveIndex(idx)}
                                className={`px-3 py-1.5 text-xs font-semibold rounded-lg transition-all whitespace-nowrap border shrink-0 ${idx === activeIndex
                                    ? 'bg-white text-indigo-700 border-indigo-200 shadow-sm'
                                    : 'bg-transparent text-indigo-400 border-transparent hover:bg-white/50 hover:text-indigo-600'
                                    }`}
                            >
                                {art.name || 'Report'}
                            </button>
                        ))}
                    </div>
                </div>
                
                <button 
                   onClick={() => setIsFullscreen(!isFullscreen)}
                   className="p-1.5 hover:bg-white rounded-lg text-indigo-400 hover:text-indigo-600 transition-colors ml-4 shrink-0"
                   title={isFullscreen ? "Exit Fullscreen" : "Fullscreen"}
                >
                    {isFullscreen ? <Minimize2 size={18} /> : <Maximize2 size={18} />}
                </button>
            </div>

            {/* Content Area */}
            <div className={`relative bg-white flex-1 ${isFullscreen ? '' : 'h-[600px]'}`}>
                {loading && !currentHtml ? (
                    <div className="absolute inset-0 flex flex-col items-center justify-center gap-3">
                        <Loader2 className="w-8 h-8 animate-spin text-indigo-600" />
                        <span className="text-sm font-medium text-gray-500">Generating live report...</span>
                    </div>
                ) : (
                    <iframe
                        ref={iframeRef}
                        srcDoc={currentHtml}
                        className="w-full h-full border-none"
                        title={activeArtifact.name || 'Report'}
                        sandbox="allow-scripts"
                    />
                )}
            </div>

            {/* Footer */}
            <div className="bg-white border-t border-indigo-50 px-6 py-3 flex justify-between items-center shadow-inner">
                <span className="text-[10px] font-bold text-gray-300 uppercase tracking-widest">
                    Vulpix Verified Artifact
                </span>
                <a
                    href={blobUrl || '#'}
                    target="_blank"
                    rel="noopener noreferrer"
                    className={`text-xs flex items-center gap-1.5 text-indigo-600 hover:text-indigo-700 font-bold transition-colors group ${!blobUrl ? 'pointer-events-none opacity-50' : ''}`}
                    onClick={(e) => {
                        if (!blobUrl) e.preventDefault();
                    }}
                >
                    Open Externally <ExternalLink className="w-3.5 h-3.5 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 transition-transform" />
                </a>
            </div>
        </div>
    );
}
