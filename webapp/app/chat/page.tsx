'use client';

import { useState, useEffect, useRef, useCallback } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { Sidebar } from '@/components/sidebar/Sidebar';
import { Header } from '@/components/header/Header';
import { ChatInput } from '@/components/chat/ChatInput';
import { MessageBubble } from '@/components/chat/MessageBubble';
import { LiveSteps } from '@/components/chat/LiveSteps';
import { Conversation, Dataset, Artifact, Message, WorkflowStep } from '@/lib/types';
import { chatService } from '../../lib/chatService';
import { auth } from '@/firebase/firebaseClient';
import { toast } from 'sonner';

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
  const [abortController, setAbortController] = useState<AbortController | null>(null);
  const [inputMessage, setInputMessage] = useState('');
  const [stagedDataset, setStagedDataset] = useState<Dataset | null>(null);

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
            const workflowSteps = meta.workflow_steps || meta.workflowSteps || undefined;
            const consultantAdvice = meta.consultant_advice || meta.consultantAdvice || undefined;

            return {
              id: m.id,
              role: m.role,
              content: m.content,
              timestamp: new Date(m.timestamp),
              datasets: datasets,
              artifacts: artifacts,
              workflowSteps: workflowSteps,
              consultantAdvice: consultantAdvice,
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

  // Auto-send if initialPrompt is present
  const hasAutoSent = useRef(false);

  useEffect(() => {
    const user = auth.currentUser;
    const initialPrompt = searchParams.get('initialPrompt');
    const initialDatasetUrl = searchParams.get('datasetUrl');

    // Only auto-send if:
    // 1. We have an ID
    // 2. We have a prompt
    // 3. We haven't sent yet
    // 4. User is authenticated
    // 5. Conversation state is initialized (so handleSendMessage doesn't bail)
    if (conversationId && initialPrompt && !hasAutoSent.current && user && currentConversation) {
      console.log('Auto-sending initial prompt:', initialPrompt);
      hasAutoSent.current = true;
      // Small timeout to ensure state is stable?
      setTimeout(() => {
        handleSendMessage(initialPrompt, undefined, initialDatasetUrl || undefined);
      }, 0);
    }
  }, [conversationId, searchParams, auth.currentUser, currentConversation]);

  const handleSendMessage = async (content: string, file?: File, datasetUrlOverride?: string) => {
    // If a dataset was staged, use its URL as the override
    const effectiveDatasetUrl = datasetUrlOverride || stagedDataset?.url;
    
    if (!currentConversation || !conversationId) return;
    const user = auth.currentUser;
    if (!user) return;

    // 1. Create Optimistic Message
    const tempMessageId = Date.now().toString();
    const optimisticDatasetId = 'optimistic-' + tempMessageId;
    let datasetUrl = effectiveDatasetUrl;

    // Determine dataset display state
    let datasetsDisplay: Dataset[] | undefined = undefined;

    if (file) {
      datasetsDisplay = [{
        id: optimisticDatasetId,
        name: file.name,
        url: '',
        description: 'Uploading...',
        status: 'uploading'
      }];
    } else if (datasetUrl) {
      // If we have a URL but no file (e.g. from Home Page redirect or Staged Dataset)
      // We consider it "uploaded" already (or at least valid)
      datasetsDisplay = [{
        id: optimisticDatasetId,
        name: stagedDataset ? stagedDataset.name : 'Uploaded Dataset',
        url: datasetUrl,
        description: 'Uploaded dataset',
        status: 'completed'
      }];
    }

    const userMessage: Message = {
      id: tempMessageId,
      role: 'user',
      content,
      timestamp: new Date(),
      datasets: datasetsDisplay
    };

    // Update UI immediately
    setCurrentConversation(prev => {
      if (!prev) return null;
      return {
        ...prev,
        messages: [...prev.messages, userMessage],
        updatedAt: new Date()
      };
    });

    // 2. Upload file if provided (skip if we have override)
    if (file && !datasetUrl) {
      console.log('Uploading file to GCS:', file.name);
      try {
        const uploadResult = await chatService.uploadFile(file, user.uid);
        datasetUrl = uploadResult.url;
        console.log('File uploaded successfully:', datasetUrl);

        // Update message with success status
        setCurrentConversation(prev => {
          if (!prev) return null;
          return {
            ...prev,
            messages: prev.messages.map(msg => {
              if (msg.id === tempMessageId && msg.datasets) {
                return {
                  ...msg,
                  datasets: msg.datasets.map(ds => ds.id === optimisticDatasetId ? {
                    ...ds,
                    url: datasetUrl!,
                    description: 'Uploaded dataset',
                    status: 'completed'
                  } : ds)
                };
              }
              return msg;
            })
          };
        });
      } catch (error: any) {
        console.error('File upload failed:', error);

        // Error handling for Upload
        toast.error("File upload failed", { description: error.message });

        // Update message with error status
        setCurrentConversation(prev => {
          if (!prev) return null;
          return {
            ...prev,
            messages: prev.messages.map(msg => {
              if (msg.id === tempMessageId && msg.datasets) {
                return {
                  ...msg,
                  datasets: msg.datasets.map(ds => ds.id === optimisticDatasetId ? {
                    ...ds,
                    status: 'error',
                    description: 'Upload failed'
                  } : ds)
                };
              }
              return msg;
            })
          };
        });
        return;
      }
    }

    const controller = new AbortController();
    setAbortController(controller);

    setIsLoading(true);
    setIsStreaming(true);
    setStreamingRequest({
      userId: user.uid,
      threadId: conversationId,
      prompt: content,
      datasetUrl: datasetUrl,
    });

    // Clear staged dataset after sending
    setStagedDataset(null);

    // Note: Streaming errors are handled in handleStreamError via component.
    // However, if we move the POST request logic here from LiveSteps or catch it early...
    // Currently LiveSteps handles the streaming POST. We need it to handle 429 on init.
    // LiveSteps component logic might need to bubble up 429.
    // Or we can pre-check? No, we don't want duplicate calls.
    // We should probably rely on LiveSteps onError.
  };

  // Update handleStreamError to handle 429 logic? 
  // LiveSteps basically receives the stream. If the initial fetch fails with 429, it should treat it as error.


  // Handle streaming completion
  const handleStreamComplete = useCallback((response: {
    content: string;
    thread_id: string;
    datasets?: Record<string, any>;
    artifacts?: Record<string, any>;
    workflowSteps?: WorkflowStep[];
    consultantAdvice?: string;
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
      workflowSteps: response.workflowSteps,
      consultantAdvice: response.consultantAdvice,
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

  // Handle manual stop
  const handleStopMessage = useCallback(() => {
    if (abortController) {
      abortController.abort();
      setAbortController(null);
      setIsStreaming(false);
      setIsLoading(false);
      setStreamingRequest(null);
    }
  }, [abortController]);

  // Handle streaming error
  const handleStreamError = useCallback((error: string) => {
    setIsStreaming(false);
    setStreamingRequest(null);
    setIsLoading(false);

    if (error.includes('limit') || error.includes('429')) {
      let description = "You have reached your daily limit. Please come back later.";

      // Parse resetTime if available (Format: "Rate limit reached|2023-10-27T10:00:00.000Z")
      if (error.includes('|')) {
        const parts = error.split('|');
        if (parts.length > 1) {
          const remaining = getRemainingTime(parts[1]);
          description = `Limit reached. Come back in ${remaining}.`;
        }
      }

      toast.error("Daily limit reached", {
        description: description,
        duration: 5000
      });
      // Don't add an error message bubble if it's just a rate limit? 
      // Or maybe we do want to show it in chat too. 
      // Let's show it in chat as well for persistence.
    } else {
      toast.error("An error occurred", { description: error });
    }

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
  }, [getRemainingTime]);

  const handleDatasetSelect = useCallback((datasetName: string) => {
    handleSendMessage(`Use ${datasetName}`);
  }, [handleSendMessage]);

  const handleInjectInput = useCallback((textToInjectOrDataset: string | Dataset) => {
    if (typeof textToInjectOrDataset === 'string') {
      setInputMessage(prev => {
        const trimmed = prev.trim();
        return trimmed ? `${trimmed} ${textToInjectOrDataset} ` : `${textToInjectOrDataset} `;
      });
    } else {
      setStagedDataset(textToInjectOrDataset);
    }
  }, []);

  const handleEditPrompt = useCallback((content: string) => {
    setInputMessage(content);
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
              <MessageBubble
                key={message.id}
                message={message}
                onDatasetSelect={handleDatasetSelect}
                onInjectInput={handleInjectInput}
                onEditPrompt={handleEditPrompt}
              />
            ))}

            {/* Live Streaming Progress (replaces static loading) */}
            {isStreaming && streamingRequest && (
              <LiveSteps
                isActive={isStreaming}
                requestPayload={streamingRequest}
                abortSignal={abortController?.signal}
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

        <ChatInput
          onSend={handleSendMessage}
          onStop={handleStopMessage}
          placeholder="Ask Vulpix..."
          disabled={isLoading || isStreaming}
          message={inputMessage}
          onMessageChange={setInputMessage}
          stagedDataset={stagedDataset}
          onRemoveStagedDataset={() => setStagedDataset(null)}
        />
      </div>
    </div>
  );
}
