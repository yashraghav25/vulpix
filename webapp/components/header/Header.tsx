import { useState } from 'react';
import { useAuth } from '@/auth/useAuth';
import { MarkdownModal } from '@/components/ui/MarkdownModal';

interface HeaderProps {
  title: string;
}

export function Header({ title }: HeaderProps) {
  const { user } = useAuth();
  const userName = user?.displayName || user?.email?.split('@')[0] || 'User';
  const [showDocs, setShowDocs] = useState(false);

  return (
    <>
      <header className="h-16 border-b border-neutral-200 bg-white flex items-center justify-between px-6">
        {/* Left: Title with breadcrumb style */}
        <div className="flex items-center gap-2">
          <h1 className="text-lg font-semibold text-neutral-900 font-body">
            {userName}
          </h1>
          {title !== 'Dashboard' && (
            <>
              <span className="text-neutral-400">/</span>
              <span className="text-lg font-semibold text-neutral-900 font-body">
                {title}
              </span>
            </>
          )}
        </div>

        {/* Right: Actions */}
        <div className="flex items-center gap-4">
          <button
            onClick={() => setShowDocs(true)}
            className="flex items-center gap-2 px-4 py-2 bg-violet-50 text-violet-700 hover:bg-violet-100 rounded-xl text-sm font-semibold transition-all border border-violet-200/50 shadow-sm active:scale-95"
          >
            <span className="relative flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-violet-400 opacity-75"></span>
              <span className="relative inline-flex rounded-full h-2 w-2 bg-violet-500"></span>
            </span>
            How to use Vulpix
          </button>
        </div>
      </header>

      <MarkdownModal
        isOpen={showDocs}
        onClose={() => setShowDocs(false)}
        title="Quick Start & Best Practices"
        fileName="HOW_TO_USE.md"
      />
    </>
  );
}
