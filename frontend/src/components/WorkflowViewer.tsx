'use client';

import React, { useState } from 'react';
import { DecisionResultResponse } from '../services/decision';

interface WorkflowViewerProps {
  isOpen: boolean;
  onClose: () => void;
  result: DecisionResultResponse | null;
  onRunWorkflow?: () => void;
  isLoading?: boolean;
}

export const WorkflowViewer: React.FC<WorkflowViewerProps> = ({
  isOpen,
  onClose,
  result,
  onRunWorkflow,
  isLoading
}) => {
  const [developerMode, setDeveloperMode] = useState(false);

  if (!isOpen) return null;

  const getDecisionBadge = (decision: string) => {
    switch (decision) {
      case 'DIRECT_RESPONSE':
        return <span className="px-3 py-1 text-xs font-bold rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">DIRECT RESPONSE</span>;
      case 'RUN_RETRIEVAL':
        return <span className="px-3 py-1 text-xs font-bold rounded-full bg-blue-500/10 text-blue-400 border border-blue-500/20">RUN RETRIEVAL</span>;
      case 'RUN_REASONING':
        return <span className="px-3 py-1 text-xs font-bold rounded-full bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">RUN REASONING</span>;
      case 'RUN_IMAGE_ANALYSIS':
        return <span className="px-3 py-1 text-xs font-bold rounded-full bg-purple-500/10 text-purple-400 border border-purple-500/20">RUN IMAGE ANALYSIS</span>;
      case 'ASK_CLARIFICATION':
        return <span className="px-3 py-1 text-xs font-bold rounded-full bg-amber-500/10 text-amber-400 border border-amber-500/20">ASK CLARIFICATION</span>;
      case 'BLOCK_RESPONSE':
        return <span className="px-3 py-1 text-xs font-bold rounded-full bg-rose-500/10 text-rose-400 border border-rose-500/20">BLOCK RESPONSE</span>;
      default:
        return <span className="px-3 py-1 text-xs font-bold rounded-full bg-slate-800 text-slate-400">{decision}</span>;
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 backdrop-blur-sm p-4">
      <div className="bg-slate-900 border border-slate-800 rounded-2xl w-full max-w-4xl max-h-[85vh] flex flex-col shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-800 flex items-center justify-between bg-slate-950/40">
          <div className="flex items-center space-x-3">
            <svg className="w-5 h-5 text-indigo-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
            </svg>
            <h2 className="text-base font-bold text-slate-100 font-sans">Intelligent Workflow orchestrator</h2>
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
            <button onClick={onClose} className="text-slate-400 hover:text-slate-200 transition">✕</button>
          </div>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {result ? (
            <>
              {/* Decision and Timeline Overview */}
              <div className="bg-slate-950/60 border border-slate-800 rounded-xl p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Workflow Decision</span>
                  {getDecisionBadge(result.decision)}
                </div>

                {/* Pipeline Timeline Graph */}
                <div className="space-y-2">
                  <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider block">Planned Pipeline</span>
                  <div className="flex items-center flex-wrap gap-2 py-2">
                    {result.pipeline.map((step, idx) => (
                      <React.Fragment key={idx}>
                        <div className="px-3 py-1.5 bg-slate-800 border border-slate-700 rounded-lg text-xs font-mono text-indigo-300">
                          {step}
                        </div>
                        {idx < result.pipeline.length - 1 && (
                          <span className="text-slate-600 font-bold">→</span>
                        )}
                      </React.Fragment>
                    ))}
                  </div>
                </div>

                {/* Performance Timing Metrics */}
                <div className="grid grid-cols-3 gap-4 pt-2 border-t border-slate-800/60 text-center">
                  <div className="p-3 bg-slate-900/40 rounded-lg border border-slate-800/40">
                    <span className="text-[10px] text-slate-400 block uppercase font-semibold">Total Duration</span>
                    <span className="text-lg font-bold text-slate-200 font-mono">{result.timing.total_duration_ms} ms</span>
                  </div>
                  <div className="p-3 bg-slate-900/40 rounded-lg border border-slate-800/40">
                    <span className="text-[10px] text-slate-400 block uppercase font-semibold">DB Latency</span>
                    <span className="text-lg font-bold text-slate-200 font-mono">{result.timing.db_latency_ms} ms</span>
                  </div>
                  <div className="p-3 bg-slate-900/40 rounded-lg border border-slate-800/40">
                    <span className="text-[10px] text-slate-400 block uppercase font-semibold">Model Latency</span>
                    <span className="text-lg font-bold text-slate-200 font-mono">{result.timing.model_latency_ms} ms</span>
                  </div>
                </div>
              </div>

              {/* Developer Mode Raw JSON */}
              {developerMode && (
                <div className="bg-slate-950 p-4 rounded-xl border border-slate-800 font-mono text-xs text-indigo-400 overflow-x-auto">
                  <span className="text-slate-400 block mb-2 font-sans font-bold">Trace Session ID: {result.trace_id}</span>
                  <pre>{JSON.stringify(result, null, 2)}</pre>
                </div>
              )}

              {/* Execution Steps Durations Table */}
              <div className="space-y-2">
                <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider">Pipeline Execution steps</h3>
                <div className="border border-slate-800 rounded-xl overflow-hidden">
                  <table className="w-full text-left text-xs font-mono">
                    <thead className="bg-slate-950 text-slate-400 border-b border-slate-800">
                      <tr>
                        <th className="px-4 py-2.5">Step Name</th>
                        <th className="px-4 py-2.5">Status</th>
                        <th className="px-4 py-2.5 text-right">Duration (ms)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800 bg-slate-900/20">
                      {result.steps.map((step, idx) => (
                        <tr key={idx} className="hover:bg-slate-800/20">
                          <td className="px-4 py-2.5 text-slate-200">{step.step_name}</td>
                          <td className="px-4 py-2.5">
                            <span className={`px-2 py-0.5 rounded text-[10px] uppercase font-bold ${
                              step.status === 'completed' ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' : 'bg-rose-500/10 text-rose-400'
                            }`}>
                              {step.status}
                            </span>
                          </td>
                          <td className="px-4 py-2.5 text-right text-slate-300">{step.duration_ms} ms</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Decision Audit Log Rules */}
              {result.logs && result.logs.length > 0 && (
                <div className="space-y-2">
                  <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider">Decision Logic Audit Logs</h3>
                  <div className="space-y-2">
                    {result.logs.map((log, idx) => (
                      <div key={idx} className="p-3 bg-slate-950/60 border border-slate-800 rounded-xl text-xs font-mono flex items-start space-x-2">
                        <span className="text-indigo-400 font-bold">[RULE]</span>
                        <div className="flex-1">
                          <span className="text-slate-400 font-semibold block">{log.rule_triggered}</span>
                          <span className="text-slate-300">{log.log_message}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          ) : (
            <div className="py-12 text-center text-slate-400 text-sm">
              No active execution session trace. Click "Run Workflow Planner" to execute decision routing.
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-4 border-t border-slate-800 bg-slate-950/40 flex justify-between items-center">
          {onRunWorkflow && (
            <button
              onClick={onRunWorkflow}
              disabled={isLoading}
              className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-white font-semibold text-xs rounded-xl transition flex items-center space-x-1.5"
            >
              <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z" />
              </svg>
              <span>{isLoading ? 'Planning...' : 'Run Workflow Planner'}</span>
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
