/**
 * ChatWindow - Main chat interface (Pitch Black & White Theme)
 */
'use client';

import React, { useState, useEffect, useRef } from 'react';
import { Message as MessageType, StreamMetadata } from '@/types';
import { useChatSocket } from '@/hooks/useChatSocket';
import Message from './Message';
import MessageInput from './MessageInput';
import StatusBox from './StatusBox';
import ContextUsageBox from './ContextUsageBox';
import ContextUsageIndicator from './ContextUsageIndicator';
import ModelSelector from './ModelSelector';
import { AlertTriangle, RefreshCw, Menu, Plus } from 'lucide-react';
import axios from 'axios';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

interface ChatWindowProps {
  sessionId: string;
  userId: string;
  onShowSessions: () => void;
  onNewChat: () => void;
  showSessionManager?: boolean;
}

const CONTEXT_LIMIT_TOKENS = 100000;

const estimateTokens = (text: string) => {
  const trimmed = text.trim();
  if (!trimmed) {
    return 0;
  }
  return Math.max(Math.ceil(trimmed.length / 4), 1);
};

const calculatePercentage = (total: number) => {
  if (total <= 0) {
    return 0;
  }
  return Math.min((total / CONTEXT_LIMIT_TOKENS) * 100, 100);
};

export default function ChatWindow({ sessionId, userId, onShowSessions, onNewChat, showSessionManager = false }: ChatWindowProps) {
  const [messages, setMessages] = useState<MessageType[]>([]);
  const [currentMessage, setCurrentMessage] = useState('');
  const [currentMetadata, setCurrentMetadata] = useState<StreamMetadata | null>(null);
  const [isProcessing, setIsProcessing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sessionLimitReached, setSessionLimitReached] = useState(false);
  const [tokenUsage, setTokenUsage] = useState({
    input: 0,
    output: 0,
    reasoning: 0,
    total: 0,
    percentage: 0,
  });
  const [showContextDetails, setShowContextDetails] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const contextPopoverRef = useRef<HTMLDivElement>(null);
  const prevSessionIdRef = useRef<string>(sessionId);

  // Clear messages when sessionId changes
  useEffect(() => {
    if (prevSessionIdRef.current !== sessionId) {
      setMessages([]);
      setCurrentMessage('');
      setCurrentMetadata(null);
      setError(null);
      setTokenUsage({
        input: 0,
        output: 0,
        reasoning: 0,
        total: 0,
        percentage: 0,
      });
      prevSessionIdRef.current = sessionId;
    }
  }, [sessionId]);

  const { isConnected, isReconnecting, sendMessage } = useChatSocket({
    sessionId,
    userId,
    onToken: (token) => {
      setCurrentMessage((prev) => prev + token);
      const tokenIncrement = estimateTokens(token);

      setTokenUsage((prev) => {
        const newOutput = prev.output + tokenIncrement;
        const newTotal = prev.input + newOutput + prev.reasoning;
        const newPercentage = calculatePercentage(newTotal);
        return {
          ...prev,
          output: newOutput,
          total: newTotal,
          percentage: newPercentage,
        };
      });
    },
    onMetadata: (metadata) => {
      setCurrentMetadata(metadata);
    },
    onSessionLimit: () => {
      setSessionLimitReached(true);
      setError('Session limit reached. Please delete an old chat to continue.');
    },
    onComplete: (data) => {
      // Use comprehensive metadata from backend if available, otherwise fall back to stream metadata
      const backendMetadata = data.metadata;
      
      // Debug: Log received metadata
      console.log('Complete event received:', {
        message_id: data.message_id,
        has_metadata: !!backendMetadata,
        metadata: backendMetadata,
        metadata_keys: backendMetadata ? Object.keys(backendMetadata) : [],
        metadata_structure: backendMetadata ? JSON.stringify(backendMetadata, null, 2) : 'none',
        current_metadata: currentMetadata
      });
      
      const newMessage: MessageType = {
        id: data.message_id,
        session_id: sessionId,
        sender: 'assistant',
        text: data.full_text || currentMessage,
        timestamp: new Date().toISOString(),
        metadata: backendMetadata || {
          // Fallback to stream metadata if backend metadata not available
          emotion: currentMetadata?.emotion
            ? {
                top: currentMetadata.emotion,
                confidence: currentMetadata.confidence || 0,
                probs: {},
              }
            : undefined,
          tone: currentMetadata?.tone
            ? {
                description: currentMetadata.tone,
                safety_mode: currentMetadata.safety_mode,
              }
            : undefined,
          tone_used: currentMetadata?.tone,
          processing_time_ms: data.processing_time_ms,
        },
      };
      
      // Debug: Log final message metadata
      console.log('Message created with metadata:', {
        message_id: newMessage.id,
        has_metadata: !!newMessage.metadata,
        metadata_keys: newMessage.metadata ? Object.keys(newMessage.metadata) : []
      });

      setMessages((prev) => [...prev, newMessage]);
      setCurrentMessage('');
      setCurrentMetadata(null);
      setIsProcessing(false);

      // Update token usage with backend data if available, otherwise keep current accumulated state
      const usageData = data?.token_usage || data?.usage;
      if (usageData) {
        setTokenUsage((prev) => {
          const promptTokens =
            usageData.prompt_tokens ??
            usageData.input_tokens ??
            usageData.total_prompt_tokens ??
            usageData.prompt ??
            prev.input; // Fallback to accumulated input
          const completionTokens =
            usageData.completion_tokens ??
            usageData.output_tokens ??
            usageData.total_completion_tokens ??
            usageData.completion ??
            prev.output; // Fallback to accumulated output
          const reasoningTokens = usageData.reasoning_tokens ?? prev.reasoning;
          const totalTokens =
            usageData.total_tokens ?? promptTokens + completionTokens + reasoningTokens;
          const newPercentage = calculatePercentage(totalTokens);

          return {
            input: promptTokens,
            output: completionTokens,
            reasoning: reasoningTokens,
            total: totalTokens,
            percentage: newPercentage,
          };
        });
      }
      // If no usage data from backend, keep current state (already updated during streaming)
    },
    onError: (socketError) => {
      setError(socketError);
      setIsProcessing(false);
      setCurrentMessage('');
    },
  });

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, currentMessage]);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (
        showContextDetails &&
        contextPopoverRef.current &&
        !contextPopoverRef.current.contains(event.target as Node)
      ) {
        setShowContextDetails(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [showContextDetails]);

  // Check session limit on mount and when userId changes
  useEffect(() => {
    const checkSessionLimit = async (retries = 3) => {
      for (let i = 0; i < retries; i++) {
        try {
          const response = await axios.get(`${API_URL}/v1/sessions/check-limit`, {
            params: { user_id: userId },
            timeout: 5000,
          });
          setSessionLimitReached(!response.data.can_create);
          return; // Success, exit retry loop
        } catch (error: any) {
          if (i < retries - 1 && (error.code === 'ECONNREFUSED' || error.code === 'ETIMEDOUT' || error.message?.includes('Network Error'))) {
            // Backend not ready yet, wait and retry silently
            await new Promise(resolve => setTimeout(resolve, 2000));
          } else {
            // Max retries reached - silently fail, will retry on next interval
            break;
          }
        }
      }
    };

    if (userId) {
      // Wait a bit for backend to be ready
      const timeout = setTimeout(() => {
        checkSessionLimit();
      }, 2000);
      
      // Recheck periodically (every 30 seconds) to catch limit changes
      const interval = setInterval(() => checkSessionLimit(1), 30000);
      
      return () => {
        clearTimeout(timeout);
        clearInterval(interval);
      };
    }
  }, [userId]);

  const handleSendMessage = (text: string) => {
    if (!isConnected) {
      setError('Not connected to server');
      return;
    }

    const inputTokens = estimateTokens(text);
    
    // Add input tokens to existing total (accumulate across conversation)
    setTokenUsage((prev) => {
      const newInput = prev.input + inputTokens;
      const newTotal = newInput + prev.output + prev.reasoning;
      return {
        input: newInput,
        output: prev.output, // Keep existing output tokens
        reasoning: prev.reasoning, // Keep existing reasoning tokens
        total: newTotal,
        percentage: calculatePercentage(newTotal),
      };
    });

    const userMessage: MessageType = {
      id: `temp-${Date.now()}`,
      session_id: sessionId,
      sender: 'user',
      text,
      timestamp: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setIsProcessing(true);
    setError(null);

    sendMessage(text);
  };


  const connectionStatus = isConnected
    ? 'connected'
    : isReconnecting
    ? 'reconnecting'
    : 'disconnected';

  return (
    <div className="flex flex-col h-screen bg-black text-white relative">
      <div className="flex items-center justify-between px-4 py-3">
        <div className="flex items-center gap-2">
          <button
            onClick={onShowSessions}
            className={`p-2 rounded border transition-colors ${
              showSessionManager
                ? 'bg-white/10 border-white/30'
                : 'hover:bg-white/10 border-white/20'
            }`}
            title={showSessionManager ? 'Close chat history' : 'Open chat history'}
          >
            <Menu size={18} className="text-white" />
          </button>
          {!showSessionManager && (
            <button
              onClick={onNewChat}
              className="p-2 hover:bg-white/10 rounded border border-white/20 transition-colors"
              title="New chat"
            >
              <Plus size={18} className="text-white" />
            </button>
          )}
        </div>

        <StatusBox connectionStatus={connectionStatus} />
      </div>

      {sessionLimitReached && (
        <div className="px-4 py-2 bg-red-950/50 border-b border-red-900/50 flex items-center justify-between text-red-300">
          <div className="flex items-center gap-2">
            <AlertTriangle size={16} />
            <span className="text-sm font-medium">Chat limit reached: Maximum 3 chats per person. Please delete an old chat to create a new one.</span>
          </div>
          <button
            onClick={onShowSessions}
            className="text-sm font-medium underline hover:no-underline whitespace-nowrap ml-4"
          >
            Manage Chats
          </button>
        </div>
      )}

      {currentMetadata?.safety_mode && (
        <div className="px-4 py-2 bg-amber-950/50 border-b border-amber-900/50 flex items-center gap-2 text-amber-300">
          <AlertTriangle size={16} />
          <span className="text-sm font-medium">Safety mode active - providing supportive resources</span>
        </div>
      )}

      {error && (
        <div className="px-4 py-2 bg-red-950/50 border-b border-red-900/50 flex items-center justify-between text-red-300">
          <div className="flex items-center gap-2">
            <AlertTriangle size={16} />
            <span className="text-sm">{error}</span>
          </div>
          <button
            onClick={() => setError(null)}
            className="text-red-400 hover:text-red-300"
          >
            Dismiss
          </button>
        </div>
      )}

      <div className="flex-1 overflow-y-auto px-4 py-6">
        {messages.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full text-center px-4">
            <div>
              <h2 className="text-2xl font-semibold mb-2 text-white">Hello there!</h2>
              <p className="text-white/70">How can I help you today?</p>
            </div>
          </div>
        )}

        {messages.map((message) => (
          <Message key={message.id} message={message} showMetadata={true} />
        ))}

        {isProcessing && currentMessage && (
          <div className="flex gap-3 mb-4">
            <div className="flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center bg-white/10 text-white">
              <RefreshCw size={16} className="animate-spin" />
            </div>
            <div className="flex flex-col gap-2 max-w-[70%]">
              <div className="px-4 py-2.5 rounded-2xl bg-white/5 text-white rounded-tl-sm border border-white/10">
                <p className="whitespace-pre-wrap break-words">{currentMessage}</p>
              </div>
            </div>
          </div>
        )}

        {isProcessing && !currentMessage && (
          <div className="flex gap-3 mb-4">
            <div className="flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center bg-white/10 text-white">
              <RefreshCw size={16} className="animate-spin" />
            </div>
            <div className="px-4 py-2.5 rounded-2xl bg-white/5 text-white/70 border border-white/10">
              <span className="animate-pulse">Thinking...</span>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      <div className="px-4 py-3">
        <div className="max-w-4xl mx-auto flex items-center gap-3">
          <div className="flex-1 flex items-center gap-3 bg-white/5 rounded-lg border border-white/10 px-3 py-2.5">
            <div className="flex-shrink-0">
              <ModelSelector />
            </div>

            <div className="flex-1 min-w-0">
              <MessageInput
                onSend={handleSendMessage}
                disabled={!isConnected || isProcessing || sessionLimitReached}
                placeholder={
                  sessionLimitReached
                    ? 'Session limit reached - please delete an old chat'
                    : isConnected
                    ? 'Send a message...'
                    : 'Waiting for connection...'
                }
              />
            </div>

            <div className="flex items-center gap-2 flex-shrink-0">
              <button
                onClick={() => {
                  const input = document.querySelector('textarea') as HTMLTextAreaElement | null;
                  if (input && input.value.trim() && !isProcessing && isConnected) {
                    handleSendMessage(input.value.trim());
                    input.value = '';
                  }
                }}
                disabled={!isConnected || isProcessing || sessionLimitReached}
                className="p-2 bg-white/10 hover:bg-white/20 text-white rounded-full transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center"
                title="Send message"
              >
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" />
                </svg>
              </button>
            </div>
          </div>

          <div className="relative" ref={contextPopoverRef}>
            <ContextUsageIndicator
              percentage={tokenUsage.percentage}
              onToggle={() => setShowContextDetails((prev) => !prev)}
            />

            {showContextDetails && (
              <div className="absolute bottom-full right-0 mb-3 z-20">
                <ContextUsageBox
                  inputTokens={tokenUsage.input}
                  outputTokens={tokenUsage.output}
                  reasoningTokens={tokenUsage.reasoning}
                  totalTokens={tokenUsage.total}
                  percentage={tokenUsage.percentage}
                />
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
