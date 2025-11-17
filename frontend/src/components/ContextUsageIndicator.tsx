/**
 * ContextUsageIndicator - Circular progress badge for context usage
 */
'use client';

import React from 'react';

interface ContextUsageIndicatorProps {
  percentage?: number;
  onToggle?: () => void;
}

export default function ContextUsageIndicator({
  percentage = 0,
  onToggle,
}: ContextUsageIndicatorProps) {
  const progress = Math.min(Math.max(percentage || 0, 0), 100);
  const size = 48;
  const strokeWidth = 3;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (progress / 100) * circumference;

  return (
    <button
      type="button"
      onClick={onToggle}
      className="relative flex items-center justify-center transition-transform hover:scale-[1.03] focus:outline-none focus-visible:ring-2 focus-visible:ring-white/40"
      title="View context usage"
      style={{ width: size, height: size }}
    >
      <svg
        width={size}
        height={size}
        className="transform -rotate-90"
        style={{ position: 'absolute' }}
      >
        {/* Background ring */}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="rgba(255, 255, 255, 0.1)"
          strokeWidth={strokeWidth}
        />
        {/* Progress ring */}
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="rgba(255, 255, 255, 0.6)"
          strokeWidth={strokeWidth}
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          strokeLinecap="round"
          style={{ transition: 'stroke-dashoffset 0.3s ease' }}
        />
      </svg>
      <span className="relative text-xs font-semibold text-white z-10">
        {Math.round(progress)}%
      </span>
    </button>
  );
}
