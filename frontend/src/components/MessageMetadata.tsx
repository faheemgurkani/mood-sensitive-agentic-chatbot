/**
 * MessageMetadata - Displays interpretability metadata for LLM responses
 */
import React, { useState } from 'react';
import { MessageMetadata } from '@/types';
import { 
  Brain, 
  Shield, 
  Search, 
  Palette, 
  Clock, 
  Settings, 
  ChevronDown, 
  ChevronUp,
  AlertTriangle,
  CheckCircle,
  Info,
  Sparkles
} from 'lucide-react';

interface MessageMetadataProps {
  metadata: MessageMetadata;
}

export default function MessageMetadataDisplay({ metadata }: MessageMetadataProps) {
  const [isExpanded, setIsExpanded] = useState(true); // Default to expanded for visibility

  // Debug: Log what we receive
  console.log('MessageMetadataDisplay: Received metadata', {
    has_metadata: !!metadata,
    metadata_type: typeof metadata,
    metadata_keys: metadata ? Object.keys(metadata) : [],
    full_metadata: metadata
  });

  if (!metadata) {
    console.log('MessageMetadataDisplay: No metadata provided');
    return null;
  }

  // Simplified check: if metadata object exists and has any keys, show it
  // We'll let individual sections handle their own null/undefined checks
  const hasAnyMetadata = Object.keys(metadata).length > 0;
  
  if (!hasAnyMetadata) {
    console.log('MessageMetadataDisplay: Metadata object is empty');
    return null;
  }
  
  console.log('MessageMetadataDisplay: Rendering metadata component', { 
    isExpanded, 
    hasAnyMetadata,
    keys: Object.keys(metadata),
    emotion: metadata.emotion,
    moderation: metadata.moderation,
    rag: metadata.rag,
    tone: metadata.tone,
    processing: metadata.processing,
    policy: metadata.policy
  });

  // Count how many sections have valid data
  const sectionsWithData = [
    metadata.emotion && (metadata.emotion.top || metadata.emotion.confidence !== undefined),
    metadata.snp && (metadata.snp.reasoning_score !== undefined || metadata.snp.available),
    metadata.moderation && (metadata.moderation.flagged !== undefined || metadata.moderation.sensitive !== undefined),
    metadata.rag && (metadata.rag.context_retrieved !== undefined || metadata.rag.citation_count !== undefined),
    metadata.tone && (metadata.tone.description || metadata.tone.temperature !== undefined),
    metadata.processing && (metadata.processing.time_ms !== undefined || metadata.processing.tools_called),
    metadata.policy && metadata.policy.filters_applied !== undefined
  ].filter(Boolean).length;

  // Always render if metadata object exists, even if some sections are empty
  return (
    <div className="mt-2 border-t border-white/10 pt-2">
      {/* Collapsible Header */}
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="w-full flex items-center justify-between text-xs text-white/60 hover:text-white/80 transition-colors py-1"
      >
        <div className="flex items-center gap-2">
          <Info size={14} />
          <span>Response Metadata {sectionsWithData > 0 && `(${sectionsWithData} sections)`}</span>
        </div>
        {isExpanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
      </button>

      {/* Expanded Content */}
      {isExpanded && (
        <div className="mt-2 space-y-3 text-xs">
          {sectionsWithData === 0 && (
            <div className="text-white/50 italic py-2">
              Metadata structure present but no data available in sections
            </div>
          )}
          {/* SNP Cognitive Space Analysis */}
          {metadata.snp && (metadata.snp.reasoning_score !== undefined || metadata.snp.available) && (
            <div className="bg-white/5 rounded-lg p-3 border border-white/10">
              <div className="flex items-center gap-2 mb-2">
                <Sparkles size={14} className="text-pink-400" />
                <span className="font-medium text-white/90">SNP Cognitive Space Analysis</span>
              </div>
              <div className="space-y-1 text-white/70">
                {metadata.snp.reasoning_score !== undefined && (
                  <div className="flex items-center justify-between">
                    <span>Reasoning Score:</span>
                    <span className="font-medium">{(metadata.snp.reasoning_score * 100).toFixed(1)}%</span>
                  </div>
                )}
                {metadata.snp.cognitive_dimensions && (
                  <div className="mt-2 pt-2 border-t border-white/10">
                    <div className="text-white/60 mb-2">6-Dimensional Cognitive Space:</div>
                    <div className="space-y-1.5">
                      {metadata.snp.cognitive_dimensions.affective_polarity !== undefined && (
                        <div className="flex items-center justify-between">
                          <span className="text-xs">Affective Polarity:</span>
                          <span className="text-xs font-medium">{metadata.snp.cognitive_dimensions.affective_polarity.toFixed(3)}</span>
                        </div>
                      )}
                      {metadata.snp.cognitive_dimensions.cognitive_dissonance !== undefined && (
                        <div className="flex items-center justify-between">
                          <span className="text-xs">Cognitive Dissonance:</span>
                          <span className={`text-xs font-medium ${Math.abs(metadata.snp.cognitive_dimensions.cognitive_dissonance) > 0.3 ? 'text-yellow-400' : ''}`}>
                            {metadata.snp.cognitive_dimensions.cognitive_dissonance.toFixed(3)}
                          </span>
                        </div>
                      )}
                      {metadata.snp.cognitive_dimensions.moral_alignment !== undefined && (
                        <div className="flex items-center justify-between">
                          <span className="text-xs">Moral Alignment:</span>
                          <span className="text-xs font-medium">{metadata.snp.cognitive_dimensions.moral_alignment.toFixed(3)}</span>
                        </div>
                      )}
                      {metadata.snp.cognitive_dimensions.temporal_reflection !== undefined && (
                        <div className="flex items-center justify-between">
                          <span className="text-xs">Temporal Reflection:</span>
                          <span className="text-xs font-medium">{metadata.snp.cognitive_dimensions.temporal_reflection.toFixed(3)}</span>
                        </div>
                      )}
                      {metadata.snp.cognitive_dimensions.causal_intention !== undefined && (
                        <div className="flex items-center justify-between">
                          <span className="text-xs">Causal Intention:</span>
                          <span className="text-xs font-medium">{metadata.snp.cognitive_dimensions.causal_intention.toFixed(3)}</span>
                        </div>
                      )}
                      {metadata.snp.cognitive_dimensions.self_projection !== undefined && (
                        <div className="flex items-center justify-between">
                          <span className="text-xs">Self Projection:</span>
                          <span className="text-xs font-medium">{metadata.snp.cognitive_dimensions.self_projection.toFixed(3)}</span>
                        </div>
                      )}
                    </div>
                  </div>
                )}
                {!metadata.snp.available && (
                  <div className="mt-2 pt-2 border-t border-white/10 text-white/50 italic text-xs">
                    SNP analysis unavailable (using fallback)
                  </div>
                )}
                {/* Response Safety Check */}
                {metadata.snp.response_check && metadata.snp.response_check.available && (
                  <div className="mt-2 pt-2 border-t border-white/10">
                    <div className="text-white/60 mb-1">Response Safety Check:</div>
                    <div className="space-y-1">
                      <div className="flex items-center justify-between">
                        <span className="text-xs">Cognitive Dissonance:</span>
                        <span className={`text-xs font-medium ${(metadata.snp.response_check.dissonance || 0) > 0.4 ? 'text-yellow-400' : 'text-green-400'}`}>
                          {(metadata.snp.response_check.dissonance || 0).toFixed(3)}
                        </span>
                      </div>
                      <div className="flex items-center justify-between">
                        <span className="text-xs">Status:</span>
                        <span className={`text-xs font-medium flex items-center gap-1 ${metadata.snp.response_check.safe ? 'text-green-400' : 'text-yellow-400'}`}>
                          {metadata.snp.response_check.safe ? (
                            <>
                              <CheckCircle size={10} />
                              Safe
                            </>
                          ) : (
                            <>
                              <AlertTriangle size={10} />
                              High Dissonance
                            </>
                          )}
                        </span>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Emotion Detection */}
          {metadata.emotion && (metadata.emotion.top || metadata.emotion.confidence !== undefined) && (
            <div className="bg-white/5 rounded-lg p-3 border border-white/10">
              <div className="flex items-center gap-2 mb-2">
                <Brain size={14} className="text-blue-400" />
                <span className="font-medium text-white/90">Emotion Detected</span>
              </div>
              <div className="space-y-1 text-white/70">
                <div className="flex items-center justify-between">
                  <span>Emotion:</span>
                  <span className="font-medium capitalize">{metadata.emotion.top}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span>Confidence:</span>
                  <span className="font-medium">{(metadata.emotion.confidence * 100).toFixed(1)}%</span>
                </div>
                {metadata.emotion.probs && Object.keys(metadata.emotion.probs).length > 0 && (
                  <div className="mt-2 pt-2 border-t border-white/10">
                    <div className="text-white/60 mb-1">Top Emotions:</div>
                    <div className="space-y-1">
                      {Object.entries(metadata.emotion.probs)
                        .sort(([, a], [, b]) => (b as number) - (a as number))
                        .slice(0, 3)
                        .map(([emotion, prob]) => (
                          <div key={emotion} className="flex items-center justify-between">
                            <span className="capitalize">{emotion}:</span>
                            <span>{((prob as number) * 100).toFixed(1)}%</span>
                          </div>
                        ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Tone Mapping */}
          {metadata.tone && (metadata.tone.description || metadata.tone.temperature !== undefined) && (
            <div className="bg-white/5 rounded-lg p-3 border border-white/10">
              <div className="flex items-center gap-2 mb-2">
                <Palette size={14} className="text-purple-400" />
                <span className="font-medium text-white/90">Tone Configuration</span>
              </div>
              <div className="space-y-1 text-white/70">
                {metadata.tone.description && (
                  <div className="flex items-center justify-between">
                    <span>Tone:</span>
                    <span className="font-medium capitalize">{metadata.tone.description}</span>
                  </div>
                )}
                {metadata.tone.temperature !== undefined && (
                  <div className="flex items-center justify-between">
                    <span>Temperature:</span>
                    <span className="font-medium">{metadata.tone.temperature.toFixed(2)}</span>
                  </div>
                )}
                {metadata.tone.safety_mode && (
                  <div className="flex items-center gap-2 mt-2 pt-2 border-t border-white/10">
                    <Shield size={12} className="text-yellow-400" />
                    <span className="text-yellow-400">Safety Mode Active</span>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* RAG Context */}
          {metadata.rag && (metadata.rag.context_retrieved !== undefined || metadata.rag.citation_count !== undefined) && (
            <div className="bg-white/5 rounded-lg p-3 border border-white/10">
              <div className="flex items-center gap-2 mb-2">
                <Search size={14} className="text-green-400" />
                <span className="font-medium text-white/90">Context Retrieval (RAG)</span>
              </div>
              <div className="space-y-1 text-white/70">
                <div className="flex items-center justify-between">
                  <span>Context Retrieved:</span>
                  <span className="font-medium">
                    {metadata.rag.context_retrieved ? (
                      <span className="text-green-400 flex items-center gap-1">
                        <CheckCircle size={12} />
                        Yes
                      </span>
                    ) : (
                      <span className="text-white/50">No</span>
                    )}
                  </span>
                </div>
                {metadata.rag.citation_count > 0 && (
                  <div className="flex items-center justify-between">
                    <span>Citations:</span>
                    <span className="font-medium">{metadata.rag.citation_count}</span>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Moderation */}
          {metadata.moderation && (metadata.moderation.flagged !== undefined || metadata.moderation.sensitive !== undefined) && (
            <div className="bg-white/5 rounded-lg p-3 border border-white/10">
              <div className="flex items-center gap-2 mb-2">
                <Shield size={14} className={metadata.moderation.flagged ? "text-red-400" : "text-green-400"} />
                <span className="font-medium text-white/90">Content Moderation</span>
              </div>
              <div className="space-y-1 text-white/70">
                <div className="flex items-center justify-between">
                  <span>Status:</span>
                  <span className={`font-medium ${metadata.moderation.flagged ? 'text-red-400' : 'text-green-400'}`}>
                    {metadata.moderation.flagged ? (
                      <span className="flex items-center gap-1">
                        <AlertTriangle size={12} />
                        Flagged
                      </span>
                    ) : (
                      <span className="flex items-center gap-1">
                        <CheckCircle size={12} />
                        Safe
                      </span>
                    )}
                  </span>
                </div>
                {metadata.moderation.severity && (
                  <div className="flex items-center justify-between">
                    <span>Severity:</span>
                    <span className="font-medium capitalize">{metadata.moderation.severity}</span>
                  </div>
                )}
                {metadata.moderation.categories && metadata.moderation.categories.length > 0 && (
                  <div className="mt-2 pt-2 border-t border-white/10">
                    <div className="text-white/60 mb-1">Categories:</div>
                    <div className="flex flex-wrap gap-1">
                      {metadata.moderation.categories.map((cat) => (
                        <span key={cat} className="px-2 py-0.5 bg-white/10 rounded text-xs capitalize">
                          {cat}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
                {metadata.moderation.crisis_type && (
                  <div className="mt-2 pt-2 border-t border-white/10">
                    <div className="flex items-center gap-2 text-yellow-400">
                      <AlertTriangle size={12} />
                      <span>Crisis Type: {metadata.moderation.crisis_type}</span>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Processing Info */}
          {metadata.processing && (metadata.processing.time_ms !== undefined || metadata.processing.tools_called) && (
            <div className="bg-white/5 rounded-lg p-3 border border-white/10">
              <div className="flex items-center gap-2 mb-2">
                <Clock size={14} className="text-cyan-400" />
                <span className="font-medium text-white/90">Processing</span>
              </div>
              <div className="space-y-1 text-white/70">
                {metadata.processing.time_ms !== undefined && (
                  <div className="flex items-center justify-between">
                    <span>Processing Time:</span>
                    <span className="font-medium">{metadata.processing.time_ms.toFixed(0)}ms</span>
                  </div>
                )}
                {metadata.processing.tools_called && metadata.processing.tools_called.length > 0 && (
                  <div className="mt-2 pt-2 border-t border-white/10">
                    <div className="text-white/60 mb-1">Tools Used:</div>
                    <div className="flex flex-wrap gap-1">
                      {metadata.processing.tools_called.map((tool) => (
                        <span key={tool} className="px-2 py-0.5 bg-white/10 rounded text-xs capitalize flex items-center gap-1">
                          <Settings size={10} />
                          {tool.replace('_', ' ')}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Policy Guard */}
          {metadata.policy && metadata.policy.filters_applied && (
            <div className="bg-white/5 rounded-lg p-3 border border-white/10">
              <div className="flex items-center gap-2 mb-2">
                <Shield size={14} className="text-orange-400" />
                <span className="font-medium text-white/90">Content Filtering</span>
              </div>
              <div className="space-y-1 text-white/70">
                <div className="flex items-center justify-between">
                  <span>Filters Applied:</span>
                  <span className="font-medium">{metadata.policy.filter_count || 0}</span>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

