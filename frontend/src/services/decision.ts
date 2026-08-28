import api from './api';

export interface ExecutionStepItem {
  step_name: string;
  status: 'completed' | 'skipped' | 'failed';
  duration_ms: number;
}

export interface TimingMetrics {
  total_duration_ms: number;
  db_latency_ms: number;
  model_latency_ms: number;
}

export interface DecisionLogItem {
  rule_triggered: string;
  log_message: string;
}

export interface DecisionResultResponse {
  decision: 'DIRECT_RESPONSE' | 'RUN_RETRIEVAL' | 'RUN_REASONING' | 'RUN_IMAGE_ANALYSIS' | 'ASK_CLARIFICATION' | 'BLOCK_RESPONSE';
  pipeline: string[];
  trace_id: string;
  status: string;
  timing: TimingMetrics;
  steps: ExecutionStepItem[];
  logs: DecisionLogItem[];
  final_answer?: string;
  confidence?: number;
  evidence_summary?: string;
  follow_up_question?: string;
  validation?: any;
  object_confidence?: number;
  species_confidence?: number;
  visual_quality_confidence?: number;
  evidence_confidence?: number;
  overall_answer_confidence?: number;
  final_response?: {
    answer: string;
    confidence?: number;
    evidence: any[];
  };
  developer_diagnostics?: {
    pipeline_steps: string[];
    confidence_dimensions: Record<string, number | null>;
    timings: Record<string, number>;
    validation?: any;
  };
}

export const decisionApi = {
  executeWorkflow: async (
    query: string,
    conversationId?: string,
    imageUploadIds: string[] = []
  ): Promise<DecisionResultResponse> => {
    const response = await api.post<DecisionResultResponse>('/decision/execute', {
      query,
      conversation_id: conversationId,
      image_upload_ids: imageUploadIds
    });
    return response.data;
  },

  getExecutionTrace: async (traceId: string): Promise<DecisionResultResponse> => {
    const response = await api.get<DecisionResultResponse>(`/decision/${traceId}`);
    return response.data;
  }
};
