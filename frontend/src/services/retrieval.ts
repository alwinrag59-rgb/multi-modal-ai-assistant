import api from './api';

export interface EvidenceItem {
  chunk_id: string;
  document_id: string;
  source_type: string;
  source_id: string;
  title: string;
  content: string;
  score: number;
  rerank_score: number;
  metadata: Record<string, any>;
}

export interface SearchResponse {
  query: string;
  total_found: number;
  evidence: EvidenceItem[];
}

export interface KnowledgeDocument {
  id: string;
  user_id: string;
  source_type: string;
  source_id: string;
  title: string;
  content: string;
  metadata_json: string;
  created_at: string;
}

export const retrievalApi = {
  indexContent: async (
    sourceType: string,
    sourceId: string,
    title: string,
    content: string,
    metadata: Record<string, any> = {}
  ): Promise<KnowledgeDocument> => {
    const response = await api.post<KnowledgeDocument>('/retrieval/index', {
      source_type: sourceType,
      source_id: sourceId,
      title,
      content,
      metadata
    });
    return response.data;
  },

  searchEvidence: async (
    query: string,
    topK = 5,
    sourceType?: string,
    sourceId?: string
  ): Promise<SearchResponse> => {
    const response = await api.post<SearchResponse>('/retrieval/search', {
      query,
      top_k: topK,
      source_type: sourceType,
      source_id: sourceId
    });
    return response.data;
  },

  getDocument: async (id: string): Promise<KnowledgeDocument> => {
    const response = await api.get<KnowledgeDocument>(`/retrieval/document/${id}`);
    return response.data;
  }
};
