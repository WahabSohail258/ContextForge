"use client";

import { useState, useCallback, useEffect } from "react";
import { useDropzone } from "react-dropzone";
import { motion, AnimatePresence } from "framer-motion";
import {
  Upload,
  FileText,
  Image,
  Presentation,
  File,
  Trash2,
  CheckCircle2,
  AlertCircle,
  Clock,
  Loader2,
  ChevronDown,
  Tag,
  BarChart2,
} from "lucide-react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { documentsApi, DocumentRecord } from "@/lib/api";
import { cn } from "@/lib/utils";
import { formatDistanceToNow, format } from "date-fns";

const FILE_TYPE_ICONS: Record<string, React.ElementType> = {
  pdf: FileText,
  docx: FileText,
  pptx: Presentation,
  txt: FileText,
  png: Image,
  jpg: Image,
  jpeg: Image,
  gif: Image,
  bmp: Image,
  tiff: Image,
};

const STATUS_CONFIG = {
  ready: { label: "Ready", color: "text-green-400", bg: "bg-green-400/10 border-green-400/20", icon: CheckCircle2 },
  processing: { label: "Processing", color: "text-amber-400", bg: "bg-amber-400/10 border-amber-400/20", icon: Loader2 },
  pending: { label: "Pending", color: "text-[hsl(215_20%_50%)]", bg: "bg-[hsl(217_32%_16%)] border-[hsl(217_32%_22%)]", icon: Clock },
  error: { label: "Error", color: "text-red-400", bg: "bg-red-400/10 border-red-400/20", icon: AlertCircle },
};

