"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Send,
  StopCircle,
  Bot,
  User,
  Brain,
  Sparkles,
  FileText,
  AlertCircle,
  Paperclip,
  Loader2,
  ChevronDown,
  ChevronUp,
  CheckCircle2,
  Clock,
  X,
  BookOpen,
  Globe,
  File,
  Image,
  Presentation,
} from "lucide-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { useChatStore, ChatMessage } from "@/lib/stores/chat";
import { useSSEStream } from "@/lib/sse";
import { chatApi, documentsApi, Citation, DocumentRecord } from "@/lib/api";
import { cn } from "@/lib/utils";
import { CitationList } from "./CitationList";
import { formatDistanceToNow } from "date-fns";

// ── File type icons ────────────────────────────────────────────────────────────
const FILE_ICONS: Record<string, React.ElementType> = {
  pdf: FileText,
  docx: FileText,
  pptx: Presentation,
  txt: FileText,
  png: Image,
  jpg: Image,
  jpeg: Image,
};

const STATUS_DOT: Record<string, string> = {
  ready: "bg-green-400",
  processing: "bg-amber-400 animate-pulse",
  pending: "bg-slate-500 animate-pulse",
  error: "bg-red-400",
};

// ── Welcome prompts (shown when no messages yet) ───────────────────────────────
const WELCOME_PROMPTS = [
  "Summarize the key points of this document",
  "What are the main topics covered?",
  "Extract all dates and timeline information",
  "List any conclusions or recommendations",
];

