'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { Sidebar } from '@/components/sidebar/Sidebar';
import { Header } from '@/components/header/Header';
import { ChatInput } from '@/components/chat/ChatInput';
import { PromptSuggestions } from '@/components/chat/PromptSuggestions';
import { Conversation, Dataset, Artifact } from '@/lib/types';
import { chatService } from '@/lib/chatService';
import { auth } from '@/firebase/firebaseClient';

export default function HomePage() {
  const router = useRouter();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [artifacts, setArtifacts] = useState<Artifact[]>([]); // New State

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

  const handleSendMessage = async (message: string) => {
    // 1. Check auth
    const user = auth.currentUser;
    if (!user) {
      alert("Please sign in to chat.");
      return;
    }

    // 3. Send to Backend (Create Thread + Save Prompt + Get Response)
    // We show a loading cursor or state here if needed, but for now blocking is fine to ensure preservation
    try {
      // Optimistic UI update can happen here if we had local state, but we are redirecting
      const response = await chatService.sendMessage({
        userId: user.uid,
        prompt: message
      });
      
      // 4. Redirect to Chat Page
      // The chat page will fetch the history we just created
      if (response && response.threadId) {
        router.push(`/chat?id=${response.threadId}`);
      } else {
        throw new Error("No thread ID returned from backend");
      }
    } catch (error) {
      console.error("Failed to start chat:", error);
      alert("Failed to start conversation. Please try again.");
    }
  };

  const handleSelectPrompt = (prompt: string) => {
    handleSendMessage(prompt);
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
            {/* Hero Text */}
            <div className="text-center mb-12">
              <h1 className="text-7xl font-bold text-neutral-900 mb-4 font-heading">
                Vulpix
              </h1>
              <p className="text-xl text-neutral-600 font-body">
                Do whatever you want to with data.
              </p>
            </div>

            {/* Chat Input */}
            <div className="w-full max-w-4xl mb-8">
              <ChatInput
                onSend={handleSendMessage}
                placeholder="Generate a dataset calculating the weather..."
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
