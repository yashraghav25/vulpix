'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { Sidebar } from '@/components/sidebar/Sidebar';
import { Header } from '@/components/header/Header';
import { ChatInput } from '@/components/chat/ChatInput';
import { PromptSuggestions } from '@/components/chat/PromptSuggestions';
import { Conversation, Dataset, Artifact } from '@/lib/types';
import { chatService } from '../lib/chatService';
import { auth } from '@/firebase/firebaseClient';
import { toast } from 'sonner';

function getRemainingTime(resetTimeStr: string) {
  const reset = new Date(resetTimeStr);
  const now = new Date();
  const diffMs = reset.getTime() - now.getTime();

  if (diffMs <= 0) return "soon";

  const hours = Math.floor(diffMs / (1000 * 60 * 60));
  const minutes = Math.floor((diffMs % (1000 * 60 * 60)) / (1000 * 60));

  if (hours > 0) return `${hours}h ${minutes}m`;
  return `${minutes}m`;
}

export default function HomePage() {
  const router = useRouter();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [artifacts, setArtifacts] = useState<Artifact[]>([]); // New State
  const [inputMessage, setInputMessage] = useState('');

  // Fetch threads and datasets for the sidebar
  useEffect(() => {
    const fetchSidebarData = async () => {
      const user = auth.currentUser;
      if (user) {
        try {
          const [threadsData, datasetsData, artifactsData] = await Promise.all([
            chatService.listThreads(user.uid),
            chatService.listDatasets(user.uid),
            chatService.listArtifacts(user.uid)
          ]);

          setConversations(threadsData.map((t: any) => ({
            id: t.id,
            title: t.title,
            messages: [],
            updatedAt: new Date(t.updatedAt)
          })));

          setDatasets(datasetsData.map((d: any) => ({
            id: d.id,
            name: d.name,
            url: d.url || '',
            rows: d.rows,
            type: d.type,
            description: d.description
          })));

          setArtifacts(artifactsData.map((a: any) => ({
            id: a.id,
            type: a.type,
            name: a.name,
            url: a.url,
            content: a.content // if available
          })));

        } catch (error) {
          console.error("Failed to fetch sidebar data:", error);
        }
      }
    };

    // Listen for auth state changes if needed, or just run once? 
    // auth.currentUser implies we might wait for auth.
    // Better to use an onAuthStateChanged listener or just retry. 
    // For now simple call if user is present, or maybe useAuth hook if available? 
    // HomePage doesn't use useAuth hook yet.
    fetchSidebarData();
  }, []); // Should dep on user if we had it from a hook

  const handleNewChat = () => {
    // Navigate to a new chat (will be implemented in chat page)
    router.push('/chat');
  };

  const handleSendMessage = async (message: string, file?: File) => {
    // 1. Check auth
    const user = auth.currentUser;
    if (!user) {
      alert("Please sign in to chat.");
      return;
    }

    let datasetUrl: string | undefined;

    // 2. Upload file if present
    if (file) {
      try {
        const uploadResult = await chatService.uploadFile(file, user.uid);
        datasetUrl = uploadResult.url;
      } catch (error) {
        console.error('File upload failed:', error);
        alert(`Failed to upload file: ${error instanceof Error ? error.message : 'Unknown error'}`);
        return;
      }
    }



    try {
      // 3. Create Thread (Fast)
      const thread = await chatService.createThread(user.uid, message.substring(0, 30));

      // 4. Redirect with params for ChatPage to pick up
      const params = new URLSearchParams();
      params.set('id', thread.id);
      params.set('initialPrompt', message);
      if (datasetUrl) params.set('datasetUrl', datasetUrl);

      router.push(`/chat?${params.toString()}`);



      // ... (imports)

      // Helper for formatting time remaining
      function getRemainingTime(resetTimeStr: string) {
        const reset = new Date(resetTimeStr);
        const now = new Date();
        const diffMs = reset.getTime() - now.getTime();

        if (diffMs <= 0) return "soon";

        const hours = Math.floor(diffMs / (1000 * 60 * 60));
        const minutes = Math.floor((diffMs % (1000 * 60 * 60)) / (1000 * 60));

        if (hours > 0) return `${hours}h ${minutes}m`;
        return `${minutes}m`;
      }

      // ... inside handleSendMessage catch block ...
    } catch (error: any) {
      console.error("Failed to start chat:", error);

      if (error.status === 429 && error.data?.resetTime) {
        const timeLeft = getRemainingTime(error.data.resetTime);
        toast.error(`Daily limit reached`, {
          description: `You have reached your daily chat limit. Please come back in ${timeLeft}.`,
          duration: 5000,
        });
      } else {
        toast.error("Failed to start conversation. Please try again.");
      }
    }
  };

  const handleSelectPrompt = (prompt: string) => {
    setInputMessage(prompt);
  };

  const handleSelectConversation = (id: string) => {
    router.push(`/chat?id=${id}`);
  };

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <Sidebar
        conversations={conversations}
        datasets={datasets}
        artifacts={artifacts}
        onNewChat={handleNewChat}
        onSelectConversation={handleSelectConversation}
      />

      {/* Main Content */}
      <div className="flex-1 flex flex-col">
        <Header title="Dashboard" />

        {/* Hero Section with Background */}
        <main className="flex-1 overflow-y-auto relative bg-white">
          {/* Background Image */}
          <div
            className="absolute inset-0 bg-cover bg-center bg-no-repeat opacity-[0.03]"
            style={{
              backgroundImage: 'url(/vulpix-bg.jpeg)',
            }}
          />
          {/* Content */}
          <div className="relative z-10 flex flex-col items-center justify-center min-h-full px-8 py-12">
            <div className="text-center mb-12">
              <div className="relative inline-block">
                <h1 className="text-7xl font-bold text-neutral-900 mb-4 font-heading">
                  Vulpix
                </h1>
                <span className="absolute -top-1 -right-16 bg-violet-600 text-white text-[10px] px-2 py-0.5 rounded font-black tracking-tighter shadow-sm border border-violet-500">
                  BETA
                </span>
              </div>
              <p className="text-xl text-neutral-600 font-body">
                Generate <span className="text-violet-600 font-bold">Production ready</span> datasets in minutes
              </p>
            </div>

            {/* Chat Input */}
            <div className="w-full max-w-4xl mb-8">
              <ChatInput
                onSend={handleSendMessage}
                placeholder="Ask anything about your data..."
                message={inputMessage}
                onMessageChange={setInputMessage}
              />
            </div>

            {/* Prompt Suggestions */}
            <PromptSuggestions onSelectPrompt={handleSelectPrompt} />
          </div>
        </main>
      </div>
    </div>
  );
}