// ── Document Selector Panel ────────────────────────────────────────────────────
function DocumentSelector({
  documents,
  selectedIds,
  onToggle,
  onClear,
  isOpen,
  onToggleOpen,
}: {
  documents: DocumentRecord[];
  selectedIds: string[];
  onToggle: (id: string) => void;
  onClear: () => void;
  isOpen: boolean;
  onToggleOpen: () => void;
}) {
  const readyDocs = documents.filter((d) => d.status === "ready");
  const selectedDocs = documents.filter((d) => selectedIds.includes(d.id));

  return (
    <div className="border-b border-[hsl(217_32%_16%)] bg-[hsl(222_25%_8%)]">
      {/* Collapsed bar */}
      <button
        onClick={onToggleOpen}
        className="w-full flex items-center gap-3 px-4 py-2.5 hover:bg-[hsl(217_32%_12%)] transition-colors text-left"
      >
        <div className="flex items-center gap-2 flex-1 min-w-0">
          <BookOpen className="w-3.5 h-3.5 text-[hsl(238_66%_68%)] flex-shrink-0" />
          <span className="text-xs font-semibold text-[hsl(215_20%_55%)] uppercase tracking-wider">
            Document Scope
          </span>
          {selectedIds.length === 0 ? (
            <span className="text-xs px-2 py-0.5 rounded-full bg-[hsl(217_32%_16%)] text-[hsl(215_20%_45%)] border border-[hsl(217_32%_22%)]">
              All documents
            </span>
          ) : (
            <span className="text-xs px-2 py-0.5 rounded-full bg-[hsl(238_66%_58%/0.15)] text-[hsl(238_66%_70%)] border border-[hsl(238_66%_58%/0.3)]">
              {selectedIds.length} selected
            </span>
          )}
          {selectedDocs.length > 0 && !isOpen && (
            <div className="flex gap-1 overflow-hidden">
              {selectedDocs.slice(0, 2).map((d) => (
                <span
                  key={d.id}
                  className="text-xs px-1.5 py-0.5 rounded bg-[hsl(238_66%_58%/0.1)] text-[hsl(238_66%_68%)] truncate max-w-[120px]"
                >
                  {d.original_filename}
                </span>
              ))}
              {selectedDocs.length > 2 && (
                <span className="text-xs text-[hsl(215_20%_45%)]">
                  +{selectedDocs.length - 2} more
                </span>
              )}
            </div>
          )}
        </div>
        <div className="flex items-center gap-2 flex-shrink-0">
          {selectedIds.length > 0 && (
            <button
              onClick={(e) => { e.stopPropagation(); onClear(); }}
              className="text-xs text-[hsl(215_20%_40%)] hover:text-red-400 transition-colors px-1.5 py-0.5 rounded hover:bg-red-400/10"
            >
              Clear
            </button>
          )}
          {isOpen ? (
            <ChevronUp className="w-3.5 h-3.5 text-[hsl(215_20%_45%)]" />
          ) : (
            <ChevronDown className="w-3.5 h-3.5 text-[hsl(215_20%_45%)]" />
          )}
        </div>
      </button>

      {/* Expanded panel */}
      <AnimatePresence>
        {isOpen && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.18 }}
            className="overflow-hidden"
          >
            <div className="px-4 pb-3 pt-1">
              {documents.length === 0 ? (
                <p className="text-xs text-[hsl(215_20%_40%)] py-2">
                  No documents uploaded yet. Use the paperclip button or the Documents page to upload.
                </p>
              ) : (
                <>
                  <p className="text-xs text-[hsl(215_20%_40%)] mb-2">
                    Select one or more documents to restrict the answer to their content. Leave all unselected to search across everything.
                  </p>
                  <div className="flex flex-wrap gap-2 max-h-36 overflow-y-auto">
                    {documents.map((doc) => {
                      const isSelected = selectedIds.includes(doc.id);
                      const isReady = doc.status === "ready";
                      const IconComp = FILE_ICONS[doc.file_type] || File;
                      return (
                        <button
                          key={doc.id}
                          onClick={() => isReady && onToggle(doc.id)}
                          disabled={!isReady}
                          title={!isReady ? `${doc.original_filename} (${doc.status})` : doc.original_filename}
                          className={cn(
                            "flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border text-xs transition-all",
                            isSelected
                              ? "bg-[hsl(238_66%_58%/0.15)] border-[hsl(238_66%_58%/0.4)] text-[hsl(238_66%_70%)]"
                              : isReady
                              ? "bg-[hsl(217_32%_14%)] border-[hsl(217_32%_22%)] text-[hsl(215_20%_60%)] hover:border-[hsl(238_66%_58%/0.3)] hover:text-[hsl(210_40%_85%)]"
                              : "bg-[hsl(217_32%_12%)] border-[hsl(217_32%_18%)] text-[hsl(215_20%_35%)] cursor-not-allowed opacity-60"
                          )}
                        >
                          <div className={cn("w-1.5 h-1.5 rounded-full flex-shrink-0", STATUS_DOT[doc.status] || "bg-slate-500")} />
                          <IconComp className="w-3 h-3 flex-shrink-0" />
                          <span className="max-w-[140px] truncate">{doc.original_filename}</span>
                          {isSelected && (
                            <CheckCircle2 className="w-3 h-3 flex-shrink-0 text-[hsl(238_66%_68%)]" />
                          )}
                        </button>
                      );
                    })}
                  </div>
                  {readyDocs.length < documents.length && (
                    <p className="text-xs text-[hsl(215_20%_35%)] mt-2">
                      {documents.length - readyDocs.length} document(s) still processing — they'll be available once ready.
                    </p>
                  )}
                </>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

// ── Main ChatInterface ─────────────────────────────────────────────────────────
export function ChatInterface() {
  const [input, setInput] = useState("");
  const [selectorOpen, setSelectorOpen] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const queryClient = useQueryClient();
  const [isUploading, setIsUploading] = useState(false);

  // Chat store
  const {
    messages,
    activeConversationId,
    isLoading,
    setLoading,
    addMessage,
    appendStreamToken,
    updateLastMessage,
    streamingContent,
    selectedDocumentIds,
    toggleDocumentSelection,
    clearDocumentSelection,
  } = useChatStore();

  const { startStream, stopStream, isStreaming } = useSSEStream();

  // Fetch all documents for the selector
  const { data: documents = [] } = useQuery({
    queryKey: ["documents"],
    queryFn: documentsApi.list,
    refetchInterval: (data) => {
      const hasProcessing = data?.state?.data?.some(
        (d: DocumentRecord) => d.status === "processing" || d.status === "pending"
      );
      return hasProcessing ? 3000 : false;
    },
  });

  // Auto-scroll to bottom
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingContent]);

  // Load conversation messages when active conversation changes
  const { data: convDetail } = useQuery({
    queryKey: ["conversation", activeConversationId],
    queryFn: () =>
      activeConversationId ? chatApi.getConversation(activeConversationId) : null,
    enabled: !!activeConversationId,
  });

  useEffect(() => {
    if (convDetail?.messages) {
      const msgs: ChatMessage[] = convDetail.messages.map((m) => ({
        id: m.id,
        role: m.role as "user" | "assistant",
        content: m.content,
        citations: m.citations as Citation[] | undefined,
        created_at: m.created_at,
      }));
      useChatStore.getState().setMessages(msgs);
    }
  }, [convDetail]);

  // File upload via paperclip
  const handleUploadClick = () => fileInputRef.current?.click();

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;
    setIsUploading(true);
    const toastId = toast.loading(`Uploading ${files.length} document(s)...`);
    try {
      const result = await documentsApi.upload(Array.from(files));
      if (result.uploaded.length > 0) {
        toast.success(
          `Uploaded ${result.uploaded.length} document(s). Processing in background…`,
          { id: toastId }
        );
        queryClient.invalidateQueries({ queryKey: ["documents"] });
        // Auto-open selector so user can see their new doc
        setSelectorOpen(true);
      }
      result.failed.forEach((f) => toast.error(`${f.filename}: ${f.reason}`));
    } catch {
      toast.error("Upload failed.", { id: toastId });
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  // Auto-resize textarea
  const handleInputChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInput(e.target.value);
    e.target.style.height = "auto";
    e.target.style.height = Math.min(e.target.scrollHeight, 200) + "px";
  };

  const handleSend = useCallback(async () => {
    const message = input.trim();
    if (!message || isStreaming) return;

    setInput("");
    if (textareaRef.current) textareaRef.current.style.height = "auto";

    // Add user message
    const userMsg: ChatMessage = {
      id: `user-${Date.now()}`,
      role: "user",
      content: message,
      created_at: new Date().toISOString(),
    };
    addMessage(userMsg);

    // Add placeholder assistant message
    const assistantMsg: ChatMessage = {
      id: `assistant-${Date.now()}`,
      role: "assistant",
      content: "",
      isStreaming: true,
      created_at: new Date().toISOString(),
    };
    addMessage(assistantMsg);
    setLoading(true);

    let streamingText = "";

    await startStream(
      {
        message,
        conversation_id: activeConversationId || undefined,
        document_ids: selectedDocumentIds.length > 0 ? selectedDocumentIds : undefined,
      },
      {
        onStart: (data) => {
          if (!activeConversationId) {
            useChatStore.getState().setActiveConversation(data.conversation_id);
          }
        },
        onToken: (token) => {
          streamingText += token;
          appendStreamToken(token);
        },
        onDone: (data) => {
          updateLastMessage(streamingText, true, {
            id: data.message_id,
            citations: data.citations,
            confidence_score: data.confidence_score,
            isStreaming: false,
          });
          setLoading(false);
        },
        onError: (error) => {
          updateLastMessage(`Error: ${error}`, true);
          setLoading(false);
          toast.error(`Chat error: ${error}`);
        },
      }
    );
  }, [
    input,
    isStreaming,
    activeConversationId,
    selectedDocumentIds,
    addMessage,
    appendStreamToken,
    updateLastMessage,
    setLoading,
    startStream,
  ]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const isEmpty = messages.length === 0;

  // Names of selected documents for context header
  const selectedDocNames = (documents as DocumentRecord[])
    .filter((d) => selectedDocumentIds.includes(d.id))
    .map((d) => d.original_filename);

  return (
    <div className="flex flex-col h-full">
      {/* Document scope selector */}
      <DocumentSelector
        documents={documents as DocumentRecord[]}
        selectedIds={selectedDocumentIds}
        onToggle={toggleDocumentSelection}
        onClear={clearDocumentSelection}
        isOpen={selectorOpen}
        onToggleOpen={() => setSelectorOpen((v) => !v)}
      />

      {/* Messages area */}
      <div className="flex-1 overflow-y-auto">
        {isEmpty ? (
          /* Welcome screen */
          <div className="flex flex-col items-center justify-center h-full px-4 py-12">
            <motion.div
              initial={{ scale: 0.8, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              transition={{ type: "spring", duration: 0.5 }}
              className="w-20 h-20 rounded-3xl bg-[hsl(238_66%_58%/0.12)] border border-[hsl(238_66%_58%/0.25)] flex items-center justify-center mb-6 glow-brand"
            >
              <Brain className="w-10 h-10 text-[hsl(238_66%_68%)]" />
            </motion.div>

            <motion.h2
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.1 }}
              className="text-2xl font-bold gradient-text mb-2"
            >
              {selectedDocNames.length === 1
                ? selectedDocNames[0]
                : selectedDocNames.length > 1
                ? `${selectedDocNames.length} Documents Selected`
                : "RAG Research Assistant"}
            </motion.h2>

            <motion.p
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.15 }}
              className="text-[hsl(215_20%_50%)] text-center max-w-md mb-3"
            >
              {selectedDocumentIds.length > 0
                ? `Answers will be drawn exclusively from the selected document${selectedDocumentIds.length > 1 ? "s" : ""}.`
                : "Upload a document and ask questions — or select a document above to focus the search."}
            </motion.p>

            {/* Scope badge */}
            <motion.div
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.18 }}
              className="flex items-center gap-2 mb-8"
            >
              {selectedDocumentIds.length === 0 ? (
                <span className="flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-full bg-[hsl(217_32%_16%)] text-[hsl(215_20%_50%)] border border-[hsl(217_32%_22%)]">
                  <Globe className="w-3 h-3" />
                  Searching all documents
                </span>
              ) : (
                <button
                  onClick={() => setSelectorOpen(true)}
                  className="flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-full bg-[hsl(238_66%_58%/0.12)] text-[hsl(238_66%_70%)] border border-[hsl(238_66%_58%/0.3)] hover:bg-[hsl(238_66%_58%/0.18)] transition-colors"
                >
                  <BookOpen className="w-3 h-3" />
                  {selectedDocumentIds.length} document{selectedDocumentIds.length > 1 ? "s" : ""} selected — change
                </button>
              )}
            </motion.div>

            {/* Quick prompts */}
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.2 }}
              className="grid grid-cols-1 sm:grid-cols-2 gap-3 w-full max-w-2xl"
            >
              {WELCOME_PROMPTS.map((prompt, i) => (
                <button
                  key={i}
                  onClick={() => {
                    setInput(prompt);
                    textareaRef.current?.focus();
                  }}
                  className="glass rounded-xl px-4 py-3 text-sm text-left text-[hsl(215_20%_65%)] hover:text-[hsl(210_40%_90%)] hover:border-[hsl(238_66%_58%/0.4)] transition-all group"
                >
                  <Sparkles className="w-3.5 h-3.5 inline mr-2 text-[hsl(238_66%_58%)] group-hover:text-[hsl(238_66%_68%)] transition-colors" />
                  {prompt}
                </button>
              ))}
            </motion.div>
          </div>
        ) : (
          /* Message list */
          <div className="max-w-4xl mx-auto px-4 py-6 space-y-6">
            {/* Active scope banner (only when scoped) */}
            {selectedDocumentIds.length > 0 && (
              <motion.div
                initial={{ opacity: 0, y: -4 }}
                animate={{ opacity: 1, y: 0 }}
                className="flex items-center justify-between px-3 py-2 rounded-xl bg-[hsl(238_66%_58%/0.07)] border border-[hsl(238_66%_58%/0.2)] text-xs"
              >
                <span className="flex items-center gap-1.5 text-[hsl(238_66%_68%)]">
                  <BookOpen className="w-3 h-3" />
                  Scoped to:{" "}
                  <span className="font-medium">
                    {selectedDocNames.slice(0, 2).join(", ")}
                    {selectedDocNames.length > 2 && ` +${selectedDocNames.length - 2} more`}
                  </span>
                </span>
                <button
                  onClick={clearDocumentSelection}
                  className="flex items-center gap-1 text-[hsl(215_20%_45%)] hover:text-[hsl(215_20%_70%)] transition-colors"
                >
                  <X className="w-3 h-3" />
                  Remove scope
                </button>
              </motion.div>
            )}

            <AnimatePresence initial={false}>
              {messages.map((message) => (
                <MessageBubble key={message.id} message={message} />
              ))}
            </AnimatePresence>
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* Input area */}
      <div className="border-t border-[hsl(217_32%_16%)] p-4 bg-[hsl(222_25%_9%)]">
        <div className="max-w-4xl mx-auto">
          {/* Scope indicator above input */}
          {selectedDocumentIds.length > 0 && (
            <div className="flex items-center gap-1.5 mb-2 px-1">
              <BookOpen className="w-3 h-3 text-[hsl(238_66%_58%)]" />
              <span className="text-xs text-[hsl(238_66%_65%)]">
                Asking about: {selectedDocNames.slice(0, 2).join(", ")}
                {selectedDocNames.length > 2 && ` +${selectedDocNames.length - 2}`}
              </span>
              <button
                onClick={clearDocumentSelection}
                className="ml-auto text-xs text-[hsl(215_20%_40%)] hover:text-[hsl(215_20%_65%)] transition-colors flex items-center gap-0.5"
              >
                <X className="w-2.5 h-2.5" />
                Clear
              </button>
            </div>
          )}

          <div className="relative glass rounded-2xl border border-[hsl(217_32%_22%)] focus-within:border-[hsl(238_66%_58%/0.5)] transition-all">
            <input
              type="file"
              ref={fileInputRef}
              onChange={handleFileUpload}
              multiple
              accept=".pdf,.docx,.pptx,.txt,.png,.jpg,.jpeg,.gif,.bmp,.tiff"
              className="hidden"
            />

            <button
              type="button"
              id="chat-attach-btn"
              onClick={handleUploadClick}
              disabled={isUploading}
              title="Upload document"
              className="absolute left-3 bottom-3 w-9 h-9 rounded-xl hover:bg-[hsl(217_32%_18%)] flex items-center justify-center text-[hsl(215_20%_50%)] hover:text-[hsl(210_40%_90%)] transition-all disabled:opacity-50"
            >
              {isUploading ? (
                <Loader2 className="w-4 h-4 animate-spin text-[hsl(238_66%_68%)]" />
              ) : (
                <Paperclip className="w-4 h-4" />
              )}
            </button>

            <textarea
              ref={textareaRef}
              id="chat-input"
              value={input}
              onChange={handleInputChange}
              onKeyDown={handleKeyDown}
              placeholder={
                selectedDocumentIds.length > 0
                  ? `Ask about ${selectedDocNames[0]}${selectedDocNames.length > 1 ? ` and ${selectedDocNames.length - 1} more` : ""}…`
                  : "Ask anything about your documents… (Shift+Enter for new line)"
              }
              rows={1}
              className="w-full pl-14 pr-14 py-4 bg-transparent text-[hsl(210_40%_96%)] placeholder-[hsl(215_20%_38%)] resize-none focus:outline-none text-sm leading-relaxed"
              style={{ maxHeight: "200px" }}
            />

            <div className="absolute right-3 bottom-3">
              {isStreaming ? (
                <button
                  id="stop-stream-btn"
                  onClick={stopStream}
                  className="w-9 h-9 rounded-xl bg-red-500/20 border border-red-500/30 flex items-center justify-center text-red-400 hover:bg-red-500/30 transition-all"
                >
                  <StopCircle className="w-4 h-4" />
                </button>
              ) : (
                <button
                  id="send-message-btn"
                  onClick={handleSend}
                  disabled={!input.trim() || isLoading}
                  className={cn(
                    "w-9 h-9 rounded-xl flex items-center justify-center transition-all",
                    input.trim() && !isLoading
                      ? "bg-[hsl(238_66%_58%)] hover:bg-[hsl(238_66%_52%)] text-white glow-brand"
                      : "bg-[hsl(217_32%_18%)] text-[hsl(215_20%_40%)] cursor-not-allowed"
                  )}
                >
                  <Send className="w-4 h-4" />
                </button>
              )}
            </div>
          </div>

          <p className="text-xs text-[hsl(215_20%_35%)] text-center mt-2">
            {selectedDocumentIds.length > 0
              ? "Answers are limited to the selected document(s) · Multi-agent RAG"
              : "Responses are grounded in your uploaded documents via multi-agent RAG"}
          </p>
        </div>
      </div>
    </div>
  );
}

