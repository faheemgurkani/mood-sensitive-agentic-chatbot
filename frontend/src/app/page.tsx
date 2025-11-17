'use client';

import { useState, useEffect } from 'react';
import ChatWindow from '@/components/ChatWindow';
import SessionManager from '@/components/SessionManager';
import axios from 'axios';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

const generateId = (prefix: string) => {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return `${prefix}-${crypto.randomUUID()}`;
  }
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 11)}`;
};

export default function Home() {
  const [sessionId, setSessionId] = useState<string>('');
  const [userId, setUserId] = useState<string>('');
  const [showSessionManager, setShowSessionManager] = useState(false);

  useEffect(() => {
        const initializeSession = async () => {
      try {
        const storage = typeof window !== 'undefined' ? window.localStorage : null;

        // Don't load from localStorage yet - wait for backend cleanup confirmation
        let storedUserId = '';
        let storedSessionId = '';
        
        try {
          // Wait for backend to be ready and cleanup to complete
          let backendReady = false;
          let retries = 0;
          const maxRetries = 10;
          
          while (!backendReady && retries < maxRetries) {
            try {
              const healthResponse = await axios.get(`${API_URL}/health`, {
                timeout: 2000,
              });
              
              // Check if cleanup is complete
              if (healthResponse.data.startup_cleanup_complete === true) {
                backendReady = true;
                break;
              }
            } catch (error) {
              // Backend not ready yet, wait and retry
            }
            
            await new Promise(resolve => setTimeout(resolve, 1000));
            retries++;
          }
          
          // After cleanup is complete, clear all frontend localStorage and generate fresh IDs
          // This ensures complete cleanup of all cached data
          if (storage) {
            // Clear all chatbot-related localStorage entries
            storage.removeItem('chatbot_session_id');
            storage.removeItem('chatbot_user_id');
            console.log('Cleared all localStorage data after backend cleanup');
          }
          
          // Generate fresh user ID and session ID
          storedUserId = generateId('user');
          storedSessionId = generateId('session');
          
          if (storage) {
            storage.setItem('chatbot_user_id', storedUserId);
            storage.setItem('chatbot_session_id', storedSessionId);
          }
          
          console.log('Generated fresh user ID and session ID after cleanup:', {
            userId: storedUserId,
            sessionId: storedSessionId
          });
        } catch (error) {
          // If health check fails, still generate new IDs to be safe
          console.log('Backend health check failed, generating new IDs');
          storedUserId = generateId('user');
          storedSessionId = generateId('session');
          if (storage) {
            storage.setItem('chatbot_user_id', storedUserId);
            storage.setItem('chatbot_session_id', storedSessionId);
          }
        }
        
        setUserId(storedUserId);
        setSessionId(storedSessionId);
      } catch (error) {
        console.warn('Failed to access localStorage. Falling back to in-memory IDs.', error);
        setUserId((prev) => prev || generateId('user'));
        setSessionId((prev) => prev || generateId('session'));
      }
    };

    initializeSession();
  }, []);

  const handleNewChat = async () => {
    // Check session limit before creating new chat
    try {
      const response = await axios.get(`${API_URL}/v1/sessions/check-limit`, {
        params: { user_id: userId },
      });
      
      if (!response.data.can_create) {
        // Limit reached - don't create new session
        alert(response.data.error_message || 'Session limit reached (3 active chats). Please delete an old chat to continue.');
        return;
      }
    } catch (error) {
      console.error('Error checking session limit:', error);
      // Continue anyway if check fails (graceful degradation)
    }
    
    const newSessionId = generateId('session');
    try {
      if (typeof window !== 'undefined') {
        window.localStorage?.setItem('chatbot_session_id', newSessionId);
      }
    } catch (error) {
      console.warn('Unable to persist session ID.', error);
    }
    setSessionId(newSessionId);
    setShowSessionManager(false);
  };

  const handleSessionSelect = (selectedSessionId: string) => {
    try {
      if (typeof window !== 'undefined') {
        window.localStorage?.setItem('chatbot_session_id', selectedSessionId);
      }
    } catch (error) {
      console.warn('Unable to persist session ID selection.', error);
    }
    setSessionId(selectedSessionId);
    setShowSessionManager(false);
  };

  if (!sessionId || !userId) {
    return (
      <div className="flex items-center justify-center h-screen bg-black text-white">
        <div className="animate-pulse text-white/70">Loading...</div>
      </div>
    );
  }

  return (
    <div className="flex h-screen bg-black">
      {showSessionManager && (
        <SessionManager
          userId={userId}
          currentSessionId={sessionId}
          onNewChat={handleNewChat}
          onSelectSession={handleSessionSelect}
          onClose={() => setShowSessionManager(false)}
        />
      )}
      <div className="flex-1 flex flex-col min-w-0">
        <ChatWindow
          sessionId={sessionId}
          userId={userId}
          onShowSessions={() => setShowSessionManager(!showSessionManager)}
          onNewChat={handleNewChat}
          showSessionManager={showSessionManager}
        />
      </div>
    </div>
  );
}

