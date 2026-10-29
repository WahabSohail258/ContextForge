// src/lib/sse.ts — Server-Sent Events hook for streaming chat responses

import { useCallback, useRef, useState } from 'react';
import { getAccessToken } from './auth';
import type { Citation } from './api';

const API_BASE = process.env.NEXT_PUBLIC_API_URL || '';

export interface SSEStreamOptions {
  onToken: (token: string) => void;
  onDone: (data: {
    message_id: string;
    citations: Citation[];
    confidence_score: number;
    latency_ms: number;
  }) => void;
  onError: (error: string) => void;
  onStart: (data: { conversation_id: string }) => void;
}

export function useSSEStream() {
  const [isStreaming, setIsStreaming] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  const startStream = useCallback(
    async (
      payload: {
        message: string;
        conversation_id?: string;
        document_ids?: string[];
      },
      callbacks: SSEStreamOptions
    ) => {
      // Abort any existing stream
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      setIsStreaming(true);

      try {
        const token = getAccessToken();
        const response = await fetch(`${API_BASE}/api/v1/chat/stream`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            ...(token ? { Authorization: `Bearer ${token}` } : {}),
          },
          body: JSON.stringify(payload),
          signal: controller.signal,
        });

        if (!response.ok) {
          throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }

        const reader = response.body?.getReader();
        const decoder = new TextDecoder();

        if (!reader) {
          throw new Error('No response body reader');
        }

        let buffer = '';

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split('\n');
          buffer = lines.pop() || '';

          for (const line of lines) {
            if (line.startsWith('event: ')) {
              continue; // event type is handled in next iteration
            }
            if (line.startsWith('data: ')) {
              const rawData = line.slice(6);
              try {
                const parsed = JSON.parse(rawData);

                // Determine event type from the preceding event line
                if (parsed.token !== undefined) {
                  callbacks.onToken(parsed.token);
                } else if (parsed.conversation_id !== undefined && !parsed.message_id) {
                  callbacks.onStart(parsed);
                } else if (parsed.message_id !== undefined) {
                  callbacks.onDone(parsed);
                } else if (parsed.error !== undefined) {
                  callbacks.onError(parsed.error);
                }
              } catch {
                // Ignore parse errors for partial data
              }
            }
          }
        }
      } catch (err: unknown) {
        if (!(err instanceof DOMException && err.name === 'AbortError')) {
          callbacks.onError(err instanceof Error ? err.message : 'Stream error');
        }
      } finally {
        setIsStreaming(false);
      }
    },
    []
  );

  const stopStream = useCallback(() => {
    abortRef.current?.abort();
    setIsStreaming(false);
  }, []);

  return { startStream, stopStream, isStreaming };
}
