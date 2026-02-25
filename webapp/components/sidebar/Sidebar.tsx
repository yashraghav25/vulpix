'use client';

import { useState } from 'react';
import { MessageSquare, Plus, Search, LogOut, Database, FileText, PanelLeftClose, PanelLeftOpen } from 'lucide-react';
import { Conversation, Dataset, Artifact } from '@/lib/types';
import { useAuth } from '@/auth/useAuth';
import Image from 'next/image';
import Link from 'next/link';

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
  const [isCollapsed, setIsCollapsed] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');

  // Filtering logic
  const filteredConversations = conversations.filter(c =>
    (c.title || '').toLowerCase().includes(searchQuery.toLowerCase())
  );

  const filteredDatasets = datasets.filter(d =>
    (d.name || '').toLowerCase().includes(searchQuery.toLowerCase())
  );

  const filteredArtifacts = artifacts.filter(a =>
    (a.name || '').toLowerCase().includes(searchQuery.toLowerCase())
  );

  const hasResults = filteredConversations.length > 0 || filteredDatasets.length > 0 || filteredArtifacts.length > 0;

  return (
    <aside
      className={`${isCollapsed ? 'w-20' : 'w-64'
        } h-screen bg-neutral-50 border-r border-neutral-200 flex flex-col transition-all duration-300 ease-in-out`}
    >
      {/* Header with Logo and Collapse Toggle */}
      <div className={`flex items-center ${isCollapsed ? 'justify-center' : 'justify-between px-4'} py-4 h-16`}>
        {!isCollapsed && (
          <Link href="https://www.genuitydata.com" className="relative w-24 h-8 animate-in fade-in duration-200 block hover:opacity-80 transition-opacity">
            <Image
              src="/genuity-logo.png"
              alt="Genuity"
              fill
              className="object-contain object-left cursor-pointer"
              priority
            />
          </Link>
        )}

        <button
          onClick={() => setIsCollapsed(!isCollapsed)}
          className={`p-1.5 text-neutral-400 hover:text-violet-600 hover:bg-violet-50 rounded-lg transition-colors ${isCollapsed ? '' : ''
            }`}
          title={isCollapsed ? "Expand Sidebar" : "Collapse Sidebar"}
        >
          {isCollapsed ? <PanelLeftOpen size={20} /> : <PanelLeftClose size={20} />}
        </button>
      </div>

      {/* Top Actions */}
      <div className={`px-4 pb-4 space-y-3 ${isCollapsed ? 'flex flex-col items-center' : ''}`}>
        <button
          onClick={onNewChat}
          className={`flex items-center gap-2 ${isCollapsed
            ? 'w-10 h-10 justify-center p-0'
            : 'w-full px-4 py-2.5'
            } text-sm font-medium text-white bg-violet-600 hover:bg-violet-700 rounded-lg transition-all shadow-sm hover:shadow-md`}
          title="New Project"
        >
          <Plus size={20} />
          {!isCollapsed && <span>New Project</span>}
        </button>

        {!isCollapsed && (
          <div className="relative animate-in fade-in duration-200">
            <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-neutral-400" />
            <input
              type="text"
              placeholder="Search history..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-9 pr-4 py-2 text-sm bg-white border border-neutral-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-violet-500/50 transition-all placeholder:text-neutral-400"
            />
          </div>
        )}
      </div>

      {/* Scrollable Content */}
      <div className="flex-1 overflow-y-auto overflow-x-hidden scrollbar-thin scrollbar-thumb-neutral-200">

        {/* Empty Search State */}
        {searchQuery && !hasResults && !isCollapsed && (
          <div className="px-4 py-8 text-center animate-in fade-in zoom-in duration-300">
            <Search size={32} className="mx-auto text-neutral-200 mb-2" />
            <p className="text-sm text-neutral-500">No matches found</p>
            <button
              onClick={() => setSearchQuery('')}
              className="text-xs text-violet-600 font-medium mt-1 hover:underline"
            >
              Clear search
            </button>
          </div>
        )}

        {/* Chats Section */}
        {filteredConversations.length > 0 && (
          <div className={`mt-4 ${isCollapsed ? 'px-2' : 'px-4'}`}>
            {!isCollapsed && (
              <h3 className="text-xs font-semibold text-neutral-500 uppercase tracking-wider mb-2 animate-in fade-in">
                Chats
              </h3>
            )}
            <div className="space-y-1">
              {filteredConversations.map((conv) => (
                <button
                  key={conv.id}
                  onClick={() => onSelectConversation(conv.id)}
                  className={`flex items-center gap-3 ${isCollapsed ? 'justify-center w-full px-0 py-2.5' : 'w-full px-3 py-2 text-left'
                    } text-sm rounded-lg transition-colors group relative ${currentConversationId === conv.id
                      ? 'bg-violet-100 text-violet-900 font-medium'
                      : 'text-neutral-600 hover:bg-neutral-100'
                    }`}
                  title={isCollapsed ? conv.title : undefined}
                >
                  <MessageSquare size={18} className={currentConversationId === conv.id ? 'text-violet-600' : 'text-neutral-400 group-hover:text-neutral-600'} />
                  {!isCollapsed && <span className="truncate flex-1">{conv.title}</span>}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Separator if collapsed */}
        {isCollapsed && conversations.length > 0 && <div className="mx-4 my-2 border-t border-neutral-200" />}

        {/* Your Datasets Section */}
        <div className={`mt-4 ${isCollapsed ? 'px-2' : 'px-4'}`}>
          {!isCollapsed ? (
            <h3 className="text-xs font-semibold text-neutral-500 uppercase tracking-wider mb-2 flex items-center gap-2 animate-in fade-in">
              <Database size={14} />
              Datasets
            </h3>
          ) : (
            <div className="flex justify-center mb-2" title="Datasets">
              <Database size={16} className="text-neutral-400" />
            </div>
          )}

          {filteredDatasets.length === 0 ? (
            !isCollapsed && searchQuery === '' && <p className="text-xs text-neutral-400 px-3 py-2">No datasets yet</p>
          ) : (
            <div className="space-y-1">
              {filteredDatasets.map((dataset) => (
                <a
                  key={dataset.id}
                  href={dataset.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className={`block ${isCollapsed ? 'flex justify-center py-2' : 'px-3 py-2'
                    } text-sm text-neutral-700 hover:bg-neutral-100 rounded-lg transition-colors relative group`}
                  title={isCollapsed ? `${dataset.name} (${dataset.rows?.toLocaleString()} rows)` : undefined}
                >
                  {isCollapsed ? (
                    <Database size={18} className="text-neutral-500 group-hover:text-violet-600" />
                  ) : (
                    <>
                      <div className="font-medium truncate">{dataset.name}</div>
                      {dataset.rows && (
                        <div className="text-xs text-neutral-500 mt-0.5">
                          {dataset.rows.toLocaleString()} rows
                        </div>
                      )}
                    </>
                  )}
                </a>
              ))}
            </div>
          )}
        </div>

        {/* Separator if collapsed */}
        {isCollapsed && datasets.length > 0 && <div className="mx-4 my-2 border-t border-neutral-200" />}

        {/* Artifacts Section */}
        {artifacts.length > 0 && (
          <div className={`mt-4 ${isCollapsed ? 'px-2' : 'px-4'}`}>
            {!isCollapsed ? (
              <h3 className="text-xs font-semibold text-neutral-500 uppercase tracking-wider mb-2 flex items-center gap-2 animate-in fade-in">
                <FileText size={14} />
                Artifacts
              </h3>
            ) : (
              <div className="flex justify-center mb-2" title="Artifacts">
                <FileText size={16} className="text-neutral-400" />
              </div>
            )}
            <div className="space-y-1">
              {filteredArtifacts.map((artifact) => (
                <a
                  key={artifact.id}
                  href={artifact.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className={`block ${isCollapsed ? 'flex justify-center py-2' : 'px-3 py-2'
                    } text-sm text-neutral-700 hover:bg-neutral-100 rounded-lg transition-colors relative group`}
                  title={isCollapsed ? `${artifact.name} (${artifact.type})` : undefined}
                >
                  {isCollapsed ? (
                    <FileText size={18} className="text-neutral-500 group-hover:text-fuchsia-600" />
                  ) : (
                    <>
                      <div className="font-medium truncate">{artifact.name}</div>
                      <div className="text-xs text-neutral-500 mt-0.5">{artifact.type}</div>
                    </>
                  )}
                </a>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* User Profile at Bottom */}
      <div className={`p-4 border-t border-neutral-200 ${isCollapsed ? 'flex flex-col items-center' : ''}`}>
        <div className={`flex items-center ${isCollapsed ? 'flex-col gap-3 justify-center w-full' : 'justify-between'}`}>
          <div className={`flex items-center ${isCollapsed ? 'justify-center' : 'gap-3 min-w-0'}`}>
            <div className="shrink-0 w-8 h-8 rounded-full bg-linear-to-br from-violet-500 to-fuchsia-500 flex items-center justify-center text-white text-sm font-semibold shadow-sm">
              {user?.displayName?.[0] || user?.email?.[0] || '?'}
            </div>
            {!isCollapsed && (
              <div className="flex-1 min-w-0 animate-in fade-in duration-200">
                <p className="text-sm font-medium text-neutral-900 truncate">
                  {user?.displayName || user?.email?.split('@')[0] || 'User'}
                </p>
                <p className="text-xs text-neutral-500 truncate font-medium text-violet-600/80 uppercase tracking-tight">Beta Plan</p>
              </div>
            )}
          </div>

          <button
            onClick={logout}
            className={`text-neutral-400 hover:text-red-500 hover:bg-red-50 rounded-lg transition-colors ${isCollapsed ? 'p-2 w-full flex justify-center hover:bg-red-50/50' : 'p-1.5'
              }`}
            title="Log out"
          >
            <LogOut size={18} />
          </button>
        </div>
      </div>
    </aside>
  );
}
