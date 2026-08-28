import api from './api';

export interface Entity {
  id: string;
  conversation_id: string;
  message_id?: string;
  entity_name: string;
  entity_type: string;
  attributes_json: string;
  created_at: string;
}

export interface ImageReference {
  id: string;
  conversation_id: string;
  message_id: string;
  upload_id: string;
  analysis_id?: string;
  created_at: string;
}

export interface Message {
  id: string;
  conversation_id: string;
  role: 'user' | 'assistant' | 'system' | 'tool';
  content: string;
  metadata_json: string;
  token_count: number;
  entities: Entity[];
  image_references: ImageReference[];
  created_at: string;
}

export interface Conversation {
  id: string;
  user_id: string;
  title: string;
  summary?: string;
  system_prompt?: string;
  created_at: string;
  updated_at: string;
}

export interface SlidingContextWindow {
  conversation_id: string;
  title: string;
  system_prompt?: string;
  active_summary?: string;
  recent_messages: Message[];
  total_messages: number;
}

export const conversationApi = {
  createConversation: async (title = 'New Conversation', systemPrompt?: string): Promise<Conversation> => {
    const response = await api.post<Conversation>('/conversations', {
      title,
      system_prompt: systemPrompt
    });
    return response.data;
  },

  listConversations: async (search?: string, skip = 0, limit = 50): Promise<Conversation[]> => {
    const params = new URLSearchParams();
    if (search) params.append('search', search);
    params.append('skip', skip.toString());
    params.append('limit', limit.toString());

    const response = await api.get<Conversation[]>(`/conversations?${params.toString()}`);
    return response.data;
  },

  getConversationDetails: async (id: string): Promise<SlidingContextWindow> => {
    const response = await api.get<SlidingContextWindow>(`/conversations/${id}`);
    return response.data;
  },

  renameConversation: async (id: string, title: string): Promise<Conversation> => {
    const response = await api.patch<Conversation>(`/conversations/${id}`, { title });
    return response.data;
  },

  deleteConversation: async (id: string): Promise<{ status: string }> => {
    const response = await api.delete<{ status: string }>(`/conversations/${id}`);
    return response.data;
  },

  postMessage: async (
    conversationId: string,
    role: 'user' | 'assistant' | 'system' | 'tool',
    content: string,
    imageUploadIds: string[] = [],
    metadata: Record<string, any> | null = null
  ): Promise<Message> => {
    const response = await api.post<Message>('/messages', {
      conversation_id: conversationId,
      role,
      content,
      image_upload_ids: imageUploadIds,
      metadata
    });
    return response.data;
  },

  listMessages: async (conversationId: string, skip = 0, limit = 50): Promise<Message[]> => {
    const response = await api.get<Message[]>(`/messages/${conversationId}?skip=${skip}&limit=${limit}`);
    return response.data;
  }
};
