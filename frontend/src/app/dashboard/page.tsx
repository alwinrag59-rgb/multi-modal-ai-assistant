'use client';

import React, { useEffect, useState, useRef } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { useAuth } from '@/components/AuthContext';
import { Sidebar } from '@/components/Sidebar';
import { EvidenceExplorer } from '@/components/EvidenceExplorer';
import { ClarificationCard } from '@/components/ClarificationCard';
import { ValidationPanel } from '@/components/ValidationPanel';
import { WorkflowViewer } from '@/components/WorkflowViewer';
import { MessageBubble } from '@/components/MessageBubble';
import { TypingIndicator } from '@/components/TypingIndicator';
import { ImageDropzone } from '@/components/ImageDropzone';
import { conversationApi, SlidingContextWindow, Message } from '@/services/conversation';
import { ambiguityApi, AmbiguityResultResponse } from '@/services/ambiguity';
import { validationApi, ValidationResultResponse } from '@/services/validation';
import { decisionApi, DecisionResultResponse } from '@/services/decision';
import { UploadedFileResponse } from '@/services/upload';

export default function DashboardPage() {
  const { user, isAuthenticated, isLoading, logout } = useAuth();
  const router = useRouter();

  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [contextWindow, setContextWindow] = useState<SlidingContextWindow | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputContent, setInputContent] = useState('');
  const [selectedRole, setSelectedRole] = useState<'user' | 'assistant' | 'system' | 'tool'>('user');
  const [isSending, setIsSending] = useState(false);
  const [isEvidenceExplorerOpen, setIsEvidenceExplorerOpen] = useState(false);
  const [ambiguityResult, setAmbiguityResult] = useState<AmbiguityResultResponse | null>(null);
  const [isAnalyzingAmbiguity, setIsAnalyzingAmbiguity] = useState(false);
  const [validationResult, setValidationResult] = useState<ValidationResultResponse | null>(null);
  const [isValidationPanelOpen, setIsValidationPanelOpen] = useState(false);
  const [isValidatingResponse, setIsValidatingResponse] = useState(false);
  const [decisionResult, setDecisionResult] = useState<DecisionResultResponse | null>(null);
  const [isWorkflowViewerOpen, setIsWorkflowViewerOpen] = useState(false);
  const [isPlanningWorkflow, setIsPlanningWorkflow] = useState(false);

  // Multi-modal image attachments state
  const [uploadedImages, setUploadedImages] = useState<UploadedFileResponse[]>([]);
  const [imageUploadIds, setImageUploadIds] = useState<string[]>([]);
  const [devModeEnabled, setDevModeEnabled] = useState(false);
  const [visualAnalysisData, setVisualAnalysisData] = useState<any[]>([]);

  const fetchVisualAnalysisData = async () => {
    const imageRefs: string[] = [];
    messages.forEach((msg) => {
      if (msg.image_references) {
        msg.image_references.forEach((ref) => {
          if (!imageRefs.includes(ref.upload_id)) {
            imageRefs.push(ref.upload_id);
          }
        });
      }
    });

    if (imageRefs.length === 0) {
      setVisualAnalysisData([]);
      return;
    }

    try {
      const results = await Promise.all(
        imageRefs.map(async (id) => {
          try {
            const { getImageAnalysis } = await import('@/services/upload');
            const data = await getImageAnalysis(id);
            return {
              upload_id: id,
              caption: data.caption || 'No scene description available.',
              quality_score: data.quality_score || 1.0,
              detected_objects: data.objects || [],
              ocr_text: data.ocr_text || 'No text extracted.'
            };
          } catch (err) {
            console.error(`Failed to fetch analysis for ${id}:`, err);
            return {
              upload_id: id,
              caption: 'Scene analysis unavailable.',
              quality_score: 1.0,
              detected_objects: [],
              ocr_text: 'Failed to retrieve analysis.'
            };
          }
        })
      );
      setVisualAnalysisData(results);
    } catch (err) {
      console.error('Failed to fetch visual analysis list:', err);
    }
  };

  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Enforce page-level authentication checks
  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      router.push('/login');
    }
  }, [isAuthenticated, isLoading, router]);

  useEffect(() => {
    if (typeof window !== 'undefined') {
      setDevModeEnabled(localStorage.getItem('developerMode') === 'true');
    }
  }, []);

  // Auto-scroll to bottom of chat
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isSending]);

  // Automatically fetch visual analysis data when messages update to keep Evidence Explorer synced
  useEffect(() => {
    fetchVisualAnalysisData();
  }, [messages]);

  const loadConversationData = async (convId: string) => {
    try {
      setActiveConversationId(convId);
      const data = await conversationApi.getConversationDetails(convId);
      setContextWindow(data);
      setMessages(data.recent_messages || []);
    } catch (err) {
      console.error('Failed to load conversation details:', err);
    }
  };

  const handleNewConversation = async () => {
    try {
      const newConv = await conversationApi.createConversation('New Conversation');
      loadConversationData(newConv.id);
    } catch (err) {
      console.error('Failed to create new conversation:', err);
    }
  };

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if ((!inputContent.trim() && imageUploadIds.length === 0) || !activeConversationId || isSending) return;

    const userQuery = inputContent.trim();
    const currentImageIds = [...imageUploadIds];
    const currentImages = [...uploadedImages];

    try {
      setIsSending(true);
      // 1. Post the user message
      const newMsg = await conversationApi.postMessage(
        activeConversationId,
        selectedRole,
        userQuery,
        currentImageIds
      );

      setMessages((prev) => [...prev, newMsg]);
      setInputContent('');
      setUploadedImages([]);
      setImageUploadIds([]);

      // 2. If message role is 'user', automatically execute the multi-modal pipeline and generate the assistant's reply
      if (selectedRole === 'user') {
        const decisionRes = await decisionApi.executeWorkflow(userQuery, activeConversationId, currentImageIds);
        setDecisionResult(decisionRes);

        // Compile diagnostic metadata to store in the message metadata_json
        const metadata = {
          confidence: decisionRes.confidence,
          evidence_summary: decisionRes.evidence_summary,
          follow_up_question: decisionRes.follow_up_question,
          pipeline: decisionRes.pipeline,
          steps: decisionRes.steps,
          logs: decisionRes.logs,
          timing: decisionRes.timing,
          validation: decisionRes.validation,
          object_confidence: decisionRes.object_confidence,
          species_confidence: decisionRes.species_confidence,
          visual_quality_confidence: decisionRes.visual_quality_confidence,
          evidence_confidence: decisionRes.evidence_confidence,
          overall_answer_confidence: decisionRes.overall_answer_confidence,
          final_response: decisionRes.final_response,
          developer_diagnostics: decisionRes.developer_diagnostics
        };

        // Post the assistant message response to the backend database with metadata
        const assistantMsg = await conversationApi.postMessage(
          activeConversationId,
          'assistant',
          decisionRes.final_answer || 'No response generated.',
          [],
          metadata
        );
        setMessages((prev) => [...prev, assistantMsg]);
      }

      // Refresh context window summary & total message count
      const updatedDetails = await conversationApi.getConversationDetails(activeConversationId);
      setContextWindow(updatedDetails);
      
      // Fetch visual analysis data to update Evidence Explorer and other views
      await fetchVisualAnalysisData();
    } catch (err) {
      console.error('Failed to post message or run pipeline:', err);
    } finally {
      setIsSending(false);
    }
  };

  const handleAnalyzeAmbiguity = async () => {
    if (!messages.length && !inputContent.trim()) return;
    const queryText = inputContent.trim() || messages[messages.length - 1]?.content || 'Query evaluation';
    try {
      setIsAnalyzingAmbiguity(true);
      const res = await ambiguityApi.analyzeAmbiguity(queryText, undefined, activeConversationId || undefined);
      setAmbiguityResult(res);
    } catch (err) {
      console.error('Ambiguity analysis error:', err);
    } finally {
      setIsAnalyzingAmbiguity(false);
    }
  };

  const handleExecuteWorkflow = async () => {
    if (!messages.length && !inputContent.trim()) return;
    const queryText = inputContent.trim() || messages[messages.length - 1]?.content || 'Query evaluation';
    try {
      setIsPlanningWorkflow(true);
      const res = await decisionApi.executeWorkflow(queryText, activeConversationId || undefined);
      setDecisionResult(res);
      setIsWorkflowViewerOpen(true);
    } catch (err) {
      console.error('Workflow planning error:', err);
    } finally {
      setIsPlanningWorkflow(false);
    }
  };

  const handleValidateResponse = async () => {
    if (!messages.length && !inputContent.trim()) return;
    const queryText = inputContent.trim() || messages[messages.length - 1]?.content || 'Query evaluation';
    try {
      setIsValidatingResponse(true);
      const res = await validationApi.validateResponse(queryText, undefined, undefined, activeConversationId || undefined);
      setValidationResult(res);
      setIsValidationPanelOpen(true);
    } catch (err) {
      console.error('Validation pipeline error:', err);
    } finally {
      setIsValidatingResponse(false);
    }
  };

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-950 text-slate-400">
        <div className="flex flex-col items-center gap-4">
          <span className="relative flex h-8 w-8">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-blue-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-8 w-8 bg-blue-500" />
          </span>
          <p className="text-sm font-medium tracking-wide">Loading workspace...</p>
        </div>
      </div>
    );
  }

  if (!user) return null;

  // Compiled visual analysis list loaded via state

  return (
    <div className="flex h-screen bg-slate-950 text-slate-100 overflow-hidden font-sans">
      {/* Conversation Navigation Sidebar */}
      <Sidebar
        activeConversationId={activeConversationId}
        onSelectConversation={loadConversationData}
        onNewConversation={handleNewConversation}
      />

      {/* Main Workspace Area */}
      <div className="flex-1 flex flex-col h-full bg-slate-950 overflow-hidden">
        {/* Top Navigation Bar */}
        <header className="h-14 border-b border-slate-800 bg-slate-900/60 backdrop-blur-md px-6 flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <h1 className="text-sm font-semibold text-slate-200">
              {contextWindow ? contextWindow.title : 'Context Memory Workspace'}
            </h1>
            {contextWindow && (
              <span className="px-2 py-0.5 text-[10px] font-medium bg-blue-500/10 text-blue-400 border border-blue-500/20 rounded-full font-mono">
                {contextWindow.total_messages} messages
              </span>
            )}
          </div>

          <div className="flex items-center space-x-3">
            {/* Decoupled Subsystem Badges / Actions */}
            <button
              onClick={handleExecuteWorkflow}
              disabled={isPlanningWorkflow}
              className="text-[11px] font-semibold px-3 py-1.5 rounded-lg border border-indigo-500/30 bg-indigo-600/20 text-indigo-300 hover:bg-indigo-600/30 disabled:opacity-50 transition flex items-center space-x-1.5"
            >
              ⚙️ <span>{isPlanningWorkflow ? 'Planning...' : 'Run Decision Engine'}</span>
            </button>
            <button
              onClick={handleValidateResponse}
              disabled={isValidatingResponse}
              className="text-[11px] font-semibold px-3 py-1.5 rounded-lg border border-emerald-500/30 bg-emerald-600/20 text-emerald-300 hover:bg-emerald-600/30 disabled:opacity-50 transition flex items-center space-x-1.5"
            >
              ✓ <span>{isValidatingResponse ? 'Validating...' : 'Validate Response'}</span>
            </button>
            <button
              onClick={handleAnalyzeAmbiguity}
              disabled={isAnalyzingAmbiguity}
              className="text-[11px] font-semibold px-3 py-1.5 rounded-lg border border-amber-500/30 bg-amber-600/20 text-amber-300 hover:bg-amber-600/30 disabled:opacity-50 transition flex items-center space-x-1.5"
            >
              🔍 <span>{isAnalyzingAmbiguity ? 'Analyzing...' : 'Check Ambiguity'}</span>
            </button>
            <button
              onClick={() => {
                fetchVisualAnalysisData();
                setIsEvidenceExplorerOpen(true);
              }}
              className="text-[11px] font-semibold px-3 py-1.5 rounded-lg border border-blue-500/30 bg-blue-600/20 text-blue-300 hover:bg-blue-600/30 transition flex items-center space-x-1.5"
            >
              📚 <span>Evidence Explorer</span>
            </button>

            <button
              onClick={() => {
                const nextVal = !devModeEnabled;
                setDevModeEnabled(nextVal);
                localStorage.setItem('developerMode', String(nextVal));
              }}
              className={`text-[11px] font-semibold px-3 py-1.5 rounded-lg border transition flex items-center space-x-1.5 ${
                devModeEnabled
                  ? 'border-rose-500/50 bg-rose-600/20 text-rose-300 hover:bg-rose-600/30'
                  : 'border-slate-700 hover:border-slate-600 bg-slate-900 text-slate-400'
              }`}
            >
              🛠️ <span>{devModeEnabled ? 'Developer Mode: ON' : 'Developer Mode: OFF'}</span>
            </button>
            
            {/* Divider */}
            <div className="h-6 w-px bg-slate-800" />

            <Link href="/settings" className="p-1.5 text-slate-400 hover:text-slate-200 hover:bg-slate-800 rounded-lg transition" title="Application Settings">
              ⚙️
            </Link>
          </div>
        </header>

        {/* Workspace Body */}
        {activeConversationId ? (
          <div className="flex-1 flex flex-col overflow-hidden">
            {/* Memory Summary Banner */}
            {contextWindow?.active_summary && (
              <div className="bg-blue-950/40 border-b border-blue-800/40 px-6 py-2.5 flex items-start space-x-3 text-xs text-blue-200">
                <svg className="w-4 h-4 text-blue-400 mt-0.5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                </svg>
                <div className="text-left">
                  <span className="font-semibold text-blue-300 uppercase tracking-wider text-[9px] block">Long-Term Memory Summary</span>
                  <p className="line-clamp-2 leading-relaxed">{contextWindow.active_summary}</p>
                </div>
              </div>
            )}

            {/* Chat Message History */}
            <div className="flex-1 overflow-y-auto p-6 space-y-5">
              {messages.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-full text-slate-500 text-xs space-y-2">
                  <svg className="w-12 h-12 text-slate-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
                  </svg>
                  <p>No messages in this conversation yet. Send a message to build memory history.</p>
                </div>
              ) : (
                messages.map((msg) => (
                  <MessageBubble
                    key={msg.id}
                    msg={msg}
                    developerMode={devModeEnabled}
                    onCopy={() => {}}
                  />
                ))
              )}

              {/* Typing Indicator */}
              {isSending && (
                <div className="flex justify-start">
                  <TypingIndicator />
                </div>
              )}

              {/* Ambiguity Analysis & Clarification Card */}
              {ambiguityResult && (
                <ClarificationCard
                  result={ambiguityResult}
                  onRespondClarification={(question, answer) => {
                    setInputContent(`Regarding "${question}": ${answer}`);
                  }}
                  onRetry={handleAnalyzeAmbiguity}
                />
              )}

              <div ref={messagesEndRef} />
            </div>

            {/* Input Message & Image Dropzone Form */}
            <div className="p-4 border-t border-slate-800 bg-slate-900/60 space-y-3">
              {/* Image Drag & Drop Preview Component */}
              <ImageDropzone
                onImagesChange={setImageUploadIds}
                uploadedImages={uploadedImages}
                setUploadedImages={setUploadedImages}
              />

              <form onSubmit={handleSendMessage}>
                <div className="flex items-center space-x-3">
                  {/* Role Switcher */}
                  <select
                    value={selectedRole}
                    onChange={(e) => setSelectedRole(e.target.value as any)}
                    className="bg-slate-850 border border-slate-700 text-xs text-slate-300 rounded-xl px-3 py-2.5 focus:outline-none focus:border-blue-500"
                  >
                    <option value="user">User</option>
                    <option value="assistant">Assistant</option>
                    <option value="system">System</option>
                    <option value="tool">Tool</option>
                  </select>

                  <input
                    type="text"
                    placeholder="Type a message to store in memory..."
                    value={inputContent}
                    onChange={(e) => setInputContent(e.target.value)}
                    className="flex-1 bg-slate-850 border border-slate-700 text-xs text-slate-100 placeholder-slate-400 rounded-xl px-4 py-2.5 focus:outline-none focus:border-blue-500"
                  />

                  <button
                    type="submit"
                    disabled={isSending || (!inputContent.trim() && imageUploadIds.length === 0)}
                    className="px-5 py-2.5 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-bold rounded-xl shadow transition"
                  >
                    {isSending ? 'Saving...' : 'Send'}
                  </button>
                </div>
              </form>
            </div>
          </div>
        ) : (
          <div className="flex-1 flex flex-col items-center justify-center p-8 text-center text-slate-500">
            <svg className="w-16 h-16 text-slate-700 mb-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M19 11H5m14 0a2 2 0 012 2v6a2 2 0 01-2 2H5a2 2 0 01-2-2v-6a2 2 0 012-2m14 0V9a2 2 0 00-2-2M5 11V9a2 2 0 012-2m0 0V5a2 2 0 012-2h6a2 2 0 012 2v2M7 7h10" />
            </svg>
            <h3 className="text-lg font-bold text-slate-300 mb-1">Select a Conversation</h3>
            <p className="text-xs max-w-sm mb-6">
              Choose an existing chat thread from the left sidebar or create a new conversation to begin persisting messages, summaries, and entity memory.
            </p>
            <button
              onClick={handleNewConversation}
              className="px-5 py-2.5 bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold rounded-lg shadow transition"
            >
              Start New Conversation
            </button>
          </div>
        )}
      </div>

      {/* Evidence Explorer Modal */}
      <EvidenceExplorer
        isOpen={isEvidenceExplorerOpen}
        onClose={() => setIsEvidenceExplorerOpen(false)}
        visualAnalysisData={visualAnalysisData}
      />

      {/* Response Validation Panel */}
      <ValidationPanel
        isOpen={isValidationPanelOpen}
        onClose={() => setIsValidationPanelOpen(false)}
        result={validationResult}
        onRunValidation={handleValidateResponse}
        isLoading={isValidatingResponse}
      />

      {/* Workflow Execution Viewer */}
      <WorkflowViewer
        isOpen={isWorkflowViewerOpen}
        onClose={() => setIsWorkflowViewerOpen(false)}
        result={decisionResult}
        onRunWorkflow={handleExecuteWorkflow}
        isLoading={isPlanningWorkflow}
      />
    </div>
  );
}
