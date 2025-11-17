/**
 * Message - Individual chat message component (Pitch Black & White Theme)
 */
import React from 'react';
import { Message as MessageType } from '@/types';
import { Bot, User } from 'lucide-react';
import MessageMetadataDisplay from './MessageMetadata';

interface MessageProps {
  message: MessageType;
  showMetadata?: boolean;
}

export default function Message({ message, showMetadata = true }: MessageProps) {
  const isUser = message.sender === 'user';
  const isAssistant = message.sender === 'assistant';
  
  return (
    <div className={`flex gap-3 ${isUser ? 'flex-row-reverse' : 'flex-row'} mb-4`}>
      {/* Avatar */}
      <div className={`flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center ${
        isUser ? 'bg-white/10 text-white' : 'bg-white/5 text-white'
      }`}>
        {isUser ? <User size={16} /> : <Bot size={16} />}
      </div>
      
      {/* Message content */}
      <div className={`flex flex-col gap-2 max-w-[70%] ${isUser ? 'items-end' : 'items-start'}`}>
        {/* Message bubble */}
        <div className={`px-4 py-2.5 rounded-2xl ${
          isUser 
            ? 'bg-white/10 text-white rounded-tr-sm border border-white/10' 
            : 'bg-white/5 text-white rounded-tl-sm border border-white/10'
        }`}>
          <p className="whitespace-pre-wrap break-words">{message.text}</p>
          
          {/* Metadata for assistant messages */}
          {isAssistant && showMetadata && (
            <div className="mt-3">
              {message.metadata ? (
                <MessageMetadataDisplay metadata={message.metadata} />
              ) : (
                <div className="mt-2 text-xs text-white/30 italic">
                  (No metadata available)
                </div>
              )}
            </div>
          )}
          {/* Debug logging */}
          {isAssistant && showMetadata && console.log('Message component render:', {
            message_id: message.id,
            has_metadata: !!message.metadata,
            metadata: message.metadata,
            showMetadata: showMetadata,
            isAssistant: isAssistant
          }) && null}
        </div>
        
        {/* Timestamp */}
        <span className="text-xs text-white/50 px-1">
          {new Date(message.timestamp).toLocaleTimeString()}
        </span>
      </div>
    </div>
  );
}
