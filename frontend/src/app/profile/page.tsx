'use client';

import React, { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { useAuth } from '@/components/AuthContext';

export default function ProfilePage() {
  const { user, isAuthenticated, isLoading, logout } = useAuth();
  const router = useRouter();

  // Enforce page-level authentication checks
  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      router.push('/login');
    }
  }, [isAuthenticated, isLoading, router]);

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-zinc-950 text-zinc-400">
        <div className="flex flex-col items-center gap-4">
          <span className="relative flex h-8 w-8">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-teal-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-8 w-8 bg-teal-500" />
          </span>
          <p className="text-sm font-medium tracking-wide">Loading profile details...</p>
        </div>
      </div>
    );
  }

  if (!user) return null;

  return (
    <div className="relative flex min-h-screen flex-col bg-zinc-950 text-zinc-100">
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
      <main className="flex-1 max-w-3xl w-full mx-auto px-4 py-12 sm:px-6 lg:px-8 space-y-8">
        <div className="flex items-center gap-2">
          <Link href="/dashboard" className="text-sm font-semibold text-teal-400 hover:underline">
            ← Back to Dashboard
          </Link>
        </div>

        <div className="text-left space-y-2">
          <h1 className="text-3xl font-extrabold text-zinc-100">User Profile</h1>
          <p className="text-sm text-zinc-400">
            Cryptographic identity and session variables assigned in Phase 2
          </p>
        </div>

        {/* Profile Card */}
        <div className="rounded-3xl border border-zinc-800 bg-zinc-900/30 p-8 backdrop-blur-xl space-y-6 shadow-2xl">
          <div className="flex items-center justify-between border-b border-zinc-800/85 pb-4">
            <div>
              <h2 className="text-xl font-semibold text-zinc-200">{user.username}</h2>
              <p className="text-xs text-zinc-500 font-mono mt-0.5">UUID: {user.id}</p>
            </div>
            <span className="px-3 py-1 text-xs font-bold rounded-xl bg-teal-500/10 border border-teal-500/20 text-teal-400 uppercase">
              {user.role}
            </span>
          </div>

          <div className="grid gap-6 sm:grid-cols-2 text-left">
            <div>
              <span className="block text-xs font-bold text-zinc-500 uppercase tracking-wider">Email Address</span>
              <span className="text-sm font-medium text-zinc-300 mt-1 block">{user.email}</span>
            </div>
            
            <div>
              <span className="block text-xs font-bold text-zinc-500 uppercase tracking-wider">Account Active</span>
              <span className="text-sm font-medium text-emerald-400 mt-1 block flex items-center gap-1.5">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                Active
              </span>
            </div>

            <div>
              <span className="block text-xs font-bold text-zinc-500 uppercase tracking-wider">Joined Date</span>
              <span className="text-sm font-medium text-zinc-300 mt-1 block font-mono">
                {new Date(user.created_at).toLocaleString()}
              </span>
            </div>

            <div>
              <span className="block text-xs font-bold text-zinc-500 uppercase tracking-wider">Last Profile Update</span>
              <span className="text-sm font-medium text-zinc-300 mt-1 block font-mono">
                {new Date(user.updated_at).toLocaleString()}
              </span>
            </div>

            {user.last_login && (
              <div className="sm:col-span-2">
                <span className="block text-xs font-bold text-zinc-500 uppercase tracking-wider">Last Login Session</span>
                <span className="text-sm font-medium text-zinc-300 mt-1 block font-mono">
                  {new Date(user.last_login).toLocaleString()}
                </span>
              </div>
            )}
          </div>
        </div>

        {/* Security Notice */}
        <div className="p-6 rounded-2xl border border-zinc-800/80 bg-zinc-900/10 text-left space-y-2">
          <h4 className="text-sm font-bold text-zinc-300">Identity Security Auditing</h4>
          <p className="text-xs text-zinc-500 leading-relaxed">
            All user registration entries are checked for uniqueness. Passwords are encrypted using Argon2 hashing before persisting in the database. Active tokens can be explicitly revoked at any time by executing a Sign Out command.
          </p>
        </div>
      </main>
    </div>
  );
}
