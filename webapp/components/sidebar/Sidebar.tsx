'use client';

import { MessageSquare, Plus, Search, LogOut, Database, FileText } from 'lucide-react';
import { Conversation, Dataset, Artifact } from '@/lib/types';
import { useAuth } from '@/auth/useAuth';

interface SidebarProps {
  conversations: Conversation[];
  datasets: Dataset[];
  artifacts?: Artifact[];
  currentConversationId?: string;
  onNewChat: () => void;
  onSelectConversation: (id: string) => void;
}

export function Sidebar({
  conversations,
  datasets,
  artifacts = [],
  currentConversationId,
  onNewChat,
  onSelectConversation,
}: SidebarProps) {
  const { user, logout } = useAuth();
  
  return (
    <aside className="w-64 h-screen bg-neutral-50 border-r border-neutral-200 flex flex-col">
      {/* Top Actions */}
      <div className="p-4 space-y-3">
        <button
          onClick={onNewChat}
          className="w-full flex items-center gap-2 px-4 py-2.5 text-sm font-medium text-neutral-700 hover:bg-neutral-100 rounded-lg transition-colors"
        >
          <Plus size={18} />
          New Project
        </button>
        
        <div className="relative">
          <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-neutral-400" />
          <input
            type="text"
            placeholder="Search"
            className="w-full pl-9 pr-4 py-2 text-sm bg-white border border-neutral-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-violet-500/50"
          />
        </div>
      </div>

      {/* Scrollable Content */}
      <div className="flex-1 overflow-y-auto">
        

        

        {/* Chats Section */}
        {conversations.length > 0 && (
          <div className="px-4 py-2 mt-4">
            <h3 className="text-xs font-semibold text-neutral-500 uppercase tracking-wider mb-2">
              Chats
            </h3>
            <div className="space-y-1">
              {conversations.map((conv) => (
                <button
                  key={conv.id}
                  onClick={() => onSelectConversation(conv.id)}
                  className={`w-full flex items-center gap-2 px-3 py-2 text-sm rounded-lg transition-colors text-left ${
                    currentConversationId === conv.id
                      ? 'bg-violet-600 text-white'
                      : 'text-neutral-700 hover:bg-neutral-100'
                  }`}
                >
                  <MessageSquare size={16} />
                  <span className="truncate flex-1">{conv.title}</span>
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Your Datasets Section */}
        <div className="px-4 py-2 mt-4">
          <h3 className="text-xs font-semibold text-neutral-500 uppercase tracking-wider mb-2 flex items-center gap-2">
            <Database size={14} />
            Datasets
          </h3>
          {datasets.length === 0 ? (
            <p className="text-xs text-neutral-400 px-3 py-2">No datasets yet</p>
          ) : (
            <div className="space-y-1">
              {datasets.map((dataset) => (
                <a
                  key={dataset.id}
                  href={dataset.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="block px-3 py-2 text-sm text-neutral-700 hover:bg-neutral-100 rounded-lg transition-colors"
                >
                  <div className="font-medium truncate">{dataset.name}</div>
                  {dataset.rows && (
                    <div className="text-xs text-neutral-500 mt-0.5">
                      {dataset.rows.toLocaleString()} rows
                    </div>
                  )}
                </a>
              ))}
            </div>
          )}
        </div>

        {/* Artifacts Section */}
        {artifacts.length > 0 && (
          <div className="px-4 py-2 mt-4">
            <h3 className="text-xs font-semibold text-neutral-500 uppercase tracking-wider mb-2 flex items-center gap-2">
              <FileText size={14} />
              Artifacts
            </h3>
            <div className="space-y-1">
              {artifacts.map((artifact) => (
                <a
                  key={artifact.id}
                  href={artifact.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="block px-3 py-2 text-sm text-neutral-700 hover:bg-neutral-100 rounded-lg transition-colors"
                >
                  <div className="font-medium truncate">{artifact.name}</div>
                  <div className="text-xs text-neutral-500 mt-0.5">{artifact.type}</div>
                </a>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* User Profile at Bottom */}
      <div className="p-4 border-t border-neutral-200">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3 min-w-0">
            <div className="shrink-0 w-8 h-8 rounded-full bg-linear-to-br from-violet-500 to-fuchsia-500 flex items-center justify-center text-white text-sm font-semibold">
              {user?.displayName?.[0] || user?.email?.[0] || '?'}
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium text-neutral-900 truncate">
                {user?.displayName || user?.email?.split('@')[0] || 'User'}
              </p>
              <p className="text-xs text-neutral-500 truncate">Pro Plan</p>
            </div>
          </div>
          
          <button 
            onClick={logout}
            className="p-1.5 text-neutral-400 hover:text-red-500 hover:bg-red-50 rounded-lg transition-colors"
            title="Log out"
          >
            <LogOut size={18} />
          </button>
        </div>
      </div>
    </aside>
  );
}
