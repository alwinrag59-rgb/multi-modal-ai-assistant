'use client';

import React, { useState } from 'react';
import { AmbiguityResultResponse } from '../services/ambiguity';

interface ClarificationCardProps {
  result: AmbiguityResultResponse;
  onRespondClarification?: (responseQuestion: string, responseText: string) => void;
  onRetry?: () => void;
}

export const ClarificationCard: React.FC<ClarificationCardProps> = ({
  result,
  onRespondClarification,
  onRetry
}) => {
  const [responseInputs, setResponseInputs] = useState<Record<string, string>>({});

  const getStatusBadge = () => {
    switch (result.status) {
      case 'clear':
        return <span className="px-2.5 py-1 text-xs font-bold rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">CLEAR (High Confidence)</span>;
      case 'needs_clarification':
        return <span className="px-2.5 py-1 text-xs font-bold rounded-full bg-amber-500/10 text-amber-400 border border-amber-500/20">NEEDS CLARIFICATION</span>;
      case 'insufficient_evidence':
        return <span className="px-2.5 py-1 text-xs font-bold rounded-full bg-rose-500/10 text-rose-400 border border-rose-500/20">INSUFFICIENT EVIDENCE</span>;
      case 'conflicting_evidence':
        return <span className="px-2.5 py-1 text-xs font-bold rounded-full bg-red-500/10 text-red-400 border border-red-500/20">CONFLICTING EVIDENCE</span>;
      case 'low_confidence':
        return <span className="px-2.5 py-1 text-xs font-bold rounded-full bg-orange-500/10 text-orange-400 border border-orange-500/20">LOW CONFIDENCE</span>;
      default:
        return <span className="px-2.5 py-1 text-xs font-bold rounded-full bg-slate-800 text-slate-400">{result.status}</span>;
    }
  };

  const confidencePercentage = Math.round(result.confidence * 100);

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-2xl p-5 shadow-lg space-y-4 my-3">
      {/* Header & Confidence Meter */}
      <div className="flex items-center justify-between border-b border-slate-800 pb-3">
        <div className="flex items-center space-x-3">
          <svg className="w-5 h-5 text-amber-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
          </svg>
          <h3 className="text-sm font-bold text-slate-100">Ambiguity & Clarification Analysis</h3>
        </div>
        {getStatusBadge()}
      </div>

      {/* Confidence Meter Bar */}
      <div className="space-y-1">
        <div className="flex justify-between text-xs text-slate-400 font-mono">
          <span>Evaluated Confidence Score</span>
          <span className="font-bold text-slate-200">{confidencePercentage}%</span>
        </div>
        <div className="w-full bg-slate-800 h-2 rounded-full overflow-hidden">
          <div
            className={`h-full transition-all duration-500 ${
              confidencePercentage >= 80 ? 'bg-emerald-500' : confidencePercentage >= 65 ? 'bg-amber-500' : 'bg-rose-500'
            }`}
            style={{ width: `${confidencePercentage}%` }}
          />
        </div>
      </div>

      {/* Detected Issues List */}
      {result.issues && result.issues.length > 0 && (
        <div className="space-y-2">
          <span className="text-xs font-semibold text-slate-400">Detected Ambiguity Triggers:</span>
          <div className="flex flex-wrap gap-2">
            {result.issues.map((issue, idx) => (
              <span
                key={idx}
                className="px-2.5 py-1 text-[11px] font-mono rounded-lg bg-slate-800 border border-slate-700 text-slate-300 flex items-center space-x-1.5"
              >
                <span className="w-1.5 h-1.5 rounded-full bg-amber-400" />
                <span>{issue.type.replace(/_/g, ' ')} ({issue.severity})</span>
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Clarification Questions */}
      {result.clarification_questions && result.clarification_questions.length > 0 && (
        <div className="space-y-3 pt-2">
          <span className="text-xs font-bold text-amber-300 uppercase tracking-wider">Suggested Clarification Questions:</span>
          {result.clarification_questions.map((q, idx) => (
            <div key={idx} className="p-3 bg-slate-950/60 border border-slate-800 rounded-xl space-y-2">
              <div className="flex items-center space-x-2 text-xs font-medium text-slate-200">
                <span className="w-5 h-5 rounded-full bg-amber-500/20 text-amber-400 font-bold flex items-center justify-center text-[11px]">
                  {q.priority}
                </span>
                <span>{q.question}</span>
              </div>

              {onRespondClarification && (
                <div className="flex items-center space-x-2 pt-1">
                  <input
                    type="text"
                    placeholder="Provide clarification details..."
                    value={responseInputs[q.question] || ''}
                    onChange={(e) => setResponseInputs({ ...responseInputs, [q.question]: e.target.value })}
                    className="flex-1 bg-slate-900 border border-slate-700 text-xs text-slate-100 placeholder-slate-500 rounded-lg px-3 py-2 focus:outline-none focus:border-amber-500"
                  />
                  <button
                    onClick={() => {
                      if (responseInputs[q.question]?.trim()) {
                        onRespondClarification(q.question, responseInputs[q.question].trim());
                      }
                    }}
                    disabled={!responseInputs[q.question]?.trim()}
                    className="px-3 py-2 bg-amber-600 hover:bg-amber-500 disabled:opacity-50 text-white font-semibold text-xs rounded-lg transition"
                  >
                    Submit
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Retry Button */}
      {onRetry && (
        <div className="pt-2 flex justify-end">
          <button
            onClick={onRetry}
            className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold rounded-lg border border-slate-700 transition flex items-center space-x-1.5"
          >
            <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
            </svg>
            <span>Re-evaluate Ambiguity</span>
          </button>
        </div>
      )}
    </div>
  );
};
