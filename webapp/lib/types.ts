export type Role = 'user' | 'assistant' | 'system';

export interface Message {
  id: string;
  role: Role;
  content: string;
  timestamp: Date;
  datasets?: Dataset[];
  artifacts?: Artifact[];
  animate?: boolean;
}

export interface Conversation {
  id: string;
  title: string;
  messages: Message[];
  updatedAt: Date;
}

export interface User {
  id: string;
  name: string;
  avatarUrl?: string;
}

export interface Dataset {
  id: string;
  name: string;
  url: string;
  description?: string;
  rows?: number;
  type?: string;
  status?: 'uploading' | 'completed' | 'error';
}

export interface Artifact {
  id: string;
  name: string;
  url: string;
  type: string;
  description?: string;
  metadata?: Record<string, any>;
  row_count?: number;
  column_count?: number;
  source_tool?: string;
}
