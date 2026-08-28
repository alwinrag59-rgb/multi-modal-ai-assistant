'use client';

import React, { useState } from 'react';
import { EvidenceItem, retrievalApi } from '../services/retrieval';

interface EvidenceExplorerProps {
  isOpen: boolean;
  onClose: () => void;
  visualAnalysisData?: any[];
}

export const EvidenceExplorer: React.FC<EvidenceExplorerProps> = ({
  isOpen,
  onClose,
  visualAnalysisData = []
}) => {
  const [activeTab, setActiveTab] = useState<'text' | 'visual'>('text');
  const [query, setQuery] = useState('');
  const [topK, setTopK] = useState(5);
  const [sourceType, setSourceType] = useState<string>('');
  const [results, setResults] = useState<EvidenceItem[]>([]);
  const [isSearching, setIsSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;

    try {
      setIsSearching(true);
      setError(null);
      const res = await retrievalApi.searchEvidence(
        query.trim(),
        topK,
        sourceType || undefined
      );
      setResults(res.evidence || []);
    } catch (err: any) {
      console.error('Evidence search failed:', err);
      setError(err?.response?.data?.detail || 'Failed to execute evidence search');
    } finally {
      setIsSearching(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 backdrop-blur-sm p-4">
      <div className="bg-slate-900 border border-slate-800 rounded-2xl w-full max-w-4xl max-h-[90vh] flex flex-col shadow-2xl overflow-hidden font-sans">
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-800 flex items-center justify-between bg-slate-950/40">
          <div className="flex items-center space-x-2">
            <svg className="w-5 h-5 text-blue-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
            </svg>
            <h2 className="text-base font-bold text-slate-100">Knowledge Retrieval & Evidence Explorer</h2>
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-slate-200 text-sm font-semibold p-1 rounded-lg hover:bg-slate-800 transition"
          >
            ✕
          </button>
        </div>

        {/* Tab Selector */}
        <div className="flex border-b border-slate-800 bg-slate-950/20">
          <button
            onClick={() => setActiveTab('text')}
            className={`flex-1 py-3 text-center text-xs font-semibold uppercase tracking-wider transition ${
              activeTab === 'text'
                ? 'text-blue-400 border-b-2 border-blue-500 bg-blue-500/5'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            Text Evidence Search
          </button>
          <button
            onClick={() => setActiveTab('visual')}
            className={`flex-1 py-3 text-center text-xs font-semibold uppercase tracking-wider transition ${
              activeTab === 'visual'
                ? 'text-blue-400 border-b-2 border-blue-500 bg-blue-500/5'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            Visual Evidence Analyzer ({visualAnalysisData.length})
          </button>
        </div>

        {activeTab === 'text' ? (
          <>
            {/* Search Controls */}
            <form onSubmit={handleSearch} className="p-6 border-b border-slate-800 space-y-4 bg-slate-900/60 text-left">
              <div className="flex items-center space-x-3">
                <input
                  type="text"
                  placeholder="Search evidence (e.g. 'Project status', 'OCR text', 'Detected objects')..."
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  className="flex-1 bg-slate-800 border border-slate-700 text-sm text-slate-100 placeholder-slate-400 rounded-xl px-4 py-3 focus:outline-none focus:border-blue-500"
                />
                <button
                  type="submit"
                  disabled={isSearching || !query.trim()}
                  className="px-6 py-3 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white font-semibold text-sm rounded-xl transition shadow"
                >
                  {isSearching ? 'Searching...' : 'Search'}
                </button>
              </div>

              <div className="flex flex-wrap items-center justify-between text-xs text-slate-400 gap-4">
                {/* Source Type Filter */}
                <div className="flex items-center space-x-2">
                  <span className="font-semibold text-slate-300">Source Filter:</span>
                  <select
                    value={sourceType}
                    onChange={(e) => setSourceType(e.target.value)}
                    className="bg-slate-800 border border-slate-700 text-slate-200 rounded-lg px-3 py-1.5 focus:outline-none focus:border-blue-500 text-xs"
                  >
                    <option value="">All Sources</option>
                    <option value="message">Messages</option>
                    <option value="summary">Memory Summaries</option>
                    <option value="ocr">OCR Text</option>
                    <option value="caption">Image Captions</option>
                    <option value="scene">Scene Descriptions</option>
                    <option value="entity">Extracted Entities</option>
                  </select>
                </div>

                {/* Top-K Selector */}
                <div className="flex items-center space-x-2">
                  <span className="font-semibold text-slate-300">Top-K Results: {topK}</span>
                  <input
                    type="range"
                    min="1"
                    max="20"
                    value={topK}
                    onChange={(e) => setTopK(parseInt(e.target.value))}
                    className="w-24 accent-blue-500"
                  />
                </div>
              </div>
            </form>

            {/* Evidence Results Display */}
            <div className="flex-1 overflow-y-auto p-6 space-y-4 text-left">
              {error && (
                <div className="p-4 rounded-xl bg-red-950/40 border border-red-800/40 text-red-300 text-xs">
                  {error}
                </div>
              )}

              {results.length === 0 && !isSearching ? (
                <div className="text-center py-12 text-slate-500 text-sm space-y-2">
                  <svg className="w-12 h-12 text-slate-700 mx-auto" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                  </svg>
                  <p>Enter a search query to retrieve evidence chunks across indexed text and visual payload sources.</p>
                </div>
              ) : (
                results.map((ev, i) => (
                  <div
                    key={ev.chunk_id || i}
                    className="p-4 rounded-xl bg-slate-800/60 border border-slate-700/80 space-y-2 hover:border-slate-600 transition"
                  >
                    <div className="flex items-center justify-between text-xs">
                      <div className="flex items-center space-x-2">
                        <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider bg-blue-500/10 text-blue-400 border border-blue-500/20">
                          {ev.source_type}
                        </span>
                        <span className="font-semibold text-slate-200 truncate max-w-md">{ev.title}</span>
                      </div>
                      <div className="flex items-center space-x-3 text-[11px] font-mono">
                        <span className="text-slate-400" title="BGE Vector Similarity">
                          Sim: <strong className="text-emerald-400">{(ev.score * 100).toFixed(1)}%</strong>
                        </span>
                        <span className="text-slate-400" title="CrossEncoder Re-Rank Score">
                          Rerank: <strong className="text-indigo-400">{(ev.rerank_score * 100).toFixed(1)}%</strong>
                        </span>
                      </div>
                    </div>

                    <p className="text-sm text-slate-300 whitespace-pre-wrap bg-slate-950 p-3 rounded-lg border border-slate-800/80 font-mono">
                      {ev.content}
                    </p>
                  </div>
                ))
              )}
            </div>
          </>
        ) : (
          /* Visual Analysis Tab */
          <div className="flex-1 overflow-y-auto p-6 space-y-6 text-left">
            {visualAnalysisData.length === 0 ? (
              <div className="text-center py-12 text-slate-500 text-sm space-y-2">
                <svg className="w-12 h-12 text-slate-700 mx-auto" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z" />
                </svg>
                <p>No visual analysis data available for the active conversation.</p>
                <p className="text-xs text-slate-600">Upload images to trigger OCR and visual scene descriptions.</p>
              </div>
            ) : (
              visualAnalysisData.map((vis, i) => (
                <div key={i} className="bg-slate-800/40 border border-slate-700 rounded-xl p-5 space-y-4">
                  <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                    <div>
                      <h3 className="text-xs font-bold text-slate-200">Image Upload Reference</h3>
                      <span className="text-[10px] text-slate-500 font-mono">ID: {vis.upload_id}</span>
                    </div>
                    <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-purple-500/10 text-purple-400 border border-purple-500/20 uppercase">
                      Quality: {Math.round(vis.quality_score * 100)}%
                    </span>
                  </div>

                  <div className="grid gap-6 sm:grid-cols-2">
                    {/* Scene Analysis */}
                    <div className="space-y-1">
                      <span className="text-[10px] text-slate-500 uppercase tracking-wider font-semibold">Scene Description / Caption</span>
                      <p className="text-xs text-slate-300 leading-relaxed bg-slate-950 p-3 rounded-lg border border-slate-800">
                        {vis.caption || 'No scene description available.'}
                      </p>
                    </div>

                    {/* Detected Objects */}
                    <div className="space-y-1">
                      <span className="text-[10px] text-slate-500 uppercase tracking-wider font-semibold">Detected Visual Objects</span>
                      <div className="bg-slate-950 p-3 rounded-lg border border-slate-800 min-h-[4rem] flex flex-wrap gap-1.5 items-start">
                        {vis.detected_objects && vis.detected_objects.length > 0 ? (
                          vis.detected_objects.map((obj: any, idx: number) => {
                            const label = typeof obj === 'string' ? obj : (obj.label || 'object');
                            const conf = typeof obj === 'string' ? 90 : ((obj.confidence !== undefined ? obj.confidence : 0.90) * 100);
                            return (
                              <span key={idx} className="px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 text-[10px] font-semibold">
                                {label} ({conf.toFixed(0)}%)
                              </span>
                            );
                          })
                        ) : (
                          <span className="text-xs text-slate-600">No objects identified.</span>
                        )}
                      </div>
                    </div>

                    {/* OCR Text Viewer */}
                    <div className="sm:col-span-2 space-y-1">
                      <span className="text-[10px] text-slate-500 uppercase tracking-wider font-semibold">OCR Extracted Text Viewer</span>
                      <pre className="text-[11px] font-mono text-blue-300 bg-slate-950 p-3 rounded-lg border border-slate-800 overflow-x-auto leading-relaxed max-h-36">
                        {vis.ocr_text || 'No text extracted.'}
                      </pre>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {/* Footer Notice */}
        <div className="px-6 py-3 border-t border-slate-800 bg-slate-950/60 text-center text-[11px] text-slate-500">
          🔒 Strict Retrieval Isolation: Outputs evidence and citations only. Zero LLM answer generation or decision-making.
        </div>
      </div>
    </div>
  );
};
