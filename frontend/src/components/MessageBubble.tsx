'use client';

import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';

interface Entity {
  id: string;
  entity_name: string;
  entity_type: string;
}

interface ImageReference {
  id: string;
  upload_id: string;
}

interface Message {
  id: string;
  role: 'user' | 'assistant' | 'system' | 'tool';
  content: string;
  token_count: number;
  entities?: Entity[];
  image_references?: ImageReference[];
  metadata_json?: string;
}

interface MessageBubbleProps {
  msg: Message;
  onCopy?: (text: string) => void;
  onRegenerate?: (msgId: string) => void;
  onRetry?: () => void;
  isFailed?: boolean;
  developerMode?: boolean; // Toggles developer diagnostics panel
}

export const MessageBubble: React.FC<MessageBubbleProps> = ({
  msg,
  onCopy,
  onRegenerate,
  onRetry,
  isFailed,
  developerMode = false
}) => {
  const [isDiagnosticsOpen, setIsDiagnosticsOpen] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(msg.content);
    if (onCopy) onCopy(msg.content);
  };

  // Parse metadata from JSON field
  let metadata: Record<string, any> = {};
  if (msg.metadata_json) {
    try {
      metadata = JSON.parse(msg.metadata_json);
    } catch (e) {
      metadata = {};
    }
  }

  return (
    <div
      className={`flex flex-col ${
        msg.role === 'user' ? 'items-end' : 'items-start'
      } space-y-1 w-full`}
      aria-label={`${msg.role} message`}
    >
      <div
        className={`max-w-2xl w-full rounded-2xl px-5 py-4 text-sm shadow-sm transition space-y-3 ${
          msg.role === 'user'
            ? 'bg-blue-600 text-white rounded-br-none'
            : msg.role === 'assistant'
            ? 'bg-slate-800 text-slate-100 border border-slate-700 rounded-bl-none'
            : 'bg-amber-950/40 text-amber-200 border border-amber-800/40'
        }`}
      >
        {/* Header Metadata */}
        <div className="flex items-center justify-between text-[10px] opacity-75 border-b border-white/10 pb-1.5 mb-2 font-mono">
          <span className="font-bold uppercase tracking-wider">{msg.role}</span>
          <div className="flex items-center space-x-2">
            <span>{msg.token_count} tokens</span>
            {onCopy && (
              <button
                onClick={handleCopy}
                className="hover:text-blue-300 transition focus:outline-none"
                title="Copy message content"
                aria-label="Copy message"
              >
                📋 Copy
              </button>
            )}
            {msg.role === 'assistant' && onRegenerate && (
              <button
                onClick={() => onRegenerate(msg.id)}
                className="hover:text-indigo-300 transition focus:outline-none"
                title="Regenerate message"
                aria-label="Regenerate message"
              >
                🔄 Regenerate
              </button>
            )}
          </div>
        </div>

        {/* Content Rendered with React Markdown */}
        <div className="prose prose-invert max-w-none text-xs leading-relaxed space-y-2">
          {msg.role === 'user' ? (
            <p className="whitespace-pre-wrap">{msg.content}</p>
          ) : (
            <ReactMarkdown
              components={{
                code: ({ children, className, ...props }) => {
                  const inline = !className;
                  return inline ? (
                    <code className="bg-slate-950 px-1 py-0.5 rounded text-rose-400 font-mono text-[11px]" {...props}>
                      {children}
                    </code>
                  ) : (
                    <pre className="bg-slate-950 p-3 rounded-lg overflow-x-auto text-[11px] font-mono text-emerald-400 border border-slate-800 my-2">
                      <code {...props}>{children}</code>
                    </pre>
                  );
                },
                table: ({ children }) => (
                  <div className="overflow-x-auto my-2 border border-slate-700 rounded-lg">
                    <table className="min-w-full divide-y divide-slate-700 text-left text-xs">{children}</table>
                  </div>
                ),
                th: ({ children }) => <th className="px-3 py-2 bg-slate-900 font-bold text-slate-300">{children}</th>,
                td: ({ children }) => <td className="px-3 py-2 border-t border-slate-700 text-slate-300">{children}</td>,
                ul: ({ children }) => <ul className="list-disc pl-5 my-1 space-y-1">{children}</ul>,
                ol: ({ children }) => <ol className="list-decimal pl-5 my-1 space-y-1">{children}</ol>,
              }}
            >
              {msg.content}
            </ReactMarkdown>
          )}
        </div>

        {/* Synthesized Response Details (Confidence & Evidence) */}
        {msg.role === 'assistant' && (metadata.confidence !== undefined || metadata.evidence_summary) && (
          <div className="mt-3 pt-3 border-t border-slate-700/60 space-y-2.5 text-xs text-left">
            <div className="flex items-center space-x-2">
              <span className="text-[10px] font-semibold text-slate-400 uppercase tracking-wider">Confidence:</span>
              <span className={`px-2 py-0.5 rounded text-[10px] font-semibold font-mono border ${
                metadata.confidence >= 0.80
                  ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
                  : metadata.confidence >= 0.60
                  ? 'bg-amber-500/10 text-amber-400 border-amber-500/20'
                  : 'bg-rose-500/10 text-rose-400 border-rose-500/20'
              }`}>
                {(metadata.confidence * 100).toFixed(0)}%
              </span>
            </div>
            {metadata.evidence_summary && (
              <div className="bg-slate-900/50 p-2.5 rounded-lg border border-slate-700/40 text-[11px] text-slate-300">
                <span className="font-semibold text-slate-400 block text-[9px] uppercase tracking-wider mb-1">Evidence Summary</span>
                {metadata.evidence_summary}
              </div>
            )}
            {metadata.follow_up_question && (
              <div className="bg-amber-500/10 p-2.5 rounded-lg border border-amber-500/20 text-[11px] text-amber-300 flex items-start space-x-2">
                <span className="mt-0.5">🔍</span>
                <div>
                  <span className="font-semibold block text-[9px] uppercase tracking-wider mb-0.5">Required Clarification</span>
                  {metadata.follow_up_question}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Collapsible Developer Mode Diagnostics Panel */}
        {msg.role === 'assistant' && developerMode && (
          <div className="mt-3 pt-3 border-t border-rose-500/10 text-left">
            <button
              onClick={() => setIsDiagnosticsOpen(!isDiagnosticsOpen)}
              className="w-full flex items-center justify-between px-3 py-2 bg-slate-900 hover:bg-slate-850 rounded-xl border border-slate-800 text-[10px] font-semibold text-rose-300 transition"
            >
              <span className="flex items-center space-x-1.5">
                <span>🛠️</span>
                <span>Developer Diagnostics</span>
              </span>
              <span>{isDiagnosticsOpen ? '▼ Hide' : '► Expand'}</span>
            </button>
            
            {isDiagnosticsOpen && (
              <div className="mt-2.5 p-3 bg-slate-950 border border-slate-850 rounded-xl space-y-3 text-[10px] font-mono text-slate-400">
                {/* Confidence Dimensions */}
                {(metadata.object_confidence !== undefined ||
                  metadata.species_confidence !== undefined ||
                  metadata.visual_quality_confidence !== undefined ||
                  metadata.evidence_confidence !== undefined ||
                  metadata.overall_answer_confidence !== undefined) && (
                  <div>
                    <span className="text-[9px] font-bold text-slate-500 uppercase tracking-wider block mb-1">Confidence Dimensions</span>
                    <div className="grid grid-cols-2 gap-2 bg-slate-900/40 p-2 rounded border border-slate-800 text-slate-300">
                      <div>Object Detection: {metadata.object_confidence !== null && metadata.object_confidence !== undefined ? `${(metadata.object_confidence * 100).toFixed(0)}%` : 'N/A'}</div>
                      <div>Species Identification: {metadata.species_confidence !== null && metadata.species_confidence !== undefined ? `${(metadata.species_confidence * 100).toFixed(0)}%` : 'N/A'}</div>
                      <div>Visual Quality: {metadata.visual_quality_confidence !== null && metadata.visual_quality_confidence !== undefined ? `${(metadata.visual_quality_confidence * 100).toFixed(0)}%` : 'N/A'}</div>
                      <div>Evidence Retrieval: {metadata.evidence_confidence !== null && metadata.evidence_confidence !== undefined ? `${(metadata.evidence_confidence * 100).toFixed(0)}%` : 'N/A'}</div>
                      <div className="col-span-2 font-semibold text-rose-300">Overall Answer: {metadata.overall_answer_confidence !== null && metadata.overall_answer_confidence !== undefined ? `${(metadata.overall_answer_confidence * 100).toFixed(0)}%` : 'N/A'}</div>
                    </div>
                  </div>
                )}

                {/* TIMING Metrics */}
                {metadata.timing && (
                  <div>
                    <span className="text-[9px] font-bold text-slate-500 uppercase tracking-wider block mb-1">Execution Timings</span>
                    <div className="grid grid-cols-3 gap-2 bg-slate-900/40 p-2 rounded border border-slate-800 text-slate-300">
                      <div>Total: {metadata.timing.total_duration_ms || 0}ms</div>
                      <div>DB Latency: {metadata.timing.db_latency_ms || 0}ms</div>
                      <div>Model Latency: {metadata.timing.model_latency_ms || 0}ms</div>
                    </div>
                  </div>
                )}

                {/* Pipeline Flow Route */}
                {metadata.pipeline && metadata.pipeline.length > 0 && (
                  <div>
                    <span className="text-[9px] font-bold text-slate-500 uppercase tracking-wider block mb-1">Workflow Pipeline Route</span>
                    <div className="bg-slate-900/40 p-2 rounded border border-slate-800 text-indigo-300 font-bold">
                      {metadata.pipeline.join(' → ')}
                    </div>
                  </div>
                )}

                {/* Detailed Steps */}
                {metadata.steps && metadata.steps.length > 0 && (
                  <div>
                    <span className="text-[9px] font-bold text-slate-500 uppercase tracking-wider block mb-1">Subsystem Execution Steps</span>
                    <table className="min-w-full divide-y divide-slate-800 text-left border border-slate-800">
                      <thead>
                        <tr className="bg-slate-900 text-slate-500">
                          <th className="px-2 py-1">Step</th>
                          <th className="px-2 py-1">Status</th>
                          <th className="px-2 py-1">Latency</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-800">
                        {metadata.steps.map((s: any, idx: number) => (
                          <tr key={idx}>
                            <td className="px-2 py-1 text-slate-300">{s.step_name}</td>
                            <td className={`px-2 py-1 ${s.status === 'completed' ? 'text-emerald-400' : 'text-rose-400'}`}>
                              {s.status}
                            </td>
                            <td className="px-2 py-1">{s.duration_ms}ms</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                {/* Decision Logs */}
                {metadata.logs && metadata.logs.length > 0 && (
                  <div>
                    <span className="text-[9px] font-bold text-slate-500 uppercase tracking-wider block mb-1">Triggered Decision Logs</span>
                    <ul className="list-disc pl-4 space-y-1 text-slate-300">
                      {metadata.logs.map((l: any, idx: number) => (
                        <li key={idx}>
                          <span className="text-amber-400">{l.rule_triggered}:</span> {l.log_message}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Validation Claims */}
                {metadata.validation && (
                  <div>
                    <span className="text-[9px] font-bold text-slate-500 uppercase tracking-wider block mb-1">Validation Reports</span>
                    {metadata.validation.validated_claims && metadata.validation.validated_claims.length > 0 && (
                      <div className="mb-2">
                        <span className="text-emerald-500 block mb-0.5">Validated Claims:</span>
                        {metadata.validation.validated_claims.map((c: any, idx: number) => (
                          <div key={idx}>- ✓ {c.claim_text} ({(c.confidence * 100).toFixed(0)}%)</div>
                        ))}
                      </div>
                    )}
                    {metadata.validation.unsupported_claims && metadata.validation.unsupported_claims.length > 0 && (
                      <div>
                        <span className="text-rose-500 block mb-0.5">Unsupported Claims:</span>
                        {metadata.validation.unsupported_claims.map((c: any, idx: number) => (
                          <div key={idx}>- ✗ {c.claim_text}</div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* Extracted Entities Tag List */}
        {msg.entities && msg.entities.length > 0 && (
          <div className="flex flex-wrap gap-1 pt-2 border-t border-white/10">
            {msg.entities.map((ent) => (
              <span
                key={ent.id}
                className="px-1.5 py-0.5 text-[9px] rounded bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 font-mono"
              >
                🏷️ {ent.entity_name} ({ent.entity_type})
              </span>
            ))}
          </div>
        )}

        {/* Image References Section */}
        {msg.image_references && msg.image_references.length > 0 && (() => {
          const token = typeof window !== 'undefined' ? localStorage.getItem('access_token') || '' : '';
          const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
          return (
            <div className="flex flex-wrap gap-2 pt-2 border-t border-white/10">
              {msg.image_references.map((img) => (
                <div key={img.id} className="relative group rounded-lg overflow-hidden border border-slate-700 bg-slate-950 w-24 h-24">
                  <img
                    src={`${API_BASE_URL}/api/v1/uploads/${img.upload_id}/file?token=${token}`}
                    alt="Referenced upload"
                    className="w-full h-full object-cover group-hover:scale-105 transition duration-300"
                  />
                </div>
              ))}
            </div>
          );
        })()}

        {/* Error Handling & Retries */}
        {isFailed && (
          <div className="flex items-center justify-between p-2 mt-2 bg-rose-500/10 border border-rose-500/20 rounded-lg text-rose-400 text-xs">
            <span>Request failed. Please check network connectivity.</span>
            {onRetry && (
              <button
                onClick={onRetry}
                className="px-2.5 py-1 bg-rose-600 hover:bg-rose-500 text-white font-bold rounded transition"
              >
                Retry
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
