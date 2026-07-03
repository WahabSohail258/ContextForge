// src/lib/stores/chat.ts — Zustand store for chat state

import { create } from 'zustand';
import { ConversationRecord, MessageRecord, Citation, DocumentRecord } from '../api';

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  citations?: Citation[];
  confidence_score?: number;
  isStreaming?: boolean;
  created_at: string;
}

interface ChatStore {
  conversations: ConversationRecord[];
  activeConversationId: string | null;
  messages: ChatMessage[];
  isLoading: boolean;
  streamingContent: string;

  // Document-specific chat
  selectedDocumentIds: string[];
  setSelectedDocumentIds: (ids: string[]) => void;
  toggleDocumentSelection: (id: string) => void;
  clearDocumentSelection: () => void;

  setConversations: (convs: ConversationRecord[]) => void;
  addConversation: (conv: ConversationRecord) => void;
  removeConversation: (id: string) => void;
  setActiveConversation: (id: string | null) => void;
  setMessages: (messages: ChatMessage[]) => void;
  addMessage: (message: ChatMessage) => void;
  updateLastMessage: (content: string, final?: boolean, meta?: Partial<ChatMessage>) => void;
  setStreamingContent: (content: string) => void;
  appendStreamToken: (token: string) => void;
  setLoading: (loading: boolean) => void;
  clearMessages: () => void;
}

export const useChatStore = create<ChatStore>((set, get) => ({
  conversations: [],
  activeConversationId: null,
  messages: [],
  isLoading: false,
  streamingContent: '',
  selectedDocumentIds: [],

  setSelectedDocumentIds: (ids) => set({ selectedDocumentIds: ids }),

  toggleDocumentSelection: (id) =>
    set((state) => {
      const already = state.selectedDocumentIds.includes(id);
      return {
        selectedDocumentIds: already
          ? state.selectedDocumentIds.filter((d) => d !== id)
          : [...state.selectedDocumentIds, id],
      };
    }),

  clearDocumentSelection: () => set({ selectedDocumentIds: [] }),

  setConversations: (convs) => set({ conversations: convs }),

  addConversation: (conv) =>
    set((state) => ({ conversations: [conv, ...state.conversations] })),

  removeConversation: (id) =>
    set((state) => ({
      conversations: state.conversations.filter((c) => c.id !== id),
      activeConversationId: state.activeConversationId === id ? null : state.activeConversationId,
      messages: state.activeConversationId === id ? [] : state.messages,
    })),

  setActiveConversation: (id) => set({ activeConversationId: id, messages: [], streamingContent: '' }),

  setMessages: (messages) => set({ messages }),

  addMessage: (message) =>
    set((state) => ({ messages: [...state.messages, message] })),

  updateLastMessage: (content, final = false, meta = {}) =>
    set((state) => {
      const messages = [...state.messages];
      const lastIdx = messages.length - 1;
      if (lastIdx >= 0 && messages[lastIdx].role === 'assistant') {
        messages[lastIdx] = {
          ...messages[lastIdx],
          content,
          isStreaming: !final,
          ...meta,
        };
      }
      return { messages, streamingContent: final ? '' : content };
    }),

  setStreamingContent: (content) => set({ streamingContent: content }),

  appendStreamToken: (token) =>
    set((state) => {
      const newContent = state.streamingContent + token;
      const messages = [...state.messages];
      const lastIdx = messages.length - 1;
      if (lastIdx >= 0 && messages[lastIdx].role === 'assistant') {
        messages[lastIdx] = { ...messages[lastIdx], content: newContent };
      }
      return { streamingContent: newContent, messages };
    }),

  setLoading: (loading) => set({ isLoading: loading }),

  clearMessages: () => set({ messages: [], streamingContent: '' }),
}));
