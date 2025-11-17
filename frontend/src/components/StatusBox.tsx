/**
 * StatusBox - Displays connection and service status
 */
'use client';

import React, { useState, useEffect } from 'react';
import { Wifi, WifiOff, RefreshCw, Database, Server } from 'lucide-react';
import axios from 'axios';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

type ConnectionState = 'connected' | 'disconnected' | 'reconnecting';
type PineconeState = 'ready' | 'not_ready';
type SupabaseState = 'connected' | 'disconnected';

interface StatusBoxProps {
  connectionStatus?: ConnectionState;
}

export default function StatusBox({ connectionStatus = 'disconnected' }: StatusBoxProps) {
  const [pineconeStatus, setPineconeStatus] = useState<PineconeState>('not_ready');
  const [supabaseStatus, setSupabaseStatus] = useState<SupabaseState>('disconnected');

  useEffect(() => {
    let isMounted = true;

    const fetchStatus = async () => {
      try {
        const response = await axios.get(`${API_URL}/health`, {
          timeout: 3000,
          validateStatus: (status) => status === 200,
        });
        const services = response.data?.services || {};

        if (!isMounted) {
          return;
        }

        setPineconeStatus(services.vectorstore === 'ready' ? 'ready' : 'not_ready');
        setSupabaseStatus(services.database === 'connected' ? 'connected' : 'disconnected');
      } catch (error: any) {
        if (!isMounted) {
          return;
        }

        // Silently handle connection errors - backend might be starting up
        setPineconeStatus('not_ready');
        setSupabaseStatus('disconnected');
      }
    };

    fetchStatus();
    const intervalId = setInterval(fetchStatus, 10000);

    return () => {
      isMounted = false;
      clearInterval(intervalId);
    };
  }, []);

  const renderConnectionIcon = (state: ConnectionState) => {
    if (state === 'connected') {
      return <Wifi size={12} className="text-green-500" />;
    }

    if (state === 'reconnecting') {
      return <RefreshCw size={12} className="text-yellow-500 animate-spin" />;
    }

    return <WifiOff size={12} className="text-red-500" />;
  };

  const renderConnectionLabel = (state: ConnectionState) => {
    switch (state) {
      case 'connected':
        return 'Connected';
      case 'reconnecting':
        return 'Reconnecting';
      default:
        return 'Disconnected';
    }
  };

  const renderService = (label: string, value: string, Icon: React.ElementType) => (
    <div className="flex items-center gap-2 text-xs">
      <Icon size={12} className="text-white" />
      <span className="text-white/70 uppercase tracking-[0.08em] text-[10px]">{label}</span>
      <span className="text-white text-xs">{value}</span>
    </div>
  );

  return (
    <div className="bg-black/80 border border-white/10 rounded-lg p-3 space-y-2 min-w-[220px]">
      <div className="flex items-center gap-2 text-xs">
        {renderConnectionIcon(connectionStatus)}
        <span className="text-white/70 uppercase tracking-[0.08em] text-[10px]">Connection</span>
        <span className="text-white text-xs">{renderConnectionLabel(connectionStatus)}</span>
      </div>
      {renderService('Pinecone', pineconeStatus === 'ready' ? 'Ready' : 'Not Ready', Server)}
      {renderService('Supabase', supabaseStatus === 'connected' ? 'Connected' : 'Disconnected', Database)}
    </div>
  );
}

