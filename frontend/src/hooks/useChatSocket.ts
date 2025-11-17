/**
 * WebSocket hook for real-time chat streaming
 */
import { useEffect, useRef, useCallback, useState } from 'react';
import { WSMessage, StreamMetadata } from '@/types';
import axios from 'axios';

const WS_URL = process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8000';
const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

interface UseChatSocketProps {
  sessionId: string;
  userId: string;
  onToken: (token: string) => void;
  onMetadata: (metadata: StreamMetadata) => void;
  onComplete: (data: any) => void;
  onError: (error: string) => void;
  onSessionLimit?: () => void;
}

export function useChatSocket({
  sessionId,
  userId,
  onToken,
  onMetadata,
  onComplete,
  onError,
  onSessionLimit,
}: UseChatSocketProps) {
  const wsRef = useRef<WebSocket | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [isReconnecting, setIsReconnecting] = useState(false);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout>();
  const isMountedRef = useRef(true);
  const shouldReconnectRef = useRef(true);
  
  // Store callbacks in refs to prevent unnecessary re-renders
  const callbacksRef = useRef({ onToken, onMetadata, onComplete, onError, onSessionLimit });
  
  // Update callbacks ref when they change
  useEffect(() => {
    callbacksRef.current = { onToken, onMetadata, onComplete, onError, onSessionLimit };
  }, [onToken, onMetadata, onComplete, onError, onSessionLimit]);

  const checkBackendReady = async (retries = 10, delay = 1000): Promise<boolean> => {
    for (let i = 0; i < retries; i++) {
      try {
        const response = await axios.get(`${API_URL}/health`, { 
          timeout: 3000,
          validateStatus: (status) => status === 200,
        });
        if (response.status === 200) {
          return true;
        }
      } catch (error: any) {
        // Silently retry - backend might be starting up
        if (i < retries - 1) {
          await new Promise(resolve => setTimeout(resolve, delay));
          delay *= 1.5; // Exponential backoff
        }
      }
    }
    return false;
  };

  const connect = useCallback(async () => {
    // Prevent multiple connections
    if (wsRef.current?.readyState === WebSocket.OPEN || 
        wsRef.current?.readyState === WebSocket.CONNECTING) {
      return;
    }

    // Wait for backend to be ready before connecting
    const isReady = await checkBackendReady();
    if (!isReady) {
      // Backend not ready yet, will retry on close
      // Don't log to avoid console spam
    }

    // Clean up any existing connection
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }

    const ws = new WebSocket(`${WS_URL}/v1/chat/ws?session_id=${sessionId}&user_id=${userId}`);

    ws.onopen = () => {
      console.log('WebSocket connected');
      setIsConnected(true);
      setIsReconnecting(false);
    };

    ws.onmessage = (event) => {
      try {
        const message: WSMessage = JSON.parse(event.data);

        switch (message.type) {
          case 'token':
            callbacksRef.current.onToken(message.data.token);
            break;
          
          case 'metadata':
            callbacksRef.current.onMetadata(message.data);
            break;
          
          case 'complete':
            callbacksRef.current.onComplete(message.data);
            break;
          
          case 'error':
            callbacksRef.current.onError(message.data.error);
            break;
          
          case 'session_limit':
            if (callbacksRef.current.onSessionLimit) {
              callbacksRef.current.onSessionLimit();
            }
            callbacksRef.current.onError(message.data.message);
            break;
          
          case 'system':
            // System messages (connection confirmations, etc.)
            console.log('System message:', message.data.message);
            break;
          
          case 'correction':
            // Handle text correction
            console.log('Text corrected:', message.data);
            break;
          
          case 'pong':
            // Heartbeat response
            break;
          
          default:
            console.log('Unknown message type:', message.type);
        }
      } catch (error) {
        console.error('Failed to parse WebSocket message:', error);
      }
    };

    ws.onerror = (error) => {
      // Only log if not a connection error (which is expected during startup)
      if (ws.readyState !== WebSocket.CLOSED) {
        console.warn('WebSocket error (will retry):', error);
      }
      setIsConnected(false);
    };

    ws.onclose = (event) => {
      console.log('WebSocket disconnected', event.code, event.reason);
      setIsConnected(false);
      
      // Only reconnect if component is still mounted and we should reconnect
      if (isMountedRef.current && shouldReconnectRef.current && event.code !== 1000) {
        setIsReconnecting(true);
        // Wait a bit longer before reconnecting to give backend time to start
        const reconnectDelay = event.code === 1006 ? 5000 : 3000; // Longer delay for abnormal closure
        reconnectTimeoutRef.current = setTimeout(() => {
          if (isMountedRef.current && shouldReconnectRef.current) {
            connect();
          }
        }, reconnectDelay);
      }
    };

    wsRef.current = ws;
  }, [sessionId, userId]); // Only depend on sessionId and userId

  const disconnect = useCallback(() => {
    shouldReconnectRef.current = false;
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = undefined;
    }
    if (wsRef.current) {
      wsRef.current.close(1000, 'Client disconnecting');
      wsRef.current = null;
    }
    setIsConnected(false);
    setIsReconnecting(false);
  }, []);

  const sendMessage = useCallback((text: string) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({
        type: 'message',
        text: text,
      }));
    } else {
      onError('WebSocket not connected');
    }
  }, [onError]);

  useEffect(() => {
    isMountedRef.current = true;
    shouldReconnectRef.current = true;
    connect();

    // Heartbeat ping every 30 seconds
    const pingInterval = setInterval(() => {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ type: 'ping' }));
      }
    }, 30000);

    return () => {
      isMountedRef.current = false;
      shouldReconnectRef.current = false;
      clearInterval(pingInterval);
      disconnect();
    };
  }, [sessionId, userId]); // Only depend on sessionId and userId

  return {
    isConnected,
    isReconnecting,
    sendMessage,
    disconnect,
  };
}

