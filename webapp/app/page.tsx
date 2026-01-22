'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { Sidebar } from '@/components/sidebar/Sidebar';
import { Header } from '@/components/header/Header';
import { ChatInput } from '@/components/chat/ChatInput';
import { PromptSuggestions } from '@/components/chat/PromptSuggestions';
import { Conversation, Dataset } from '@/lib/types';

export default function HomePage() {
  const router = useRouter();
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);

  const handleNewChat = () => {
    // Navigate to a new chat (will be implemented in chat page)
    router.push('/chat');
  };

  const handleSendMessage = (message: string) => {
    // Create a new conversation and navigate to chat
    const newConversation: Conversation = {
      id: Date.now().toString(),
      title: message.slice(0, 50) + (message.length > 50 ? '...' : ''),
      messages: [
        {
          id: '1',
          role: 'user',
          content: message,
          timestamp: new Date(),
        },
      ],
      updatedAt: new Date(),
    };

    setConversations([newConversation, ...conversations]);
    
    // Navigate to chat with the conversation ID
    router.push(`/chat?id=${newConversation.id}`);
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
