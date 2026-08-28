'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useAuth } from '@/components/AuthContext';

export default function LoginPage() {
  const { login } = useAuth();
  const [usernameOrEmail, setUsernameOrEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg('');

    if (!usernameOrEmail.trim() || !password) {
      setErrorMsg('Please enter both your credentials.');
      return;
    }

    setIsSubmitting(true);
    try {
      await login(usernameOrEmail, password);
    } catch (err: any) {
      // Return a secure generic error message to prevent user enumeration
      setErrorMsg(
        err.response?.data?.message || 
        'Incorrect username/email or password. Please try again.'
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center overflow-hidden bg-zinc-950 px-4 py-16 sm:px-6 lg:px-8">
      {/* Glow effects */}
      <div className="absolute top-1/4 left-1/2 -z-10 h-[400px] w-[600px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-teal-500/5 blur-[120px]" />
      <div className="absolute bottom-1/4 left-1/3 -z-10 h-[300px] w-[500px] rounded-full bg-violet-600/5 blur-[100px]" />

      <div className="w-full max-w-md space-y-8">
        <div className="text-center space-y-2">
          <Link href="/" className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-teal-500/20 bg-teal-500/5 text-xs font-semibold text-teal-400 tracking-wider uppercase mb-2">
            ← Home page
          </Link>
          <h1 className="text-3xl font-extrabold tracking-tight bg-gradient-to-r from-zinc-100 to-teal-300 bg-clip-text text-transparent">
            Welcome Back
          </h1>
          <p className="text-sm text-zinc-400">
            Sign in to access your Multi-Modal AI Assistant
          </p>
        </div>

        <div className="relative group rounded-3xl border border-zinc-800 bg-zinc-900/30 p-8 backdrop-blur-xl transition-all duration-300 shadow-2xl">
          <form onSubmit={handleSubmit} className="space-y-6">
            {errorMsg && (
              <div className="p-4 rounded-xl border border-rose-500/20 bg-rose-500/5 text-sm font-medium text-rose-400">
                {errorMsg}
              </div>
            )}

            <div className="space-y-1.5 text-left">
              <label htmlFor="credentials" className="block text-xs font-semibold text-zinc-400 uppercase tracking-wider">
                Username or Email
              </label>
              <input
                id="credentials"
                type="text"
                value={usernameOrEmail}
                onChange={(e) => setUsernameOrEmail(e.target.value)}
                className="w-full rounded-xl border border-zinc-800 bg-zinc-950/60 px-4 py-3 text-sm text-zinc-200 outline-none transition focus:border-teal-500/50 focus:ring-1 focus:ring-teal-500/30"
                placeholder="you@example.com or username"
              />
            </div>

            <div className="space-y-1.5 text-left">
              <label htmlFor="password" className="block text-xs font-semibold text-zinc-400 uppercase tracking-wider">
                Password
              </label>
              <input
                id="password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-xl border border-zinc-800 bg-zinc-950/60 px-4 py-3 text-sm text-zinc-200 outline-none transition focus:border-teal-500/50 focus:ring-1 focus:ring-teal-500/30"
                placeholder="••••••••"
              />
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="w-full rounded-xl bg-gradient-to-r from-teal-500 to-teal-600 px-4 py-3.5 text-sm font-semibold text-zinc-950 transition hover:from-teal-400 hover:to-teal-500 focus:outline-none focus:ring-2 focus:ring-teal-500/50 disabled:opacity-50"
            >
              {isSubmitting ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          <div className="mt-6 text-center text-sm text-zinc-500 border-t border-zinc-800/80 pt-4">
            Don't have an account?{' '}
            <Link href="/register" className="font-semibold text-teal-400 hover:underline">
              Create one
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
