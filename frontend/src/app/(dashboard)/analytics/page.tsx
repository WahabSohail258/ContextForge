"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import {
  BarChart3,
  Zap,
  FileText,
  MessageSquare,
  Layers,
  TrendingDown,
  Target,
  Clock,
} from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import {
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from "recharts";
import { analyticsApi, type AnalyticsDashboard } from "@/lib/api";
import { format, parseISO } from "date-fns";

type MetricCard = {
  key: keyof AnalyticsDashboard["summary"];
  label: string;
  icon: React.ElementType;
  color: string;
  suffix?: string;
  round?: number;
  multiply?: number;
};

const METRIC_CARDS: MetricCard[] = [
  { key: "total_queries", label: "Total Queries", icon: MessageSquare, color: "hsl(238 66% 68%)" },
  { key: "total_documents", label: "Documents", icon: FileText, color: "hsl(185 80% 60%)" },
  { key: "avg_latency_ms", label: "Avg Latency", icon: Clock, suffix: "ms", color: "hsl(38 92% 60%)", round: 0 },
  { key: "avg_confidence_score", label: "Avg Confidence", icon: Target, suffix: "%", color: "hsl(152 70% 50%)", round: 0, multiply: 100 },
  { key: "avg_compression_ratio", label: "Avg Compression", icon: TrendingDown, suffix: "%", color: "hsl(270 80% 65%)", round: 0, multiply: 100 },
  { key: "total_output_tokens", label: "Output Tokens", icon: Layers, color: "hsl(0 72% 65%)" },
];

const CONFIDENCE_COLORS = [
  "hsl(0 72% 51%)",
  "hsl(38 92% 60%)",
  "hsl(185 80% 60%)",
  "hsl(152 70% 50%)",
  "hsl(152 70% 50%)",
];

export default function AnalyticsPage() {
  const [days, setDays] = useState(7);

  const { data, isLoading } = useQuery({
    queryKey: ["analytics", days],
    queryFn: () => analyticsApi.getDashboard(days),
    staleTime: 30000,
  });

  const summary = data?.summary;

  return (
    <div className="h-full overflow-y-auto">
      <div className="max-w-7xl mx-auto px-6 py-8">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-2xl font-bold text-[hsl(210_40%_96%)]">Analytics Dashboard</h1>
            <p className="text-[hsl(215_20%_50%)] mt-1 text-sm">
              System performance and usage metrics
            </p>
          </div>

          {/* Time range selector */}
          <div className="flex gap-1 bg-[hsl(222_25%_12%)] rounded-xl p-1 border border-[hsl(217_32%_18%)]">
            {[7, 14, 30, 90].map((d) => (
              <button
                key={d}
                onClick={() => setDays(d)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all ${
                  days === d
                    ? "bg-[hsl(238_66%_58%)] text-white"
                    : "text-[hsl(215_20%_50%)] hover:text-[hsl(210_40%_90%)]"
                }`}
              >
                {d}d
              </button>
            ))}
          </div>
        </div>

        {/* Metric cards */}
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4 mb-8">
          {METRIC_CARDS.map(({ key, label, icon: Icon, color, suffix = "", round = 0, multiply = 1 }) => {
            const rawVal = summary?.[key] ?? 0;
            const val = rawVal * multiply;
            const displayVal = isLoading
              ? "—"
              : round === 0
              ? Math.round(val).toLocaleString()
              : val.toFixed(round);

            return (
              <motion.div
                key={key}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                className="glass rounded-2xl p-4 border border-[hsl(217_32%_18%)]"
              >
                <div
                  className="w-9 h-9 rounded-xl flex items-center justify-center mb-3"
                  style={{ background: `${color}18`, border: `1px solid ${color}30` }}
                >
                  <Icon className="w-4 h-4" style={{ color }} />
                </div>
                <p className="text-2xl font-bold text-[hsl(210_40%_96%)]">
                  {displayVal}{suffix}
                </p>
                <p className="text-xs text-[hsl(215_20%_45%)] mt-0.5">{label}</p>
              </motion.div>
            );
          })}
        </div>

        {/* Charts grid */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
          {/* Latency trend */}
          <div className="glass rounded-2xl p-6 border border-[hsl(217_32%_18%)]">
            <h3 className="text-sm font-semibold text-[hsl(210_40%_80%)] mb-4 flex items-center gap-2">
              <Zap className="w-4 h-4 text-[hsl(238_66%_68%)]" />
              Query Latency Trend
            </h3>
            {isLoading ? (
              <div className="h-48 shimmer rounded-xl" />
            ) : data?.latency_trend && data.latency_trend.length > 0 ? (
              <ResponsiveContainer width="100%" height={200}>
                <LineChart data={data.latency_trend.map((d) => ({
                  ...d,
                  time: format(parseISO(d.timestamp), "HH:mm"),
                }))}>
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(217 32% 18%)" />
                  <XAxis dataKey="time" stroke="hsl(215 20% 40%)" tick={{ fontSize: 11 }} />
                  <YAxis stroke="hsl(215 20% 40%)" tick={{ fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{
                      background: "hsl(222 25% 12%)",
                      border: "1px solid hsl(217 32% 22%)",
                      borderRadius: "8px",
                      fontSize: "12px",
                    }}
                    labelStyle={{ color: "hsl(210 40% 80%)" }}
                  />
                  <Line
                    type="monotone"
                    dataKey="total_latency_ms"
                    stroke="hsl(238 66% 68%)"
                    strokeWidth={2}
                    dot={false}
                    name="Total (ms)"
                  />
                  <Line
                    type="monotone"
                    dataKey="llm_latency_ms"
                    stroke="hsl(185 80% 60%)"
                    strokeWidth={1.5}
                    dot={false}
                    name="LLM (ms)"
                    strokeDasharray="4 2"
                  />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-48 flex items-center justify-center text-[hsl(215_20%_40%)] text-sm">
                No data yet — start asking questions!
              </div>
            )}
          </div>

          {/* Compression trend */}
          <div className="glass rounded-2xl p-6 border border-[hsl(217_32%_18%)]">
            <h3 className="text-sm font-semibold text-[hsl(210_40%_80%)] mb-4 flex items-center gap-2">
              <TrendingDown className="w-4 h-4 text-[hsl(270_80%_65%)]" />
              Context Compression Ratio
            </h3>
            {isLoading ? (
              <div className="h-48 shimmer rounded-xl" />
            ) : data?.compression_trend && data.compression_trend.length > 0 ? (
              <ResponsiveContainer width="100%" height={200}>
                <LineChart data={data.compression_trend.map((d) => ({
                  ...d,
                  ratio: Math.round(d.compression_ratio * 100),
                  time: format(parseISO(d.timestamp), "HH:mm"),
                }))}>
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(217 32% 18%)" />
                  <XAxis dataKey="time" stroke="hsl(215 20% 40%)" tick={{ fontSize: 11 }} />
                  <YAxis stroke="hsl(215 20% 40%)" tick={{ fontSize: 11 }} unit="%" />
                  <Tooltip
                    contentStyle={{
                      background: "hsl(222 25% 12%)",
                      border: "1px solid hsl(217 32% 22%)",
                      borderRadius: "8px",
                      fontSize: "12px",
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="ratio"
                    stroke="hsl(270 80% 65%)"
                    strokeWidth={2}
                    dot={false}
                    name="Compression %"
                  />
                </LineChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-48 flex items-center justify-center text-[hsl(215_20%_40%)] text-sm">
                No data yet — upload documents to see compression stats
              </div>
            )}
          </div>
        </div>

        {/* Bottom row */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Confidence distribution */}
          <div className="glass rounded-2xl p-6 border border-[hsl(217_32%_18%)]">
            <h3 className="text-sm font-semibold text-[hsl(210_40%_80%)] mb-4 flex items-center gap-2">
              <Target className="w-4 h-4 text-[hsl(152_70%_50%)]" />
              Confidence Distribution
            </h3>
            {data?.confidence_distribution && data.confidence_distribution.some((d) => d.count > 0) ? (
              <ResponsiveContainer width="100%" height={180}>
                <BarChart data={data.confidence_distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke="hsl(217 32% 18%)" />
                  <XAxis dataKey="range" stroke="hsl(215 20% 40%)" tick={{ fontSize: 10 }} />
                  <YAxis stroke="hsl(215 20% 40%)" tick={{ fontSize: 11 }} />
                  <Tooltip
                    contentStyle={{
                      background: "hsl(222 25% 12%)",
                      border: "1px solid hsl(217 32% 22%)",
                      borderRadius: "8px",
                      fontSize: "12px",
                    }}
                  />
                  <Bar dataKey="count" radius={[4, 4, 0, 0]} name="Queries">
                    {data.confidence_distribution.map((_, idx) => (
                      <Cell key={idx} fill={CONFIDENCE_COLORS[idx]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-44 flex items-center justify-center text-[hsl(215_20%_40%)] text-sm">
                No data yet
              </div>
            )}
          </div>

          {/* Top documents */}
          <div className="glass rounded-2xl p-6 border border-[hsl(217_32%_18%)]">
            <h3 className="text-sm font-semibold text-[hsl(210_40%_80%)] mb-4 flex items-center gap-2">
              <FileText className="w-4 h-4 text-[hsl(185_80%_60%)]" />
              Top Retrieved Documents
            </h3>
            {isLoading ? (
              <div className="space-y-2">
                {[1, 2, 3].map((i) => <div key={i} className="h-8 shimmer rounded-lg" />)}
              </div>
            ) : data?.top_documents?.length ? (
              <div className="space-y-2">
                {data.top_documents.map((doc, i) => (
                  <div key={doc.document_id} className="flex items-center gap-3">
                    <span className="w-5 text-xs text-[hsl(215_20%_40%)] font-mono">{i + 1}.</span>
                    <div className="flex-1 min-w-0">
                      <p className="text-xs text-[hsl(210_40%_80%)] truncate">{doc.filename}</p>
                      <div className="mt-0.5 h-1 rounded-full bg-[hsl(217_32%_18%)] overflow-hidden">
                        <div
                          className="h-full rounded-full bg-[hsl(185_80%_60%)]"
                          style={{
                            width: `${(doc.retrieval_count / (data.top_documents[0]?.retrieval_count || 1)) * 100}%`,
                          }}
                        />
                      </div>
                    </div>
                    <span className="text-xs text-[hsl(215_20%_45%)]">{doc.retrieval_count}×</span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="h-44 flex items-center justify-center text-[hsl(215_20%_40%)] text-sm">
                No retrievals yet
              </div>
            )}
          </div>

          {/* Recent queries */}
          <div className="glass rounded-2xl p-6 border border-[hsl(217_32%_18%)]">
            <h3 className="text-sm font-semibold text-[hsl(210_40%_80%)] mb-4 flex items-center gap-2">
              <BarChart3 className="w-4 h-4 text-[hsl(238_66%_68%)]" />
              Recent Queries
            </h3>
            {isLoading ? (
              <div className="space-y-2">
                {[1, 2, 3, 4].map((i) => <div key={i} className="h-8 shimmer rounded-lg" />)}
              </div>
            ) : data?.recent_queries?.length ? (
              <div className="space-y-2 overflow-y-auto max-h-44">
                {data.recent_queries.map((q) => (
                  <div key={q.id} className="flex items-center gap-3 text-xs py-1 border-b border-[hsl(217_32%_16%)] last:border-0">
                    <span className="text-[hsl(215_20%_40%)] flex-shrink-0 font-mono">
                      {Math.round(q.latency_ms)}ms
                    </span>
                    <div
                      className="w-10 h-1.5 rounded-full"
                      style={{
                        background: q.confidence > 0.7
                          ? "hsl(152 70% 50%)"
                          : q.confidence > 0.4
                          ? "hsl(38 92% 60%)"
                          : "hsl(0 72% 51%)",
                      }}
                    />
                    <span className="text-[hsl(215_20%_45%)]">{q.retrieved_docs} docs</span>
                    <span className="text-[hsl(215_20%_35%)] ml-auto">
                      {format(parseISO(q.timestamp), "HH:mm")}
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="h-44 flex items-center justify-center text-[hsl(215_20%_40%)] text-sm">
                No queries yet
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
