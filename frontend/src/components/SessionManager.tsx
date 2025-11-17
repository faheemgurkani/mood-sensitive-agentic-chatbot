/**
 * SessionManager - Manage chat sessions (Pitch Black & White Theme)
 */
'use client';

import React, { useState, useEffect } from 'react';
import { Trash2, Plus, ChevronUp, User } from 'lucide-react';
import axios from 'axios';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

interface Session {
  session_id: string;
  created_at: string;
  last_activity: string;
  message_count: number;
  preview: string;
}

interface SessionManagerProps {
  userId: string;
  currentSessionId: string;
  onNewChat: () => void;
  onSelectSession: (sessionId: string) => void;
  onClose: () => void;
}

export default function SessionManager({
  userId,
  currentSessionId,
  onNewChat,
  onSelectSession,
  onClose,
}: SessionManagerProps) {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [loading, setLoading] = useState(true);
  const [canCreate, setCanCreate] = useState(true);
  const [limitMessage, setLimitMessage] = useState('');
  const [refreshKey, setRefreshKey] = useState(0); // Force re-render for live timestamps

  useEffect(() => {
    fetchSessions();
    checkLimit();
  }, [userId, currentSessionId]); // Refresh when current session changes

  // Force re-render every 10 seconds to update timestamps live
  useEffect(() => {
    const interval = setInterval(() => {
      setRefreshKey(prev => prev + 1); // Trigger re-render to recalculate timestamps
    }, 10000); // Update every 10 seconds for more responsive timestamps

    return () => clearInterval(interval);
  }, []);

  const fetchSessions = async () => {
    try {
      // Add cache-busting timestamp to prevent stale data
      // Also disable axios cache
      const response = await axios.get(`${API_URL}/v1/sessions/list`, {
        params: { 
          user_id: userId,
          _t: Date.now(), // Cache buster
        },
        headers: {
          'Cache-Control': 'no-cache, no-store, must-revalidate',
          'Pragma': 'no-cache',
          'Expires': '0',
        },
      });
      // Sort sessions: current session first, then by last_activity descending
      const sessions = response.data.sessions || [];
      
      // Debug: Log received sessions to help diagnose timestamp issues
      if (sessions.length > 0) {
        console.log('Fetched sessions:', sessions.map((s: Session) => ({
          session_id: s.session_id,
          last_activity: s.last_activity,
          created_at: s.created_at,
          message_count: s.message_count,
        })));
      }
      
      const sortedSessions = sessions.sort((a: Session, b: Session) => {
        // Current session always first
        if (a.session_id === currentSessionId) return -1;
        if (b.session_id === currentSessionId) return 1;
        // Then by last_activity (most recent first)
        return new Date(b.last_activity).getTime() - new Date(a.last_activity).getTime();
      });
      setSessions(sortedSessions);
    } catch (error) {
      console.error('Error fetching sessions:', error);
      setSessions([]);
    } finally {
      setLoading(false);
    }
  };

  const checkLimit = async () => {
    try {
      const response = await axios.get(`${API_URL}/v1/sessions/check-limit`, {
        params: { user_id: userId },
      });
      setCanCreate(response.data.can_create);
      setLimitMessage(response.data.error_message || '');
    } catch (error) {
      console.error('Error checking limit:', error);
    }
  };

  const handleDelete = async (sessionId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!confirm('Are you sure you want to delete this chat?')) return;

    try {
      const response = await axios.delete(`${API_URL}/v1/sessions/${sessionId}`, {
        params: { user_id: userId },
        validateStatus: (status) => status === 200 || status === 404, // 404 is OK if already deleted
      });

      // Refresh session list regardless of response (session might have been deleted)
      await fetchSessions();
      await checkLimit();

      if (sessionId === currentSessionId) {
        onNewChat();
      }
    } catch (error: any) {
      // Only show error if it's not a 404 (session already deleted)
      if (error.response?.status !== 404) {
        console.error('Error deleting session:', error);
        alert('Failed to delete session');
      } else {
        // Session already deleted, just refresh the list
        await fetchSessions();
        await checkLimit();
      }
    }
  };

  const handleNewChat = () => {
    if (!canCreate) {
      alert(limitMessage);
      return;
    }
    onNewChat();
  };

  const formatDate = (dateString: string) => {
    if (!dateString) return 'Unknown';
    
    try {
      // Ensure the date string is treated as UTC
      // If it doesn't have 'Z' or timezone, add 'Z' to indicate UTC
      let utcDateString = dateString;
      if (!utcDateString.endsWith('Z') && !utcDateString.includes('+') && !utcDateString.includes('-', 10)) {
        utcDateString = utcDateString + 'Z';
      }
      
      // Parse as UTC explicitly
      const date = new Date(utcDateString);
      const now = new Date(); // Current time in local timezone
      
      // Check if date is valid
      if (isNaN(date.getTime())) {
        console.warn('Invalid date string:', dateString);
        return 'Invalid date';
      }
      
      // Calculate difference in milliseconds
      // Both dates are in UTC internally (getTime() returns UTC milliseconds)
      const diff = now.getTime() - date.getTime();
      
      // Handle negative differences (future dates) - shouldn't happen but be safe
      if (diff < 0) {
        return 'Just now';
      }
      
      const seconds = Math.floor(diff / 1000);
      const minutes = Math.floor(diff / (1000 * 60));
      const hours = Math.floor(diff / (1000 * 60 * 60));
      const days = Math.floor(diff / (1000 * 60 * 60 * 24));

      // For very recent (within 30 seconds), show "Just now"
      if (seconds < 30) return 'Just now';
      
      // For recent (within 1 minute), show seconds
      if (seconds < 60) return `${seconds}s ago`;
      
      // For recent (within 1 hour), show minutes
      if (minutes < 60) return `${minutes}m ago`;
      
      // For today (within 24 hours), show hours
      if (days === 0) {
        return `${hours}h ago`;
      }
      
      // For yesterday
      if (days === 1) {
        return `Yesterday, ${date.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', hour12: true })}`;
      }
      
      // For older dates, show full date and time
      return date.toLocaleString('en-US', {
        month: 'short',
        day: 'numeric',
        year: date.getFullYear() !== now.getFullYear() ? 'numeric' : undefined,
        hour: 'numeric',
        minute: '2-digit',
        hour12: true,
      });
    } catch (error) {
      console.error('Error formatting date:', dateString, error);
      return 'Unknown';
    }
  };

  const getUserDisplayName = () => {
    if (userId.startsWith('user-')) {
      // Extract first 8 characters of UUID (after "user-" prefix)
      const uuidPart = userId.replace('user-', '');
      const firstEight = uuidPart.split('-')[0].substring(0, 8);
      return `Guest - ${firstEight}`;
    }
    // If it doesn't start with "user-", try to extract first 8 chars anyway
    const firstEight = userId.replace('guest-', '').split('-')[0].substring(0, 8);
    return firstEight ? `Guest - ${firstEight}` : userId;
  };

  return (
    <div className="w-80 bg-black text-white flex flex-col border-r border-white/10">
      {/* Header */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-white/10">
        <h1 className="text-lg font-semibold text-white">Chatbot</h1>
        <div className="flex items-center gap-3">
          <button
            onClick={(e) => {
              e.stopPropagation();
              // Handle bulk delete or clear all
            }}
            className="p-2 hover:bg-white/10 rounded transition-colors"
            title="Delete"
          >
            <Trash2 size={18} className="text-white" />
          </button>
          <button
            onClick={handleNewChat}
            disabled={!canCreate}
            className="p-2 hover:bg-white/10 rounded transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            title="New chat"
          >
            <Plus size={18} className="text-white" />
          </button>
        </div>
      </div>

      {/* Main Content */}
      <div className="flex-1 overflow-y-auto px-4 py-6">
        {loading ? (
          <div className="flex items-center justify-center h-full">
            <div className="animate-pulse text-white/70">Loading...</div>
          </div>
        ) : sessions.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-center">
            <p className="text-white/70 text-sm">
              Your conversations will appear here once you start chatting!
            </p>
          </div>
        ) : (
          <div className="space-y-2 max-w-4xl mx-auto">
            {sessions.map((session) => (
              <div
                key={session.session_id}
                onClick={() => {
                  onSelectSession(session.session_id);
                  onClose();
                }}
                className={`p-4 rounded-lg border cursor-pointer transition-colors ${
                  session.session_id === currentSessionId
                    ? 'bg-white/10 border-white/30'
                    : 'bg-white/5 border-white/10 hover:bg-white/10 hover:border-white/20'
                }`}
              >
                <div className="flex items-start justify-between">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1">
                      <p className="text-sm font-medium text-white truncate">
                        {session.preview || 'New conversation'}
                      </p>
                      {session.session_id === currentSessionId && (
                        <span className="px-2 py-0.5 text-xs font-medium bg-green-500/20 text-green-400 border border-green-500/30 rounded">
                          Active
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-4 text-xs text-white/50">
                      <span key={refreshKey}>{formatDate(session.last_activity || session.created_at)}</span>
                      <span>{session.message_count} {session.message_count === 1 ? 'message' : 'messages'}</span>
                    </div>
                  </div>
                  <button
                    onClick={(e) => handleDelete(session.session_id, e)}
                    className="ml-4 p-2 text-white/70 hover:text-white hover:bg-white/10 rounded transition-colors"
                    title="Delete chat"
                  >
                    <Trash2 size={16} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Footer - User Identifier */}
      <div className="border-t border-white/10 px-4 py-3">
        <button
          onClick={onClose}
          className="flex items-center gap-2 text-white/70 hover:text-white transition-colors"
        >
          <div className="w-8 h-8 rounded-full bg-gradient-to-br from-green-400 to-blue-500 flex items-center justify-center">
            <User size={14} className="text-white" />
          </div>
          <span className="text-sm font-medium">{getUserDisplayName()}</span>
          <ChevronUp size={16} className="ml-auto" />
        </button>
      </div>
    </div>
  );
}
