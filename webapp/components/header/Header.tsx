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

        {/* Right: Links */}
        <div className="flex items-center gap-6">
          <a
            href="/about-us"
            className="text-sm text-neutral-600 hover:text-neutral-900 transition-colors"
          >
            About
          </a>
          <button
            onClick={() => setShowDocs(true)}
            className="text-sm text-neutral-600 hover:text-neutral-900 transition-colors"
          >
            Docs
          </button>
        </div>
      </header>

      <MarkdownModal 
        isOpen={showDocs} 
        onClose={() => setShowDocs(false)} 
        title="Documentation" 
        fileName="DOCUMENTATION.md" 
      />
    </>
  );
}