// ── MessageBubble ─────────────────────────────────────────────────────────────

function MessageBubble({ message }: { message: ChatMessage }) {
  const isUser = message.role === "user";

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      className={cn("flex gap-3", isUser && "flex-row-reverse")}
    >
      {/* Avatar */}
      <div
        className={cn(
          "flex-shrink-0 w-8 h-8 rounded-xl flex items-center justify-center",
          isUser
            ? "bg-[hsl(238_66%_58%/0.2)] border border-[hsl(238_66%_58%/0.3)]"
            : "bg-[hsl(217_32%_16%)] border border-[hsl(217_32%_22%)]"
        )}
      >
        {isUser ? (
          <User className="w-4 h-4 text-[hsl(238_66%_68%)]" />
        ) : (
          <Bot className="w-4 h-4 text-[hsl(185_80%_60%)]" />
        )}
      </div>

      {/* Content */}
      <div className={cn("flex-1 max-w-[85%]", isUser && "items-end flex flex-col")}>
        <div
          className={cn(
            "px-4 py-3 rounded-2xl text-sm leading-relaxed",
            isUser
              ? "message-user text-white"
              : "message-assistant text-[hsl(210_40%_92%)]"
          )}
        >
          {isUser ? (
            <p className="whitespace-pre-wrap">{message.content}</p>
          ) : (
            <div
              className={cn(
                "prose prose-sm prose-invert max-w-none",
                message.isStreaming && !message.content && "typing-cursor"
              )}
            >
              {message.content ? (
                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                  {message.content}
                </ReactMarkdown>
              ) : message.isStreaming ? (
                <span className="typing-cursor" />
              ) : null}
            </div>
          )}
        </div>

        {/* Citations */}
        {!isUser && message.citations && message.citations.length > 0 && (
          <div className="mt-2 w-full">
            <CitationList citations={message.citations} />
          </div>
        )}

        {/* Confidence */}
        {!isUser && message.confidence_score !== undefined && (
          <div className="mt-1.5 flex items-center gap-1.5">
            <div className="h-1 w-20 rounded-full bg-[hsl(217_32%_18%)] overflow-hidden">
              <div
                className="h-full rounded-full transition-all"
                style={{
                  width: `${(message.confidence_score || 0) * 100}%`,
                  background:
                    (message.confidence_score || 0) > 0.7
                      ? "hsl(152 70% 50%)"
                      : (message.confidence_score || 0) > 0.4
                      ? "hsl(38 92% 60%)"
                      : "hsl(0 72% 51%)",
                }}
              />
            </div>
            <span className="text-xs text-[hsl(215_20%_40%)]">
              {Math.round((message.confidence_score || 0) * 100)}% confidence
            </span>
          </div>
        )}
      </div>
    </motion.div>
  );
}
