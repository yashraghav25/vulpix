import { apiFetch } from './apiUtils';
import { Message, Conversation } from './types';

export interface ChatRequest {
  userId: string;
  threadId?: string;
  prompt: string;
  datasetUrl?: string;
}

export interface ChatResponse {
  content: string;
  threadId: string;
  datasets: Record<string, any>;
  artifacts: Record<string, any>;
  workflow_steps: any[];
}

export const chatService = {
  uploadFile: async (file: File, userId: string): Promise<{ url: string; filename: string; size: number }> => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('userId', userId);

    const backendUrl = process.env.NEXT_PUBLIC_BACKEND_URL || 'http://localhost:3000';
    
    const response = await fetch(`${backendUrl}/api/upload`, {
      method: 'POST',
      body: formData,
    });

    if (!response.ok) {
      const error = await response.json();
      throw new Error(error.message || 'Upload failed');
    }

    return response.json();
  },

  createThread: async (userId: string, title?: string): Promise<{ id: string }> => {
    return apiFetch('/api/threads', {
        method: 'POST',
        body: JSON.stringify({ userId, title })
    });
  },

  sendMessage: async (request: ChatRequest): Promise<ChatResponse> => {
    return apiFetch('/api/chat', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  },

  getHistory: async (threadId: string): Promise<{ messages: any[], artifacts: any[] }> => {
    return apiFetch(`/api/history/${threadId}`, {
      method: 'GET',
    });
  },

  listThreads: async (userId: string): Promise<any[]> => {
    return apiFetch(`/api/threads/${userId}`, {
      method: 'GET',
    });
  },

  listDatasets: async (userId: string): Promise<any[]> => {
    return apiFetch(`/api/datasets/${userId}`, {
      method: 'GET',
    });
  },

  listArtifacts: async (userId: string): Promise<any[]> => {
    return apiFetch(`/api/artifacts/${userId}`, {
      method: 'GET',
    });
  }
};
