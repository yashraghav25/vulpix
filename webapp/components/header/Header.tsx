'use client';

import { useAuth } from '@/auth/useAuth';

interface HeaderProps {
  title: string;
}

export function Header({ title }: HeaderProps) {
  const { user } = useAuth();
  const userName = user?.displayName || user?.email?.split('@')[0] || 'User';

  return (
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
          href="#"
          className="text-sm text-neutral-600 hover:text-neutral-900 transition-colors"
        >
          About
        </a>
        <a
          href="#"
          className="text-sm text-neutral-600 hover:text-neutral-900 transition-colors"
        >
          Docs
        </a>
      </div>
    </header>
  );
}
