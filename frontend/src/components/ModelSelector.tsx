/**
 * ModelSelector - Dynamic Groq model selector
 */
'use client';

import React, { useState, useEffect, useRef } from 'react';
import { ChevronDown } from 'lucide-react';
import axios from 'axios';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

interface Model {
  id: string;
  name: string;
  description?: string;
}

export default function ModelSelector() {
  const [models, setModels] = useState<Model[]>([]);
  const [currentModel, setCurrentModel] = useState<string>('llama-3.1-8b-instant');
  const [isOpen, setIsOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // Fetch current model from settings (for now, just use the default)
    // In the future, this could fetch from /v1/models/groq endpoint
    setModels([
      {
        id: 'llama-3.1-8b-instant',
        name: 'Llama 3.1 8B Instant',
        description: 'Fast and efficient model for real-time chat'
      },
      {
        id: 'llama-3.3-70b-versatile',
        name: 'Llama 3.3 70B Versatile',
        description: 'Most capable model for complex tasks (if available)'
      }
    ]);
  }, []);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const selectedModel = models.find(m => m.id === currentModel) || models[0];

  return (
    <div className="relative" ref={dropdownRef}>
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center justify-center gap-1 px-2 text-xs text-white border border-white/20 rounded cursor-pointer hover:bg-white/10 transition-colors"
        style={{ height: '28px', fontSize: '14px' }}
      >
        <span className="whitespace-nowrap">{selectedModel?.name || 'Llama 3.1 70B'}</span>
        <ChevronDown size={12} className={`transition-transform flex-shrink-0 ${isOpen ? 'rotate-180' : ''}`} />
      </button>
      
      {isOpen && (
        <div className="absolute bottom-full left-0 mb-2 bg-black border border-white/20 rounded-lg shadow-lg min-w-[200px] z-50">
          {models.map((model) => (
            <button
              key={model.id}
              onClick={() => {
                setCurrentModel(model.id);
                setIsOpen(false);
              }}
              className={`w-full text-left px-3 py-2 text-xs text-white hover:bg-white/10 transition-colors ${
                model.id === currentModel ? 'bg-white/10' : ''
              }`}
            >
              <div className="font-medium">{model.name}</div>
              {model.description && (
                <div className="text-gray-400 text-[10px] mt-0.5">{model.description}</div>
              )}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

