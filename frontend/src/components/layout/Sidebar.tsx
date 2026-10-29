"use client";

import { useState, useEffect, useSyncExternalStore } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { motion, AnimatePresence } from "framer-motion";
import {
  Brain,
  Blocks,
  MessageSquare,
  FileText,
  Search,
  BarChart3,
  LogOut,
  Plus,
  Trash2,
  ChevronLeft,
  ChevronRight,
  User,
  Loader2,
} from "lucide-react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { authApi, chatApi } from "@/lib/api";
import { logoutUser } from "@/lib/auth";
import { useChatStore } from "@/lib/stores/chat";
import { cn } from "@/lib/utils";

const navItems = [
  { href: "/", label: "Skill studio", icon: Blocks },
  { href: "/chat", label: "Document chat", icon: MessageSquare },
  { href: "/documents", label: "Documents", icon: FileText },
  { href: "/search", label: "Search", icon: Search },
  { href: "/analytics", label: "Analytics", icon: BarChart3 },
];

function subscribeToViewport(callback: () => void) {
  const query = window.matchMedia("(max-width: 640px)");
  query.addEventListener("change", callback);
  return () => query.removeEventListener("change", callback);
}

export function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const queryClient = useQueryClient();
  const [manuallyCollapsed, setCollapsed] = useState(false);
  const smallScreen = useSyncExternalStore(subscribeToViewport, () => window.matchMedia("(max-width: 640px)").matches, () => false);
  const collapsed = smallScreen || manuallyCollapsed;
  const { conversations, setConversations, setActiveConversation, activeConversationId, removeConversation } = useChatStore();
  const { data: profile } = useQuery({
    queryKey: ["profile"],
    queryFn: authApi.getMe,
    staleTime: 60_000,
  });

  // Load conversations
  const { data: convData, isLoading: convLoading } = useQuery({
    queryKey: ["conversations"],
    queryFn: chatApi.listConversations,
    staleTime: 5000,
  });

  useEffect(() => {
    if (convData) setConversations(convData);
  }, [convData, setConversations]);

  // New conversation
  const newConvMutation = useMutation({
    mutationFn: chatApi.createConversation,
    onSuccess: (conv) => {
      queryClient.invalidateQueries({ queryKey: ["conversations"] });
      setActiveConversation(conv.id);
      router.push("/chat");
    },
  });

  // Delete conversation
  const deleteConvMutation = useMutation({
    mutationFn: chatApi.deleteConversation,
    onSuccess: (_, id) => {
      removeConversation(id);
      queryClient.invalidateQueries({ queryKey: ["conversations"] });
      toast.success("Conversation deleted");
    },
  });

  return (
    <motion.aside
      initial={false}
      animate={{ width: collapsed ? 64 : 280 }}
      transition={{ duration: 0.2, ease: "easeInOut" }}
      className="relative flex flex-col h-full bg-[hsl(222_25%_9%)] border-r border-[hsl(217_32%_16%)] flex-shrink-0 overflow-hidden"
    >
      {/* Header */}
      <div className="flex items-center gap-3 p-4 border-b border-[hsl(217_32%_16%)] min-h-[64px]">
        <div className="flex-shrink-0 w-9 h-9 rounded-xl bg-[hsl(238_66%_58%/0.15)] border border-[hsl(238_66%_58%/0.3)] flex items-center justify-center">
          <Brain className="w-5 h-5 text-[hsl(238_66%_68%)]" />
        </div>
        <AnimatePresence>
          {!collapsed && (
            <motion.div
              initial={{ opacity: 0, x: -10 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -10 }}
              className="flex-1 min-w-0"
            >
              <p className="font-semibold text-[hsl(210_40%_96%)] text-sm truncate">ContextForge</p>
              <p className="text-xs text-[hsl(215_20%_45%)]">Agent skill studio</p>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Navigation */}
      <nav className="p-2 space-y-1">
        {navItems.map(({ href, label, icon: Icon }) => {
          const isActive = pathname === href || (href === "/" && pathname === "/skills");
          return (
            <Link
              key={href}
              href={href}
              aria-label={label}
              title={collapsed ? label : undefined}
              className={cn(
                "flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 group",
                isActive
                  ? "bg-[hsl(238_66%_58%/0.15)] text-[hsl(238_66%_78%)] border border-[hsl(238_66%_58%/0.25)]"
                  : "text-[hsl(215_20%_55%)] hover:bg-[hsl(217_32%_16%)] hover:text-[hsl(210_40%_90%)]"
              )}
            >
              <Icon className={cn("w-4 h-4 flex-shrink-0", isActive && "text-[hsl(238_66%_68%)]")} />
              <AnimatePresence>
                {!collapsed && (
                  <motion.span
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                  >
                    {label}
                  </motion.span>
                )}
              </AnimatePresence>
            </Link>
          );
        })}
      </nav>

      {/* New Chat button */}
      {!collapsed && (
        <div className="px-3 pb-2">
          <button
            id="new-chat-btn"
            onClick={() => newConvMutation.mutate()}
            disabled={newConvMutation.isPending}
            className="w-full flex items-center gap-2 px-3 py-2.5 rounded-xl text-sm font-medium text-[hsl(238_66%_68%)] border border-[hsl(238_66%_58%/0.3)] hover:bg-[hsl(238_66%_58%/0.1)] transition-all"
          >
            {newConvMutation.isPending ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Plus className="w-4 h-4" />
            )}
            New chat
          </button>
        </div>
      )}

      {/* Conversation history */}
      {!collapsed && (
        <div className="flex-1 overflow-y-auto px-2 pb-2">
          <p className="px-2 py-1 text-xs font-medium text-[hsl(215_20%_40%)] uppercase tracking-wider">
            Recent
          </p>
          {convLoading ? (
            <div className="space-y-2 p-2">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-8 rounded-lg shimmer" />
              ))}
            </div>
          ) : conversations.length === 0 ? (
            <p className="text-xs text-[hsl(215_20%_35%)] px-3 py-4 text-center">
              No conversations yet
            </p>
          ) : (
            <div className="space-y-0.5">
              {conversations.map((conv) => (
                <div
                  key={conv.id}
                  className={cn(
                    "group flex items-center gap-2 px-3 py-2 rounded-lg cursor-pointer transition-all text-sm",
                    activeConversationId === conv.id
                      ? "bg-[hsl(238_66%_58%/0.12)] text-[hsl(238_66%_78%)]"
                      : "text-[hsl(215_20%_55%)] hover:bg-[hsl(217_32%_15%)] hover:text-[hsl(210_40%_85%)]"
                  )}
                  onClick={() => {
                    setActiveConversation(conv.id);
                    router.push("/chat");
                  }}
                >
                  <MessageSquare className="w-3.5 h-3.5 flex-shrink-0 opacity-60" />
                  <span className="flex-1 truncate text-xs">{conv.title}</span>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      deleteConvMutation.mutate(conv.id);
                    }}
                    className="opacity-0 group-hover:opacity-100 hover:text-red-400 transition-all"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="border-t border-[hsl(217_32%_16%)] p-2">
        <div className={cn("flex items-center gap-3 rounded-xl p-2", collapsed && "justify-center")}>
          <div className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-lg bg-[hsl(217_32%_16%)]">
            <User className="h-4 w-4 text-[hsl(215_20%_60%)]" />
          </div>
          {!collapsed && (
            <>
              <div className="min-w-0 flex-1">
                <p className="truncate text-xs font-medium text-[hsl(210_40%_88%)]">
                  {profile?.full_name || profile?.username || "Your account"}
                </p>
                <p className="truncate text-[10px] text-[hsl(215_20%_42%)]">{profile?.email}</p>
              </div>
              <button
                type="button"
                onClick={() => {
                  logoutUser();
                  queryClient.clear();
                  router.replace("/login");
                }}
                className="rounded-lg p-2 text-[hsl(215_20%_45%)] transition-colors hover:bg-red-500/10 hover:text-red-400"
                aria-label="Sign out"
                title="Sign out"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </>
          )}
        </div>
      </div>

      {/* Collapse toggle */}
      <button
        onClick={() => setCollapsed(!manuallyCollapsed)}
        hidden={smallScreen}
        className="absolute top-1/2 -right-3 transform -translate-y-1/2 w-6 h-6 rounded-full bg-[hsl(222_25%_14%)] border border-[hsl(217_32%_22%)] flex items-center justify-center text-[hsl(215_20%_50%)] hover:text-[hsl(210_40%_90%)] hover:bg-[hsl(222_25%_18%)] transition-all z-10"
        aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
      >
        {collapsed ? <ChevronRight className="w-3 h-3" /> : <ChevronLeft className="w-3 h-3" />}
      </button>
    </motion.aside>
  );
}
