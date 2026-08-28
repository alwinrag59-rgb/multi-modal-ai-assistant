import api from './api';

export interface ValidatedClaimItem {
  claim_text: string;
  is_supported: boolean;
  confidence: number;
}

export interface CitationItem {
  source_type: string;
  source_id: string;
  citation_text: string;
}

export interface ValidationWarningItem {
  warning_type: string;
  message: string;
  severity: string;
}

export interface ValidationResultResponse {
  status: 'VALID' | 'PARTIALLY_SUPPORTED' | 'UNSUPPORTED' | 'CONFLICTING' | 'INSUFFICIENT_EVIDENCE';
  overall_confidence: number;
  validated_claims: ValidatedClaimItem[];
  unsupported_claims: ValidatedClaimItem[];
  citations: CitationItem[];
  warnings: ValidationWarningItem[];
  trace_id: string;
}

export const validationApi = {
  validateResponse: async (
    query: string,
    reasoningSessionId?: string,
    ambiguitySessionId?: string,
    conversationId?: string,
    imageUploadIds: string[] = []
  ): Promise<ValidationResultResponse> => {
    const response = await api.post<ValidationResultResponse>('/validation/validate', {
      query,
      reasoning_session_id: reasoningSessionId,
      ambiguity_session_id: ambiguitySessionId,
      conversation_id: conversationId,
      image_upload_ids: imageUploadIds
    });
    return response.data;
  },

  getValidationSession: async (traceId: string): Promise<ValidationResultResponse> => {
    const response = await api.get<ValidationResultResponse>(`/validation/${traceId}`);
    return response.data;
  }
};
