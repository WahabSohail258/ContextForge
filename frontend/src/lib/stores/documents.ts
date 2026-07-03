// src/lib/stores/documents.ts — Zustand store for document state

import { create } from 'zustand';
import { DocumentRecord } from '../api';

interface UploadItem {
  file: File;
  progress: number;
  status: 'pending' | 'uploading' | 'done' | 'error';
  error?: string;
}

interface DocumentStore {
  documents: DocumentRecord[];
  uploadQueue: UploadItem[];
  isLoading: boolean;

  setDocuments: (docs: DocumentRecord[]) => void;
  addDocuments: (docs: DocumentRecord[]) => void;
  updateDocument: (id: string, update: Partial<DocumentRecord>) => void;
  removeDocument: (id: string) => void;
  addToUploadQueue: (files: File[]) => void;
  updateUploadProgress: (index: number, progress: number) => void;
  markUploadDone: (index: number) => void;
  markUploadError: (index: number, error: string) => void;
  clearUploadQueue: () => void;
  setLoading: (loading: boolean) => void;
}

export const useDocumentStore = create<DocumentStore>((set) => ({
  documents: [],
  uploadQueue: [],
  isLoading: false,

  setDocuments: (docs) => set({ documents: docs }),

  addDocuments: (docs) =>
    set((state) => ({
      documents: [
        ...docs.filter((d) => !state.documents.find((e) => e.id === d.id)),
        ...state.documents,
      ],
    })),

  updateDocument: (id, update) =>
    set((state) => ({
      documents: state.documents.map((d) => (d.id === id ? { ...d, ...update } : d)),
    })),

  removeDocument: (id) =>
    set((state) => ({
      documents: state.documents.filter((d) => d.id !== id),
    })),

  addToUploadQueue: (files) =>
    set((state) => ({
      uploadQueue: [
        ...state.uploadQueue,
        ...files.map((f) => ({ file: f, progress: 0, status: 'pending' as const })),
      ],
    })),

  updateUploadProgress: (index, progress) =>
    set((state) => {
      const queue = [...state.uploadQueue];
      if (queue[index]) {
        queue[index] = { ...queue[index], progress, status: 'uploading' };
      }
      return { uploadQueue: queue };
    }),

  markUploadDone: (index) =>
    set((state) => {
      const queue = [...state.uploadQueue];
      if (queue[index]) {
        queue[index] = { ...queue[index], progress: 100, status: 'done' };
      }
      return { uploadQueue: queue };
    }),

  markUploadError: (index, error) =>
    set((state) => {
      const queue = [...state.uploadQueue];
      if (queue[index]) {
        queue[index] = { ...queue[index], status: 'error', error };
      }
      return { uploadQueue: queue };
    }),

  clearUploadQueue: () => set({ uploadQueue: [] }),

  setLoading: (loading) => set({ isLoading: loading }),
}));
