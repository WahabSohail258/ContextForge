"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Search,
  Loader2,
  FileText,
  Hash,
  SlidersHorizontal,
  Image as ImageIcon,
  Zap,
} from "lucide-react";
import { useMutation } from "@tanstack/react-query";
import { searchApi, SearchResult } from "@/lib/api";
import { cn } from "@/lib/utils";

type SearchType = "hybrid" | "semantic";

export default function SearchPage() {
  const [query, setQuery] = useState("");
  const [topK, setTopK] = useState(10);
  const [searchType, setSearchType] = useState<SearchType>("hybrid");
  const [results, setResults] = useState<SearchResult[] | null>(null);

  const searchMutation = useMutation({
    mutationFn: (q: string) => {
      const fn = searchType === "hybrid" ? searchApi.hybrid : searchApi.semantic;
      return fn({ query: q, top_k: topK });
    },
    onSuccess: (data) => setResults(data.results),
  });

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (query.trim()) {
      searchMutation.mutate(query.trim());
    }
  };

  return (
    <div className="h-full overflow-y-auto">
      <div className="max-w-4xl mx-auto px-6 py-8">
        {/* Header */}
        <div className="mb-8">
          <h1 className="text-2xl font-bold text-[hsl(210_40%_96%)]">Semantic Search</h1>
          <p className="text-[hsl(215_20%_50%)] mt-1 text-sm">
            Search your knowledge base directly without a conversation
          </p>
        </div>

        {/* Search form */}
        <form onSubmit={handleSearch} className="mb-6">
          <div className="flex gap-3">
            <div className="flex-1 relative">
              <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-[hsl(215_20%_40%)]" />
              <input
                id="search-input"
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search for concepts, entities, topics…"
                className="w-full pl-11 pr-4 py-3.5 rounded-xl bg-[hsl(222_25%_12%)] border border-[hsl(217_32%_20%)] text-[hsl(210_40%_96%)] placeholder-[hsl(215_20%_38%)] focus:outline-none focus:border-[hsl(238_66%_58%)] focus:ring-2 focus:ring-[hsl(238_66%_58%/0.2)] transition-all"
              />
            </div>
            <button
              id="search-submit-btn"
              type="submit"
              disabled={!query.trim() || searchMutation.isPending}
              className="px-6 py-3.5 rounded-xl bg-[hsl(238_66%_58%)] hover:bg-[hsl(238_66%_52%)] text-white font-medium text-sm disabled:opacity-50 disabled:cursor-not-allowed transition-all flex items-center gap-2 glow-brand"
            >
              {searchMutation.isPending ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Search className="w-4 h-4" />
              )}
              Search
            </button>
          </div>

          {/* Options */}
          <div className="flex items-center gap-4 mt-3">
            <div className="flex items-center gap-2">
              <SlidersHorizontal className="w-3.5 h-3.5 text-[hsl(215_20%_45%)]" />
              <span className="text-xs text-[hsl(215_20%_45%)]">Search type:</span>
              <div className="flex gap-1 bg-[hsl(222_25%_12%)] rounded-lg p-0.5 border border-[hsl(217_32%_18%)]">
                {(["hybrid", "semantic"] as SearchType[]).map((t) => (
                  <button
                    key={t}
                    type="button"
                    onClick={() => setSearchType(t)}
                    className={cn(
                      "px-3 py-1 rounded-md text-xs font-medium transition-all capitalize",
                      searchType === t
                        ? "bg-[hsl(238_66%_58%)] text-white"
                        : "text-[hsl(215_20%_50%)] hover:text-[hsl(210_40%_90%)]"
                    )}
                  >
                    {t}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex items-center gap-2">
              <span className="text-xs text-[hsl(215_20%_45%)]">Top-K:</span>
              <select
                value={topK}
                onChange={(e) => setTopK(Number(e.target.value))}
                className="text-xs bg-[hsl(222_25%_12%)] border border-[hsl(217_32%_18%)] text-[hsl(210_40%_80%)] rounded-lg px-2 py-1 focus:outline-none focus:border-[hsl(238_66%_58%)]"
              >
                {[5, 10, 20, 50].map((n) => (
                  <option key={n} value={n}>{n}</option>
                ))}
              </select>
            </div>

            {results !== null && (
              <span className="text-xs text-[hsl(215_20%_45%)] ml-auto">
                {results.length} result{results.length !== 1 ? "s" : ""} ·{" "}
                <span className="capitalize">{searchType}</span> search
              </span>
            )}
          </div>
        </form>

        {/* Results */}
        {searchMutation.isPending ? (
          <div className="space-y-3">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-28 rounded-xl shimmer" />
            ))}
          </div>
        ) : results !== null && results.length === 0 ? (
          <div className="text-center py-16 text-[hsl(215_20%_40%)]">
            <Search className="w-10 h-10 mx-auto mb-3 opacity-30" />
            <p className="text-sm">No results found. Try different keywords or upload more documents.</p>
          </div>
        ) : results && (
          <AnimatePresence>
            <div className="space-y-3">
              {results.map((result, i) => (
                <SearchResultCard key={`${result.document_id}-${result.chunk_index}`} result={result} rank={i + 1} />
              ))}
            </div>
          </AnimatePresence>
        )}
      </div>
    </div>
  );
}

function SearchResultCard({ result, rank }: { result: SearchResult; rank: number }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: rank * 0.05 }}
      className="glass rounded-xl border border-[hsl(217_32%_20%)] p-4 hover:border-[hsl(238_66%_58%/0.3)] transition-all"
    >
      <div className="flex items-start gap-3">
        {/* Rank */}
        <span className="flex-shrink-0 w-6 h-6 rounded-lg bg-[hsl(238_66%_58%/0.12)] flex items-center justify-center text-xs font-mono text-[hsl(238_66%_68%)]">
          {rank}
        </span>

        <div className="flex-1 min-w-0">
          {/* Metadata */}
          <div className="flex items-center gap-3 mb-2 flex-wrap">
            <div className="flex items-center gap-1.5">
              {result.has_image ? (
                <ImageIcon className="w-3.5 h-3.5 text-[hsl(270_80%_65%)]" />
              ) : (
                <FileText className="w-3.5 h-3.5 text-[hsl(238_66%_68%)]" />
              )}
              <span className="text-xs font-medium text-[hsl(238_66%_78%)] truncate max-w-[200px]">
                {result.original_filename || result.filename}
              </span>
            </div>

            {result.page && (
              <span className="flex items-center gap-1 text-xs text-[hsl(215_20%_45%)]">
                <Hash className="w-2.5 h-2.5" />
                p.{result.page}
              </span>
            )}

            <span className="text-xs text-[hsl(215_20%_40%)] uppercase font-mono">.{result.file_type}</span>

            <span className="ml-auto flex items-center gap-1 text-xs">
              <Zap className="w-3 h-3" style={{
                color: result.score > 0.7 ? "hsl(152 70% 50%)" : result.score > 0.4 ? "hsl(38 92% 60%)" : "hsl(215 20% 50%)"
              }} />
              <span style={{
                color: result.score > 0.7 ? "hsl(152 70% 50%)" : result.score > 0.4 ? "hsl(38 92% 60%)" : "hsl(215 20% 50%)"
              }}>
                {Math.round(result.score * 100)}%
              </span>
            </span>
          </div>

          {/* Content */}
          <p className="text-sm text-[hsl(215_20%_65%)] leading-relaxed line-clamp-4">
            {result.chunk_text}
          </p>
        </div>
      </div>
    </motion.div>
  );
}