function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export default function DocumentsPage() {
  const queryClient = useQueryClient();
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [isUploading, setIsUploading] = useState(false);

  const { data: documents = [], isLoading } = useQuery({
    queryKey: ["documents"],
    queryFn: documentsApi.list,
    refetchInterval: (data) => {
      // Poll while any document is processing
      const hasProcessing = data?.state?.data?.some(
        (d: DocumentRecord) => d.status === "processing" || d.status === "pending"
      );
      return hasProcessing ? 3000 : false;
    },
  });

  const deleteMutation = useMutation({
    mutationFn: documentsApi.delete,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["documents"] });
      toast.success("Document deleted");
    },
    onError: () => toast.error("Failed to delete document"),
  });

  const onDrop = useCallback(
    async (acceptedFiles: File[]) => {
      if (!acceptedFiles.length) return;
      setIsUploading(true);
      setUploadProgress(0);

      try {
        const result = await documentsApi.upload(acceptedFiles, setUploadProgress);

        if (result.uploaded.length) {
          toast.success(`${result.uploaded.length} file(s) uploaded — processing in background`);
          queryClient.invalidateQueries({ queryKey: ["documents"] });
        }
        if (result.failed.length) {
          result.failed.forEach((f) => toast.error(`${f.filename}: ${f.reason}`));
        }
      } catch {
        toast.error("Upload failed");
      } finally {
        setIsUploading(false);
        setUploadProgress(0);
      }
    },
    [queryClient]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      "application/pdf": [".pdf"],
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [".docx"],
      "application/vnd.openxmlformats-officedocument.presentationml.presentation": [".pptx"],
      "text/plain": [".txt"],
      "image/*": [".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tiff"],
    },
    maxSize: 50 * 1024 * 1024,
    multiple: true,
  });

  return (
    <div className="h-full overflow-y-auto">
      <div className="max-w-5xl mx-auto px-6 py-8">
        {/* Header */}
        <div className="mb-8">
          <h1 className="text-2xl font-bold text-[hsl(210_40%_96%)]">Document Manager</h1>
          <p className="text-[hsl(215_20%_50%)] mt-1 text-sm">
            Upload and manage your knowledge base documents
          </p>
        </div>

        {/* Drop zone */}
        <div
          {...getRootProps()}
          className={cn(
            "relative border-2 border-dashed rounded-2xl p-10 text-center cursor-pointer transition-all duration-200 mb-8",
            isDragActive
              ? "border-[hsl(238_66%_58%)] bg-[hsl(238_66%_58%/0.08)]"
              : "border-[hsl(217_32%_22%)] hover:border-[hsl(238_66%_58%/0.5)] hover:bg-[hsl(238_66%_58%/0.04)]"
          )}
        >
          <input {...getInputProps()} id="file-upload-input" />

          <motion.div
            animate={isDragActive ? { scale: 1.05 } : { scale: 1 }}
            transition={{ type: "spring", stiffness: 300 }}
            className="flex flex-col items-center gap-4"
          >
            <div className={cn(
              "w-14 h-14 rounded-2xl flex items-center justify-center transition-all",
              isDragActive
                ? "bg-[hsl(238_66%_58%/0.2)] border border-[hsl(238_66%_58%/0.4)]"
                : "bg-[hsl(217_32%_16%)] border border-[hsl(217_32%_22%)]"
            )}>
              <Upload className={cn("w-6 h-6", isDragActive ? "text-[hsl(238_66%_68%)]" : "text-[hsl(215_20%_50%)]")} />
            </div>

            {isUploading ? (
              <div className="w-full max-w-xs">
                <p className="text-sm text-[hsl(215_20%_65%)] mb-2">Uploading…</p>
                <div className="h-2 rounded-full bg-[hsl(217_32%_18%)] overflow-hidden">
                  <motion.div
                    className="h-full rounded-full bg-[hsl(238_66%_58%)]"
                    animate={{ width: `${uploadProgress}%` }}
                    transition={{ duration: 0.3 }}
                  />
                </div>
                <p className="text-xs text-[hsl(215_20%_45%)] mt-1 text-right">{uploadProgress}%</p>
              </div>
            ) : (
              <>
                <div>
                  <p className="text-[hsl(210_40%_90%)] font-medium">
                    {isDragActive ? "Drop files here" : "Drag & drop files, or click to browse"}
                  </p>
                  <p className="text-xs text-[hsl(215_20%_45%)] mt-1">
                    PDF, DOCX, PPTX, TXT, PNG, JPG · Max 50MB per file
                  </p>
                </div>
                <div className="flex gap-2 flex-wrap justify-center">
                  {["PDF", "DOCX", "PPTX", "TXT", "Images"].map((type) => (
                    <span
                      key={type}
                      className="px-2 py-1 text-xs rounded-lg bg-[hsl(217_32%_16%)] text-[hsl(215_20%_55%)] border border-[hsl(217_32%_22%)]"
                    >
                      {type}
                    </span>
                  ))}
                </div>
              </>
            )}
          </motion.div>
        </div>

        {/* Document list */}
        <div>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-[hsl(215_20%_65%)] uppercase tracking-wider">
              {documents.length} document{documents.length !== 1 ? "s" : ""}
            </h2>
          </div>

          {isLoading ? (
            <div className="space-y-3">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-20 rounded-xl shimmer" />
              ))}
            </div>
          ) : documents.length === 0 ? (
            <div className="text-center py-16 text-[hsl(215_20%_40%)]">
              <FileText className="w-10 h-10 mx-auto mb-3 opacity-30" />
              <p className="text-sm">No documents yet. Upload your first document above.</p>
            </div>
          ) : (
            <div className="space-y-3">
              <AnimatePresence>
                {documents.map((doc) => (
                  <DocumentCard
                    key={doc.id}
                    doc={doc}
                    onDelete={() => deleteMutation.mutate(doc.id)}
                    isDeleting={deleteMutation.isPending}
                  />
                ))}
              </AnimatePresence>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function DocumentCard({
  doc,
  onDelete,
  isDeleting,
}: {
  doc: DocumentRecord;
  onDelete: () => void;
  isDeleting: boolean;
}) {
  const [expanded, setExpanded] = useState(false);
  const IconComp = FILE_TYPE_ICONS[doc.file_type] || File;
  const statusCfg = STATUS_CONFIG[doc.status] || STATUS_CONFIG.pending;
  const StatusIcon = statusCfg.icon;

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      className="glass rounded-xl border border-[hsl(217_32%_20%)] overflow-hidden"
    >
      <div className="flex items-center gap-4 p-4">
        {/* File icon */}
        <div className="flex-shrink-0 w-10 h-10 rounded-xl bg-[hsl(238_66%_58%/0.1)] border border-[hsl(238_66%_58%/0.2)] flex items-center justify-center">
          <IconComp className="w-5 h-5 text-[hsl(238_66%_68%)]" />
        </div>

        {/* Info */}
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium text-[hsl(210_40%_92%)] truncate">{doc.original_filename}</p>
          <div className="flex items-center gap-3 mt-0.5">
            <span className="text-xs text-[hsl(215_20%_45%)]">{formatBytes(doc.file_size)}</span>
            <span className="text-xs text-[hsl(215_20%_45%)]">
              {formatDistanceToNow(new Date(doc.created_at), { addSuffix: true })}
            </span>
            {doc.page_count > 0 && (
              <span className="text-xs text-[hsl(215_20%_45%)]">{doc.page_count} pages</span>
            )}
            {doc.chunk_count > 0 && (
              <span className="text-xs text-[hsl(215_20%_45%)]">{doc.chunk_count} chunks</span>
            )}
          </div>
        </div>

        {/* Badges */}
        <div className="flex items-center gap-2">
          {doc.has_images && (
            <span className="text-xs px-2 py-0.5 rounded-full bg-[hsl(238_66%_58%/0.1)] text-[hsl(238_66%_68%)] border border-[hsl(238_66%_58%/0.2)]">
              Images
            </span>
          )}
          {doc.ocr_applied && (
            <span className="text-xs px-2 py-0.5 rounded-full bg-[hsl(185_80%_60%/0.1)] text-[hsl(185_80%_60%)] border border-[hsl(185_80%_60%/0.2)]">
              OCR
            </span>
          )}
          {doc.compression_ratio > 0 && (
            <span className="text-xs px-2 py-0.5 rounded-full bg-[hsl(270_80%_65%/0.1)] text-[hsl(270_80%_65%)] border border-[hsl(270_80%_65%/0.2)]">
              -{Math.round(doc.compression_ratio * 100)}%
            </span>
          )}
        </div>

        {/* Status */}
        <div className={cn("flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-medium border", statusCfg.bg, statusCfg.color)}>
          <StatusIcon className={cn("w-3 h-3", doc.status === "processing" && "animate-spin")} />
          {statusCfg.label}
        </div>

        {/* Actions */}
        <div className="flex items-center gap-1">
          {doc.summary && (
            <button
              onClick={() => setExpanded(!expanded)}
              className="w-7 h-7 rounded-lg hover:bg-[hsl(217_32%_18%)] flex items-center justify-center text-[hsl(215_20%_50%)] transition-all"
            >
              <ChevronDown className={cn("w-4 h-4 transition-transform", expanded && "rotate-180")} />
            </button>
          )}
          <button
            id={`delete-doc-${doc.id}`}
            onClick={onDelete}
            disabled={isDeleting}
            className="w-7 h-7 rounded-lg hover:bg-red-400/10 flex items-center justify-center text-[hsl(215_20%_40%)] hover:text-red-400 transition-all"
          >
            <Trash2 className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Expanded summary */}
      <AnimatePresence>
        {expanded && doc.summary && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="border-t border-[hsl(217_32%_18%)] px-4 pb-4"
          >
            <p className="text-xs text-[hsl(215_20%_55%)] pt-3 leading-relaxed">{doc.summary}</p>
            {doc.keywords && doc.keywords.length > 0 && (
              <div className="flex flex-wrap gap-1.5 mt-2">
                {doc.keywords.slice(0, 8).map((kw) => (
                  <span
                    key={kw}
                    className="flex items-center gap-1 text-xs px-2 py-0.5 rounded-full bg-[hsl(217_32%_16%)] text-[hsl(215_20%_55%)] border border-[hsl(217_32%_22%)]"
                  >
                    <Tag className="w-2.5 h-2.5" />
                    {kw}
                  </span>
                ))}
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}
