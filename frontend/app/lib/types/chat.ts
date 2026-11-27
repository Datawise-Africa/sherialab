/**
 * Chat Shared Types
 */

export interface Source {
  case: string;
  url?: string;
  source: string;
}

export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  sources: Source[];
  created_at: string;
}

export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages?: Message[];
  message_count: number;
  last_message?: {
    content: string;
    role: string;
    created_at: string;
  };
}

export interface SendMessageResponse {
  user_message: Message;
  assistant_message: Message;
}
