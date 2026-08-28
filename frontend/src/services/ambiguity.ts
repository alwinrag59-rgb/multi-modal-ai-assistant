import api from './api';

export interface IssueItem {
  type: string;
  severity: string;
}

export interface ClarificationQuestionItem {
  priority: number;
  issue_type: string;
  question: string;
}

export interface AmbiguityResultResponse {
  status: 'clear' | 'needs_clarification' | 'insufficient_evidence' | 'conflicting_evidence' | 'low_confidence';
  confidence: number;
  issues: IssueItem[];
  clarification_questions: ClarificationQuestionItem[];
  session_id: string;
}

export const ambiguityApi = {
  analyzeAmbiguity: async (
    query: string,
    reasoningSessionId?: string,
    conversationId?: string,
    imageUploadIds: string[] = []
  ): Promise<AmbiguityResultResponse> => {
    const response = await api.post<AmbiguityResultResponse>('/ambiguity/analyze', {
      query,
      reasoning_session_id: reasoningSessionId,
      conversation_id: conversationId,
      image_upload_ids: imageUploadIds
    });
    return response.data;
  },

  getAmbiguitySession: async (sessionId: string): Promise<AmbiguityResultResponse> => {
    const response = await api.get<AmbiguityResultResponse>(`/ambiguity/${sessionId}`);
    return response.data;
  }
};
