"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { BookOpen, ChevronDown, ChevronUp, ExternalLink, FileText, Hash } from "lucide-react";
import { Citation } from "@/lib/api";
import { cn } from "@/lib/utils";

interface CitationListProps {
  citations: Citation[];
}

export function CitationList({ citations }: CitationListProps) {
  const [expanded, setExpanded] = useState(false);
  const shown = expanded ? citations : citations.slice(0, 2);

  return (
    <div className="rounded-xl border border-[hsl(217_32%_20%)] bg-[hsl(222_25%_11%)] overflow-hidden">
      {/* Header */}
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center justify-between px-3 py-2 text-xs text-[hsl(215_20%_50%)] hover:bg-[hsl(217_32%_16%)] transition-colors"
      >
        <span className="flex items-center gap-1.5">
          <BookOpen className="w-3.5 h-3.5 text-[hsl(238_66%_58%)]" />
          {citations.length} source{citations.length !== 1 ? "s" : ""}
        </span>
        {citations.length > 2 && (
          <span className="flex items-center gap-0.5">
            {expanded ? "Show less" : `+${citations.length - 2} more`}
            {expanded ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
          </span>
        )}
      </button>

      {/* Citation items */}
      <div className="divide-y divide-[hsl(217_32%_16%)]">
        <AnimatePresence initial={false}>
          {shown.map((citation, i) => (
            <motion.div
              key={`${citation.document_id}-${citation.page}-${i}`}
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
              transition={{ duration: 0.2 }}
              className="px-3 py-2.5"
            >
              <div className="flex items-start gap-2">
                <FileText className="w-3.5 h-3.5 text-[hsl(238_66%_58%)] flex-shrink-0 mt-0.5" />
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-xs font-medium text-[hsl(238_66%_78%)] truncate">
                      {citation.original_filename || citation.filename}
                    </span>
                    <span className="flex-shrink-0 flex items-center gap-1 text-xs text-[hsl(215_20%_40%)]">
                      <Hash className="w-2.5 h-2.5" />
                      p.{citation.page}
                    </span>
                    <span
                      className={cn(
                        "flex-shrink-0 text-xs px-1.5 py-0.5 rounded-full",
                        citation.score > 0.8
                          ? "bg-green-500/15 text-green-400"
                          : citation.score > 0.5
                          ? "bg-amber-500/15 text-amber-400"
                          : "bg-[hsl(217_32%_20%)] text-[hsl(215_20%_50%)]"
                      )}
                    >
                      {Math.round(citation.score * 100)}%
                    </span>
                  </div>
                  <p className="text-xs text-[hsl(215_20%_50%)] line-clamp-2 leading-relaxed">
                    {citation.chunk}
                  </p>
                </div>
              </div>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </div>
  );
}
