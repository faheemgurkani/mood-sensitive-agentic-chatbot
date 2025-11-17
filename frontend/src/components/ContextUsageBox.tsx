/**
 * ContextUsageBox - Displays token usage and context metrics
 */
'use client';

import React from 'react';

interface ContextUsageBoxProps {
  inputTokens?: number;
  outputTokens?: number;
  reasoningTokens?: number;
  totalTokens?: number;
  percentage?: number;
}

const DEFAULT_CAPACITY = 100000; // Approximate context window tokens

export default function ContextUsageBox({
  inputTokens = 0,
  outputTokens = 0,
  reasoningTokens = 0,
  totalTokens = 0,
  percentage = 0,
}: ContextUsageBoxProps) {
  const progress = Math.min(Math.max(percentage, 0), 100);
  const effectiveTotal = totalTokens || inputTokens + outputTokens + reasoningTokens;
  const computedPercentage = effectiveTotal
    ? Math.min((effectiveTotal / DEFAULT_CAPACITY) * 100, 100)
    : 0;

  const formatTokens = (value: number) => value.toLocaleString('en-US');

  return (
    <div className="bg-black/80 border border-white/10 rounded-lg p-3 space-y-2 min-w-[220px]">
      <div className="flex items-center justify-between text-xs text-white">
        <span>{(progress || computedPercentage).toFixed(1)}%</span>
        <span>{formatTokens(effectiveTotal)} tokens</span>
      </div>

      <div className="w-full h-2 bg-white/10 rounded-full overflow-hidden">
        <div
          className="h-full bg-white transition-all duration-300"
          style={{ width: `${Math.min(progress || computedPercentage, 100)}%` }}
        />
      </div>

      <div className="space-y-1 text-xs text-white">
        <div className="flex items-center justify-between">
          <span className="text-white/70 uppercase tracking-[0.08em] text-[10px]">Input</span>
          <span>{formatTokens(inputTokens)}</span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-white/70 uppercase tracking-[0.08em] text-[10px]">Output</span>
          <span>{formatTokens(outputTokens)}</span>
        </div>
        <div className="flex items-center justify-between">
          <span className="text-white/70 uppercase tracking-[0.08em] text-[10px]">Reasoning</span>
          <span>{formatTokens(reasoningTokens)}</span>
        </div>
      </div>
    </div>
  );
}

