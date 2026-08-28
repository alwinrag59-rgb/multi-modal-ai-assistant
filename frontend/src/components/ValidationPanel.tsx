'use client';

import React, { useState } from 'react';
import { ValidationResultResponse } from '../services/validation';

interface ValidationPanelProps {
  isOpen: boolean;
  onClose: () => void;
  result: ValidationResultResponse | null;
  onRunValidation?: () => void;
  isLoading?: boolean;
}

export const ValidationPanel: React.FC<ValidationPanelProps> = ({
  isOpen,
  onClose,
  result,
  onRunValidation,
  isLoading
}) => {
  const [developerMode, setDeveloperMode] = useState(false);

  if (!isOpen) return null;

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'VALID':
        return <span className="px-3 py-1 text-xs font-bold rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">✓ VALID (Fully Supported)</span>;
      case 'PARTIALLY_SUPPORTED':
        return <span className="px-3 py-1 text-xs font-bold rounded-full bg-amber-500/10 text-amber-400 border border-amber-500/20">⚠ PARTIALLY SUPPORTED</span>;
      case 'UNSUPPORTED':
        return <span className="px-3 py-1 text-xs font-bold rounded-full bg-rose-500/10 text-rose-400 border border-rose-500/20">✕ UNSUPPORTED CLAIMS</span>;
      case 'CONFLICTING':
        return <span className="px-3 py-1 text-xs font-bold rounded-full bg-red-500/10 text-red-400 border border-red-500/20">⚡ CONFLICTING EVIDENCE</span>;
      case 'INSUFFICIENT_EVIDENCE':
        return <span className="px-3 py-1 text-xs font-bold rounded-full bg-orange-500/10 text-orange-400 border border-orange-500/20">? INSUFFICIENT EVIDENCE</span>;
      default:
        return <span className="px-3 py-1 text-xs font-bold rounded-full bg-slate-800 text-slate-400">{status}</span>;
    }
  };

  const confidencePct = result ? Math.round(result.overall_confidence * 100) : 0;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 backdrop-blur-sm p-4">
      <div className="bg-slate-900 border border-slate-800 rounded-2xl w-full max-w-3xl max-h-[85vh] flex flex-col shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-800 flex items-center justify-between bg-slate-950/40">
          <div className="flex items-center space-x-3">
            <svg className="w-5 h-5 text-emerald-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            <h2 className="text-base font-bold text-slate-100">Response Validation Panel</h2>
          </div>

          <div className="flex items-center space-x-3">
            {/* Developer Mode Toggle */}
            <label className="flex items-center space-x-2 text-xs font-mono text-slate-400 cursor-pointer">
              <input
                type="checkbox"
                checked={developerMode}
                onChange={(e) => setDeveloperMode(e.target.checked)}
                className="rounded border-slate-700 bg-slate-800 text-blue-500 focus:ring-0"
              />
              <span>Developer Mode</span>
            </label>

            <button
              onClick={onClose}
              className="text-slate-400 hover:text-slate-200 transition"
            >
              ✕
            </button>
          </div>
        </div>

        {/* Panel Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {result ? (
            <>
              {/* Status Header & Confidence Meter */}
              <div className="bg-slate-950/60 border border-slate-800 rounded-xl p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Validation Decision Category</span>
                  {getStatusBadge(result.status)}
                </div>

                <div className="space-y-1">
                  <div className="flex justify-between text-xs text-slate-400 font-mono">
                    <span>Overall Verification Confidence</span>
                    <span className="font-bold text-slate-200">{confidencePct}%</span>
                  </div>
                  <div className="w-full bg-slate-800 h-2.5 rounded-full overflow-hidden">
                    <div
                      className={`h-full transition-all duration-500 ${
                        confidencePct >= 75 ? 'bg-emerald-500' : confidencePct >= 50 ? 'bg-amber-500' : 'bg-rose-500'
                      }`}
                      style={{ width: `${confidencePct}%` }}
                    />
                  </div>
                </div>
              </div>

              {/* Developer Mode Trace View */}
              {developerMode && (
                <div className="bg-slate-950 p-4 rounded-xl border border-slate-800 font-mono text-xs text-emerald-400 overflow-x-auto">
                  <span className="text-slate-400 block mb-2 font-sans font-bold">Trace Session ID: {result.trace_id}</span>
                  <pre>{JSON.stringify(result, null, 2)}</pre>
                </div>
              )}

              {/* Validated Claims */}
              {result.validated_claims && result.validated_claims.length > 0 && (
                <div className="space-y-2">
                  <h3 className="text-xs font-bold text-emerald-400 uppercase tracking-wider">Validated Claims ({result.validated_claims.length})</h3>
                  <div className="space-y-2">
                    {result.validated_claims.map((claim, idx) => (
                      <div key={idx} className="p-3 bg-emerald-500/5 border border-emerald-500/20 rounded-xl text-xs text-slate-200 flex items-start space-x-2">
                        <span className="text-emerald-400 font-bold">✓</span>
                        <div className="flex-1">
                          <p>{claim.claim_text}</p>
                          <span className="text-[10px] text-emerald-400/80 font-mono">Confidence: {Math.round(claim.confidence * 100)}%</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Unsupported Claims */}
              {result.unsupported_claims && result.unsupported_claims.length > 0 && (
                <div className="space-y-2">
                  <h3 className="text-xs font-bold text-rose-400 uppercase tracking-wider">Unsupported Claims ({result.unsupported_claims.length})</h3>
                  <div className="space-y-2">
                    {result.unsupported_claims.map((claim, idx) => (
                      <div key={idx} className="p-3 bg-rose-500/5 border border-rose-500/20 rounded-xl text-xs text-slate-200 flex items-start space-x-2">
                        <span className="text-rose-400 font-bold">✕</span>
                        <div className="flex-1">
                          <p>{claim.claim_text}</p>
                          <span className="text-[10px] text-rose-400/80 font-mono">Confidence: {Math.round(claim.confidence * 100)}%</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Evidence Citations */}
              {result.citations && result.citations.length > 0 && (
                <div className="space-y-2">
                  <h3 className="text-xs font-bold text-blue-400 uppercase tracking-wider">Evidence Citations ({result.citations.length})</h3>
                  <div className="space-y-2">
                    {result.citations.map((cit, idx) => (
                      <div key={idx} className="p-3 bg-slate-950/60 border border-slate-800 rounded-xl text-xs text-slate-300 font-mono flex items-center justify-between">
                        <span className="text-slate-200">{cit.citation_text}</span>
                        <span className="text-[10px] px-2 py-0.5 bg-blue-500/10 text-blue-400 border border-blue-500/20 rounded">
                          {cit.source_type}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Validation Warnings */}
              {result.warnings && result.warnings.length > 0 && (
                <div className="space-y-2">
                  <h3 className="text-xs font-bold text-amber-400 uppercase tracking-wider">Validation Warnings ({result.warnings.length})</h3>
                  <div className="space-y-2">
                    {result.warnings.map((w, idx) => (
                      <div key={idx} className="p-3 bg-amber-500/5 border border-amber-500/20 rounded-xl text-xs text-slate-200 flex items-center justify-between">
                        <span>{w.message}</span>
                        <span className="text-[10px] uppercase font-mono text-amber-400 font-bold">{w.severity}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          ) : (
            <div className="py-12 text-center text-slate-400 text-sm">
              No active validation session. Click "Run Response Validation" to evaluate evidence support.
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-4 border-t border-slate-800 bg-slate-950/40 flex justify-between items-center">
          {onRunValidation && (
            <button
              onClick={onRunValidation}
              disabled={isLoading}
              className="px-4 py-2 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white font-semibold text-xs rounded-xl transition flex items-center space-x-1.5"
            >
              <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
              <span>{isLoading ? 'Validating...' : 'Run Response Validation'}</span>
            </button>
          )}

          <button
            onClick={onClose}
            className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold rounded-xl border border-slate-700 transition"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
};
