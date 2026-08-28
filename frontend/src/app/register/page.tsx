'use client';

import React, { useState } from 'react';
import Link from 'next/link';
import { useAuth } from '@/components/AuthContext';

export default function RegisterPage() {
  const { register } = useAuth();
  const [email, setEmail] = useState('');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Password criteria indicators
  const hasMinLength = password.length >= 8;
  const hasUppercase = /[A-Z]/.test(password);
  const hasLowercase = /[a-z]/.test(password);
  const hasDigit = /\d/.test(password);
  const hasSpecial = /[!@#$%^&*(),.?":{}|<>]/.test(password);

  const calculateStrength = () => {
    let score = 0;
    if (hasMinLength) score++;
    if (hasUppercase) score++;
    if (hasLowercase) score++;
    if (hasDigit) score++;
    if (hasSpecial) score++;
    return score;
  };

  const strengthScore = calculateStrength();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg('');

    if (!email.trim() || !username.trim() || !password || !confirmPassword) {
      setErrorMsg('Please fill in all fields.');
      return;
    }

    if (username.length < 3) {
      setErrorMsg('Username must be at least 3 characters.');
      return;
    }

    if (password !== confirmPassword) {
      setErrorMsg('Passwords do not match.');
      return;
    }

    if (strengthScore < 5) {
      setErrorMsg('Please ensure your password satisfies all security criteria.');
      return;
    }

    setIsSubmitting(true);
    try {
      await register(email, username, password);
    } catch (err: any) {
      setErrorMsg(
        err.response?.data?.message || 
        'Registration failed. Username or email may already be registered.'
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
            Create Account
          </h1>
          <p className="text-sm text-zinc-400">
            Establish your credentials to connect with Phase 2 Auth
          </p>
        </div>

        <div className="relative group rounded-3xl border border-zinc-800 bg-zinc-900/30 p-8 backdrop-blur-xl transition-all duration-300 shadow-2xl">
          <form onSubmit={handleSubmit} className="space-y-5">
            {errorMsg && (
              <div className="p-4 rounded-xl border border-rose-500/20 bg-rose-500/5 text-sm font-medium text-rose-400">
                {errorMsg}
              </div>
            )}

            <div className="space-y-1.5 text-left">
              <label htmlFor="email" className="block text-xs font-semibold text-zinc-400 uppercase tracking-wider">
                Email Address
              </label>
              <input
                id="email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-xl border border-zinc-800 bg-zinc-950/60 px-4 py-3 text-sm text-zinc-200 outline-none transition focus:border-teal-500/50 focus:ring-1 focus:ring-teal-500/30"
                placeholder="you@example.com"
              />
            </div>

            <div className="space-y-1.5 text-left">
              <label htmlFor="username" className="block text-xs font-semibold text-zinc-400 uppercase tracking-wider">
                Username
              </label>
              <input
                id="username"
                type="text"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                className="w-full rounded-xl border border-zinc-800 bg-zinc-950/60 px-4 py-3 text-sm text-zinc-200 outline-none transition focus:border-teal-500/50 focus:ring-1 focus:ring-teal-500/30"
                placeholder="alphanumeric"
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
              
              {/* Dynamic strength bars */}
              {password.length > 0 && (
                <div className="space-y-2 mt-2 pt-2 border-t border-zinc-800/50">
                  <div className="flex gap-1.5 h-1">
                    {[1, 2, 3, 4, 5].map((level) => (
                      <div
                        key={level}
                        className={`flex-1 rounded-full transition-all duration-300 ${
                          strengthScore >= level
                            ? strengthScore === 5
                              ? 'bg-emerald-500'
                              : 'bg-amber-500'
                            : 'bg-zinc-800'
                        }`}
                      />
                    ))}
                  </div>
                  
                  {/* Criteria list */}
                  <div className="grid grid-cols-2 gap-x-2 gap-y-1 text-[10px] text-zinc-500 mt-2 font-mono">
                    <div className={hasMinLength ? 'text-emerald-400' : ''}>✓ Min 8 Characters</div>
                    <div className={hasUppercase ? 'text-emerald-400' : ''}>✓ Uppercase Letter</div>
                    <div className={hasLowercase ? 'text-emerald-400' : ''}>✓ Lowercase Letter</div>
                    <div className={hasDigit ? 'text-emerald-400' : ''}>✓ Numerical Digit</div>
                    <div className={hasSpecial ? 'text-emerald-400' : 'col-span-2'}>✓ Special Character</div>
                  </div>
                </div>
              )}
            </div>

            <div className="space-y-1.5 text-left">
              <label htmlFor="confirmPassword" className="block text-xs font-semibold text-zinc-400 uppercase tracking-wider">
                Confirm Password
              </label>
              <input
                id="confirmPassword"
                type="password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                className="w-full rounded-xl border border-zinc-800 bg-zinc-950/60 px-4 py-3 text-sm text-zinc-200 outline-none transition focus:border-teal-500/50 focus:ring-1 focus:ring-teal-500/30"
                placeholder="••••••••"
              />
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="w-full rounded-xl bg-gradient-to-r from-teal-500 to-teal-600 px-4 py-3.5 text-sm font-semibold text-zinc-950 transition hover:from-teal-400 hover:to-teal-500 focus:outline-none focus:ring-2 focus:ring-teal-500/50 disabled:opacity-50"
            >
              {isSubmitting ? 'Creating account...' : 'Create Account'}
            </button>
          </form>

          <div className="mt-5 text-center text-sm text-zinc-500 border-t border-zinc-800/80 pt-4">
            Already have an account?{' '}
            <Link href="/login" className="font-semibold text-teal-400 hover:underline">
              Log In
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
