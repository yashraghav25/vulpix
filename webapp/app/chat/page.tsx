'use client';

import { useState, useEffect, useRef } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { Sidebar } from '@/components/sidebar/Sidebar';
import { Header } from '@/components/header/Header';
import { ChatInput } from '@/components/chat/ChatInput';
import { MessageBubble } from '@/components/chat/MessageBubble';
import { Conversation, Dataset, Message } from '@/lib/types';

export default function ChatPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const conversationId = searchParams.get('id');
  
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [currentConversation, setCurrentConversation] = useState<Conversation | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom when messages change
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [currentConversation?.messages]);

  // Initialize with a welcome message if this is a new conversation
  useEffect(() => {
    if (!currentConversation && conversationId) {
      const newConversation: Conversation = {
        id: conversationId,
        title: 'Introduction to Synthetic Data',
        messages: [
          {
            id: 'welcome',
            role: 'assistant',
            content: `Hi, I'm Vulpix.

I'm here to help you manage the entire data lifecycle. You can ask me to:

• Analyze: Create dashboards and run predictive models
• Process: Build automated ETL pipelines and clean messy data
• Secure: Encrypt sensitive files and enforce governance policies
• Generate: Create high-fidelity synthetic data for testing
• Connect: Integrate APIs and stream real-time data sources

What are we building today?`,
            timestamp: new Date(),
          },
        ],
        updatedAt: new Date(),
      };
      setCurrentConversation(newConversation);
      setConversations([newConversation]);
    }
  }, [conversationId, currentConversation]);

  const handleNewChat = () => {
    router.push('/');
  };

  const handleSendMessage = (content: string) => {
    if (!currentConversation) return;

    // Add user message
    const userMessage: Message = {
      id: Date.now().toString(),
      role: 'user',
      content,
      timestamp: new Date(),
    };

    const updatedMessages = [...currentConversation.messages, userMessage];
    
    setCurrentConversation({
      ...currentConversation,
      messages: updatedMessages,
      updatedAt: new Date(),
    });

    // Simulate loading state
    setIsLoading(true);

    // TODO: This is where the backend call will happen
    // For now, we'll just show the loading state
    setTimeout(() => {
      setIsLoading(false);
      
      // Add a placeholder assistant response
      const assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: 'This is where the AI response will appear. Backend integration coming soon.',
        timestamp: new Date(),
      };

      setCurrentConversation((prev) => {
        if (!prev) return null;
        return {
          ...prev,
          messages: [...prev.messages, assistantMessage],
          updatedAt: new Date(),
        };
      });
    }, 2000);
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
        currentConversationId={conversationId || undefined}
        onNewChat={handleNewChat}
        onSelectConversation={handleSelectConversation}
      />

      {/* Main Content */}
      <div className="flex-1 flex flex-col bg-white">
        <Header 
          title={currentConversation?.title || 'New Chat'} 
        />

        {/* Chat Messages */}
        <main className="flex-1 overflow-y-auto px-8 py-6 bg-white">
          <div className="max-w-4xl mx-auto">
            {currentConversation?.messages.map((message) => (
              <MessageBubble key={message.id} message={message} />
            ))}
            
            {/* Loading Message */}
            {isLoading && (
              <MessageBubble
                message={{
                  id: 'loading',
                  role: 'assistant',
                  content: '',
                  timestamp: new Date(),
                }}
                isLoading={true}
              />
            )}
            
            <div ref={messagesEndRef} />
          </div>
        </main>

        {/* Chat Input */}
        <ChatInput
          onSend={handleSendMessage}
          placeholder="Ask Vulpix..."
          disabled={isLoading}
        />
      </div>
    </div>
  );
}
