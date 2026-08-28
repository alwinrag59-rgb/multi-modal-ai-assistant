'use client';

import React, { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { useAuth } from '@/components/AuthContext';
import { useTheme, Theme } from '@/hooks/useTheme';
import { conversationApi } from '@/services/conversation';

export default function SettingsPage() {
  const { user, isAuthenticated, isLoading, logout } = useAuth();
  const { theme, setTheme } = useTheme();
  const router = useRouter();

  const [devMode, setDevMode] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [successMsg, setSuccessMsg] = useState('');

  // Enforce page-level authentication checks
  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      router.push('/login');
    }
  }, [isAuthenticated, isLoading, router]);

  useEffect(() => {
    if (typeof window !== 'undefined') {
      const storedDevMode = localStorage.getItem('developerMode') === 'true';
      setDevMode(storedDevMode);
    }
  }, []);

  const handleDevModeChange = (enabled: boolean) => {
    setDevMode(enabled);
    localStorage.setItem('developerMode', enabled ? 'true' : 'false');
    setSuccessMsg('Developer Mode configuration updated.');
    setTimeout(() => setSuccessMsg(''), 3000);
  };

  const handleClearHistory = async () => {
    if (!window.confirm('Are you sure you want to clear all conversation history? This action is permanent.')) return;
    try {
      setClearing(true);
      const list = await conversationApi.listConversations();
      for (const conv of list) {
        await conversationApi.deleteConversation(conv.id);
      }
      setSuccessMsg('All conversation history successfully cleared.');
      setTimeout(() => setSuccessMsg(''), 3000);
    } catch (err) {
      console.error('Failed to clear conversations:', err);
    } finally {
      setClearing(false);
    }
  };

  const handleExportHistory = async () => {
    try {
      const list = await conversationApi.listConversations();
      const exportData = [];
      for (const conv of list) {
        const details = await conversationApi.getConversationDetails(conv.id);
        exportData.push(details);
      }
      const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(exportData, null, 2));
      const downloadAnchor = document.createElement('a');
      downloadAnchor.setAttribute("href", dataStr);
      downloadAnchor.setAttribute("download", `conversation_history_export_${Date.now()}.json`);
      document.body.appendChild(downloadAnchor);
      downloadAnchor.click();
      downloadAnchor.remove();
      setSuccessMsg('Conversation history successfully exported.');
      setTimeout(() => setSuccessMsg(''), 3000);
    } catch (err) {
      console.error('Failed to export history:', err);
    }
  };

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-zinc-950 text-zinc-400">
        <div className="flex flex-col items-center gap-4">
          <span className="relative flex h-8 w-8">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-teal-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-8 w-8 bg-teal-500" />
          </span>
          <p className="text-sm font-medium tracking-wide">Loading settings...</p>
        </div>
      </div>
    );
  }

  if (!user) return null;

  return (
    <div className="relative flex min-h-screen flex-col bg-zinc-950 text-zinc-100 font-sans">
      {/* Glow backgrounds */}
      <div className="absolute top-0 right-0 -z-10 h-[500px] w-[500px] bg-teal-500/5 blur-[120px]" />
      <div className="absolute bottom-0 left-0 -z-10 h-[500px] w-[500px] bg-violet-600/5 blur-[120px]" />

      {/* Navbar */}
      <nav className="border-b border-zinc-800/80 bg-zinc-950/80 backdrop-blur-md sticky top-0 z-50 px-4 py-4 sm:px-6 lg:px-8">
        <div className="max-w-7xl mx-auto flex items-center justify-between">
          <Link href="/dashboard" className="text-xl font-bold tracking-tight bg-gradient-to-r from-zinc-100 to-teal-300 bg-clip-text text-transparent">
            Multi-Modal AI Assistant
          </Link>
          <div className="flex items-center gap-4">
            <Link href="/dashboard" className="text-sm font-medium text-zinc-400 hover:text-teal-300 transition">
              Dashboard
            </Link>
            <button
              onClick={logout}
              className="text-xs font-bold px-4 py-2 rounded-xl border border-zinc-800 bg-zinc-900/60 hover:bg-zinc-800 hover:text-rose-400 transition"
            >
              Sign Out
            </button>
          </div>
        </div>
      </nav>

      {/* Main Container */}
      <main className="flex-1 max-w-3xl w-full mx-auto px-4 py-12 sm:px-6 lg:px-8 space-y-8 text-left">
        <div className="flex items-center gap-2">
          <Link href="/dashboard" className="text-sm font-semibold text-teal-400 hover:underline">
            ← Back to Dashboard
          </Link>
        </div>

        <div className="space-y-2">
          <h1 className="text-3xl font-extrabold text-zinc-100">Application Settings</h1>
          <p className="text-sm text-zinc-400">
            Configure layout theme settings, developer trace inspector, and data history actions.
          </p>
        </div>

        {successMsg && (
          <div className="p-4 bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-xs rounded-xl font-semibold">
            ✓ {successMsg}
          </div>
        )}

        {/* Profile Details Card */}
        <div className="rounded-3xl border border-zinc-800 bg-zinc-900/30 p-8 backdrop-blur-xl space-y-6 shadow-2xl">
          <h2 className="text-lg font-bold text-zinc-200 border-b border-zinc-800/80 pb-2">Profile Information</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <span className="block text-xs font-bold text-zinc-500 uppercase tracking-wider">Username</span>
              <span className="text-sm text-zinc-300 font-semibold">{user.username}</span>
            </div>
            <div>
              <span className="block text-xs font-bold text-zinc-500 uppercase tracking-wider">Role</span>
              <span className="text-sm text-zinc-300 font-semibold uppercase">{user.role}</span>
            </div>
            <div>
              <span className="block text-xs font-bold text-zinc-500 uppercase tracking-wider">Email</span>
              <span className="text-sm text-zinc-300 font-semibold">{user.email}</span>
            </div>
          </div>
        </div>

        {/* Theme Settings Card */}
        <div className="rounded-3xl border border-zinc-800 bg-zinc-900/30 p-8 backdrop-blur-xl space-y-6 shadow-2xl">
          <h2 className="text-lg font-bold text-zinc-200 border-b border-zinc-800/80 pb-2">Appearance Theme</h2>
          <div className="flex gap-4">
            {(['light', 'dark', 'system'] as Theme[]).map((t) => (
              <button
                key={t}
                onClick={() => setTheme(t)}
                className={`px-4 py-2 rounded-xl border text-xs font-semibold uppercase transition ${
                  theme === t
                    ? 'bg-blue-600 border-blue-500 text-white shadow-md'
                    : 'bg-zinc-900 border-zinc-800 hover:border-zinc-700 text-zinc-400'
                }`}
              >
                {t}
              </button>
            ))}
          </div>
        </div>

        {/* Developer Mode Card */}
        <div className="rounded-3xl border border-zinc-800 bg-zinc-900/30 p-8 backdrop-blur-xl space-y-6 shadow-2xl">
          <h2 className="text-lg font-bold text-zinc-200 border-b border-zinc-800/80 pb-2">Developer Options</h2>
          <label className="flex items-center space-x-3 cursor-pointer">
            <input
              type="checkbox"
              checked={devMode}
              onChange={(e) => handleDevModeChange(e.target.checked)}
              className="rounded border-zinc-800 bg-zinc-950 text-blue-500 focus:ring-0 w-4 h-4"
            />
            <span className="text-sm text-zinc-300 font-semibold">Enable Developer Trace Inspector Panels</span>
          </label>
          <p className="text-xs text-zinc-500">
            Expose raw execution graphs, reasoning routes, and latency summaries during chat validation.
          </p>
        </div>

        {/* Data Management Card */}
        <div className="rounded-3xl border border-zinc-800 bg-zinc-900/30 p-8 backdrop-blur-xl space-y-6 shadow-2xl">
          <h2 className="text-lg font-bold text-zinc-200 border-b border-zinc-800/80 pb-2">Data Management</h2>
          <div className="flex flex-wrap gap-4">
            <button
              onClick={handleExportHistory}
              className="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold rounded-xl transition"
            >
              Export Conversation History
            </button>
            <button
              onClick={handleClearHistory}
              disabled={clearing}
              className="px-4 py-2 bg-rose-600 hover:bg-rose-500 disabled:opacity-50 text-white text-xs font-bold rounded-xl transition"
            >
              {clearing ? 'Clearing...' : 'Clear All Conversation History'}
            </button>
          </div>
        </div>
      </main>
    </div>
  );
}
