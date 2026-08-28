'use client';

import React from 'react';

export const TypingIndicator: React.FC = () => {
  return (
    <div className="flex items-center space-x-2 p-3 bg-slate-800 border border-slate-700 rounded-2xl rounded-bl-none text-slate-400 text-xs w-28 shadow-sm">
      <span className="font-semibold uppercase tracking-wider font-mono text-[9px] opacity-75">AI</span>
      <div className="flex space-x-1">
        <span className="w-1.5 h-1.5 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
        <span className="w-1.5 h-1.5 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
        <span className="w-1.5 h-1.5 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
      </div>
    </div>
  );
};
