/**
 * TypeScript type definitions
 */

export type MessageSender = "user" | "assistant" | "system";

export interface EmotionData {
  top: string;
  confidence: number;
  probs: Record<string, number>;
}

export interface ModerationData {
  flagged: boolean;
  sensitive: boolean;
  categories: string[];
  severity: string;
  requires_human: boolean;
}

export interface RAGMetadata {
  context_retrieved: boolean;
  citation_count: number;
  retrieved_doc_ids?: string[];
}

export interface ToneMetadata {
  description?: string;
  temperature?: number;
  safety_mode?: boolean;
}

export interface ProcessingMetadata {
  time_ms?: number;
  tools_called?: string[];
}

export interface PolicyMetadata {
  filters_applied?: boolean;
  filter_count?: number;
}

export interface SNPMetadata {
  reasoning_score?: number;
  cognitive_dimensions?: {
    affective_polarity?: number;
    cognitive_dissonance?: number;
    moral_alignment?: number;
    temporal_reflection?: number;
    causal_intention?: number;
    self_projection?: number;
  };
  cognitive_vector?: number[];
  available?: boolean;
  response_check?: {
    dissonance?: number;
    safe?: boolean;
    available?: boolean;
  };
}

export interface MessageMetadata {
  emotion?: EmotionData;
  snp?: SNPMetadata;
  moderation?: ModerationData;
  rag?: RAGMetadata;
  tone?: ToneMetadata;
  processing?: ProcessingMetadata;
  policy?: PolicyMetadata;
  // Legacy fields for backward compatibility
  tone_used?: string;
  retrieved_context?: boolean;
  processing_time_ms?: number;
}

export interface Message {
  id: string;
  session_id: string;
  sender: MessageSender;
  text: string;
  timestamp: string;
  metadata?: MessageMetadata;
}

export interface WSMessage {
  type: "token" | "metadata" | "complete" | "error" | "correction" | "pong";
  data: any;
}

export interface StreamMetadata {
  emotion?: string;
  confidence?: number;
  tone?: string;
  safety_mode?: boolean;
  crisis_type?: string;
}

