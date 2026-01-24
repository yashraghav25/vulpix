'use client';

import { useState, useEffect, useRef, useCallback } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { Sidebar } from '@/components/sidebar/Sidebar';
import { Header } from '@/components/header/Header';
import { ChatInput } from '@/components/chat/ChatInput';
import { MessageBubble } from '@/components/chat/MessageBubble';
import { LiveSteps } from '@/components/chat/LiveSteps';
import { Conversation, Dataset, Artifact, Message } from '@/lib/types';
import { chatService } from '@/lib/chatService';
import { auth } from '@/firebase/firebaseClient';

export default function ChatPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const conversationId = searchParams.get('id');

  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [artifacts, setArtifacts] = useState<Artifact[]>([]);
  const [currentConversation, setCurrentConversation] = useState<Conversation | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamingRequest, setStreamingRequest] = useState<{
    userId: string;
    threadId: string;
    prompt: string;
    datasetUrl?: string;
  } | null>(null);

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

          const messages: Message[] = history.messages.map((m: any) => {
             // Extract datasets and artifacts from metadata
             // The DB service returns metadata as a parsed object
             const meta = m.metadata || {};
             let datasets = meta.datasets ? (Array.isArray(meta.datasets) ? meta.datasets : Object.values(meta.datasets)) : undefined;

             // Fallback: If we have a legacy/simple datasetUrl but no datasets array
             if (!datasets && meta.datasetUrl) {
                 datasets = [{
                     id: 'dataset-' + m.id,
                     name: 'Uploaded Dataset',
                     url: meta.datasetUrl,
                     description: 'Uploaded dataset'
                 }];
             }

             const artifacts = meta.artifacts ? (Array.isArray(meta.artifacts) ? meta.artifacts : Object.values(meta.artifacts)) : undefined;

             return {
                id: m.id,
                role: m.role,
                content: m.content,
                timestamp: new Date(m.timestamp),
                datasets: datasets,
                artifacts: artifacts
             };
          });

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
          const [threadsData, datasetsData, artifactsData] = await Promise.all([
            chatService.listThreads(user.uid),
            chatService.listDatasets(user.uid),
            chatService.listArtifacts(user.uid)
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
            content: a.content 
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

  const handleSendMessage = async (content: string, file?: File) => {
    if (!currentConversation || !conversationId) return;
    const user = auth.currentUser;
    if (!user) return;

    let datasetUrl: string | undefined;

    // Upload file to GCS if provided
    if (file) {
      console.log('Uploading file to GCS:', file.name);
      try {
        const uploadResult = await chatService.uploadFile(file, user.uid);
        datasetUrl = uploadResult.url;
        console.log('File uploaded successfully:', datasetUrl);
      } catch (error) {
        console.error('File upload failed:', error);
        alert(`Failed to upload file: ${error instanceof Error ? error.message : 'Unknown error'}`);
        setIsLoading(false);
        return;
      }
    }

    // Add user message to UI immediately
    const userMessage: Message = {
      id: Date.now().toString(),
      role: 'user',
      content,
      timestamp: new Date(),
      datasets: file ? [{
        id: 'uploaded-' + Date.now(),
        name: file.name,
        url: datasetUrl!,
        description: 'Uploaded dataset'
      }] : undefined
    };

    setCurrentConversation({
      ...currentConversation,
      messages: [...currentConversation.messages, userMessage],
      updatedAt: new Date(),
    });

    setIsLoading(true);
    setIsStreaming(true);
    setStreamingRequest({
      userId: user.uid,
      threadId: conversationId,
      prompt: content,
      datasetUrl: datasetUrl,
    });
  };

  // Handle streaming completion
  const handleStreamComplete = useCallback((response: {
    content: string;
    thread_id: string;
    datasets?: Record<string, any>;
    artifacts?: Record<string, any>;
  }) => {
    setIsStreaming(false);
    setStreamingRequest(null);
    setIsLoading(false);

    console.log('[ChatPage] handleStreamComplete called with:', response);

    // Parse datasets and artifacts from response
    const responseDatasets = response.datasets ? Object.values(response.datasets) : [];
    const responseArtifacts = response.artifacts ? Object.values(response.artifacts) : [];

    console.log('[ChatPage] Parsed datasets:', responseDatasets);
    console.log('[ChatPage] Parsed artifacts:', responseArtifacts);

    // Add assistant response to UI with datasets and artifacts
    const assistantMessage: Message = {
      id: Date.now().toString(),
      role: 'assistant',
      content: response.content,
      timestamp: new Date(),
      datasets: responseDatasets.length > 0 ? responseDatasets : undefined,
      artifacts: responseArtifacts.length > 0 ? responseArtifacts : undefined,
      animate: true,
    };

    // Update datasets in sidebar (append new ones)
    if (responseDatasets.length > 0) {
      setDatasets((prev: Dataset[]) => {
        // Filter out duplicates based on ID
        const newDatasets = responseDatasets.map((d: any) => ({
             ...d, 
             rows: d.row_count || d.rows, // Map row_count to rows
             type: d.type || 'dataset'
        }));
        
        const existingIds = new Set(prev.map(d => d.id));
        const uniqueNewDatasets = newDatasets.filter((d: any) => !existingIds.has(d.id));
        
        return [...prev, ...uniqueNewDatasets];
      });
    }

    // Update artifacts in sidebar (append new ones)
    if (responseArtifacts.length > 0) {
      setArtifacts((prev: Artifact[]) => [...prev, ...responseArtifacts]);
    }

    setCurrentConversation((prev: Conversation | null) => {
      if (!prev) return null;
      return {
        ...prev,
        messages: [...prev.messages, assistantMessage],
        updatedAt: new Date(),
      };
    });
  }, []);

  // Handle streaming error
  const handleStreamError = useCallback((error: string) => {
    setIsStreaming(false);
    setStreamingRequest(null);
    setIsLoading(false);

    const errorMessage: Message = {
      id: 'error-' + Date.now(),
      role: 'assistant',
      content: error || 'Sorry, I encountered an error processing your request.',
      timestamp: new Date(),
    };
    setCurrentConversation((prev: Conversation | null) => {
      if (!prev) return null;
      return {
        ...prev,
        messages: [...prev.messages, errorMessage],
      };
    });
  }, []);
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
            {currentConversation?.messages.map((message: Message) => (
              <MessageBubble key={message.id} message={message} />
            ))}

            {/* Live Streaming Progress (replaces static loading) */}
            {isStreaming && streamingRequest && (
              <LiveSteps
                isActive={isStreaming}
                requestPayload={streamingRequest}
                onComplete={handleStreamComplete}
                onError={handleStreamError}
              />
            )}

            {/* Fallback loading when not streaming */}
            {isLoading && !isStreaming && (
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
