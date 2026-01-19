'use client';

import { useState, useEffect, useRef } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { Sidebar } from '@/components/sidebar/Sidebar';
import { Header } from '@/components/header/Header';
import { ChatInput } from '@/components/chat/ChatInput';
import { MessageBubble } from '@/components/chat/MessageBubble';
import { Conversation, Dataset, Message } from '@/lib/types';
import { chatService } from '@/lib/chatService';
import { auth } from '@/firebase/firebaseClient';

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

  // Fetch history if conversationId exists
  useEffect(() => {
    const fetchHistory = async () => {
      if (conversationId) {
        setIsLoading(true);
        try {
          const history = await chatService.getHistory(conversationId);
          
          const messages: Message[] = history.messages.map((m: any) => ({
            id: m.id,
            role: m.role,
            content: m.content,
            timestamp: new Date(m.timestamp)
          }));

          const conversation: Conversation = {
            id: conversationId,
            title: messages.length > 0 ? messages[0].content.substring(0, 30) : 'New Conversation',
            messages: messages,
            updatedAt: new Date()
          };
          
          setCurrentConversation(conversation);
        } catch (error) {
          console.error("Failed to fetch history:", error);
          // Fallback to welcome message if history fails (e.g., new thread)
          const welcomeConversation: Conversation = {
            id: conversationId,
            title: 'New Conversation',
            messages: [
              {
                id: 'welcome',
                role: 'assistant',
                content: "Hi, I'm Vulpix. How can I help you today?",
                timestamp: new Date(),
              }
            ],
            updatedAt: new Date(),
          };
          setCurrentConversation(welcomeConversation);
        } finally {
          setIsLoading(false);
        }
      }
    };

    fetchHistory();
  }, [conversationId]);

  // Fetch threads and datasets for the sidebar
  useEffect(() => {
    const fetchSidebarData = async () => {
      const user = auth.currentUser;
      if (user) {
        try {
          const [threadsData, datasetsData] = await Promise.all([
            chatService.listThreads(user.uid),
            chatService.listDatasets(user.uid)
          ]);

          setConversations(threadsData.map((t: any) => ({
            id: t.id,
            title: t.title,
            messages: [], // We don't need full messages for the sidebar
            updatedAt: new Date(t.updatedAt)
          })));

          setDatasets(datasetsData.map((d: any) => ({
            id: d.id,
            name: d.name,
            rows: d.rows,
            type: d.type
          })));
        } catch (error) {
          console.error("Failed to fetch sidebar data:", error);
        }
      }
    };

    fetchSidebarData();
  }, [auth.currentUser]);

  const handleNewChat = () => {
    router.push('/');
  };

  const handleSendMessage = async (content: string) => {
    if (!currentConversation || !conversationId) return;
    const user = auth.currentUser;
    if (!user) return;

    // Add user message to UI immediately
    const userMessage: Message = {
      id: Date.now().toString(),
      role: 'user',
      content,
      timestamp: new Date(),
    };

    setCurrentConversation({
      ...currentConversation,
      messages: [...currentConversation.messages, userMessage],
      updatedAt: new Date(),
    });

    setIsLoading(true);

    try {
      const response = await chatService.sendMessage({
        userId: user.uid,
        threadId: conversationId,
        prompt: content,
        // datasetUrl: ... (get this from global state if defined)
      });

      // Add assistant response to UI
      const assistantMessage: Message = {
        id: Date.now().toString(),
        role: 'assistant',
        content: response.content,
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
    } catch (error) {
      console.error("Chat Error:", error);
      const errorMessage: Message = {
        id: 'error-' + Date.now(),
        role: 'assistant',
        content: 'Sorry, I encountered an error processing your request.',
        timestamp: new Date(),
      };
      setCurrentConversation((prev) => {
        if (!prev) return null;
        return {
          ...prev,
          messages: [...prev.messages, errorMessage],
        };
      });
    } finally {
      setIsLoading(false);
    }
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
