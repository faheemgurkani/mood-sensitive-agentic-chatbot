/**
 * ToneIndicator - Displays detected emotion and confidence
 */
import React from 'react';
import { Smile, Frown, AlertCircle, Zap, Meh } from 'lucide-react';

interface ToneIndicatorProps {
  emotion: string;
  confidence: number;
  className?: string;
}

const emotionConfig: Record<string, { color: string; icon: React.ReactNode; label: string }> = {
  joy: { color: 'bg-yellow-100 text-yellow-700 border-yellow-300', icon: <Smile size={16} />, label: 'Joyful' },
  sadness: { color: 'bg-blue-100 text-blue-700 border-blue-300', icon: <Frown size={16} />, label: 'Sad' },
  anger: { color: 'bg-red-100 text-red-700 border-red-300', icon: <AlertCircle size={16} />, label: 'Angry' },
  fear: { color: 'bg-purple-100 text-purple-700 border-purple-300', icon: <AlertCircle size={16} />, label: 'Fearful' },
  surprise: { color: 'bg-pink-100 text-pink-700 border-pink-300', icon: <Zap size={16} />, label: 'Surprised' },
  neutral: { color: 'bg-gray-100 text-gray-700 border-gray-300', icon: <Meh size={16} />, label: 'Neutral' },
  anxiety: { color: 'bg-purple-100 text-purple-700 border-purple-300', icon: <AlertCircle size={16} />, label: 'Anxious' },
};

export default function ToneIndicator({ emotion, confidence, className = '' }: ToneIndicatorProps) {
  const config = emotionConfig[emotion] || emotionConfig.neutral;
  
  return (
    <div className={`flex items-center gap-2 px-3 py-1.5 rounded-full border text-sm ${config.color} ${className}`}>
      {config.icon}
      <span className="font-medium">{config.label}</span>
      <span className="text-xs opacity-70">
        ({Math.round(confidence * 100)}%)
      </span>
    </div>
  );
}

