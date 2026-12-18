"use client";

import React, { useEffect, useState } from "react";
import { RoutingPath } from "@/types/chat";
import {
  Zap,
  Database,
  Search,
  Cpu,
  ArrowUpRight,
  Activity,
  Volume2,
} from "lucide-react";

interface RouteNode {
  id: RoutingPath;
  name: string;
  badge: string;
  latency: string;
  description: string;
  sampleQuery: string;
  icon: React.ComponentType<{ className?: string }>;
  accentText: string;
  accentBg: string;
  accentBorder: string;
  dotColor: string;
}

const ROUTE_NODES: RouteNode[] = [
  {
    id: "cache",
    name: "L1 Semantic Cache",
    badge: "INSTANT",
    latency: "< 10ms",
    description: "Zero-latency hits for frequent campus & hostel FAQs",
    sampleQuery: "What are the hostel check-in timings?",
    icon: Zap,
    accentText: "text-emerald-600 dark:text-emerald-400",
    accentBg: "bg-emerald-500/10",
    accentBorder: "border-emerald-500/40",
    dotColor: "bg-emerald-500",
  },
  {
    id: "sql",
    name: "Relational SQL Engine",
    badge: "STRUCTURED",
    latency: "~35ms",
    description: "Live student attendance, GPA, fees & placement records",
    sampleQuery: "What is my current attendance in CSE301?",
    icon: Database,
    accentText: "text-sky-600 dark:text-sky-400",
    accentBg: "bg-sky-500/10",
    accentBorder: "border-sky-500/40",
    dotColor: "bg-sky-500",
  },
  {
    id: "vector",
    name: "FastEmbed Vector Space",
    badge: "SEMANTIC",
    latency: "~60ms",
    description: "FAISS similarity search across academic policy charters",
    sampleQuery: "What is the policy for relative grading and exam cutoffs?",
    icon: Search,
    accentText: "text-indigo-600 dark:text-indigo-400",
    accentBg: "bg-indigo-500/10",
    accentBorder: "border-indigo-500/40",
    dotColor: "bg-indigo-500",
  },
  {
    id: "llm",
    name: "Neural LLM Synthesizer",
    badge: "REASONING",
    latency: "~450ms",
    description: "Grounded multi-step synthesis for open-ended queries",
    sampleQuery: "Suggest novel ideas for a distributed systems capstone project",
    icon: Cpu,
    accentText: "text-amber-600 dark:text-amber-400",
    accentBg: "bg-amber-500/10",
    accentBorder: "border-amber-500/40",
    dotColor: "bg-amber-500",
  },
];

interface MultiRoutePipelineProps {
  activePath?: RoutingPath | null;
  isSpeaking?: boolean;
  onSelectPath?: (path: RoutingPath) => void;
  onRunSampleQuery?: (query: string, path: RoutingPath) => void;
  className?: string;
}

export function MultiRoutePipeline({
  activePath = null,
  isSpeaking = false,
  onSelectPath,
  onRunSampleQuery,
  className = "",
}: MultiRoutePipelineProps) {
  const [cycleIndex, setCycleIndex] = useState<number>(0);
  const [hoveredPath, setHoveredPath] = useState<RoutingPath | null>(null);

  // Auto-cycle through routes when idle so the pipeline feels alive
  useEffect(() => {
    if (hoveredPath || activePath) return;
    const timer = setInterval(() => {
      setCycleIndex((prev) => (prev + 1) % ROUTE_NODES.length);
    }, 3200);
    return () => clearInterval(timer);
  }, [hoveredPath, activePath]);

  const focusedPath: RoutingPath =
    hoveredPath ?? activePath ?? ROUTE_NODES[cycleIndex].id;

  const focusedNode =
    ROUTE_NODES.find((n) => n.id === focusedPath) ?? ROUTE_NODES[0];

  const handleSelect = (node: RouteNode) => {
    onSelectPath?.(node.id);
    onRunSampleQuery?.(node.sampleQuery, node.id);
  };

  return (
    <div className={`flex flex-col justify-between gap-2.5 w-full ${className}`}>
      {/* Live Query Dispatcher Preview */}
      <div className="rounded-2xl bg-[var(--surface-subtle-bg)] border border-[var(--border)] px-3 py-2.5 flex items-center justify-between gap-2">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5 mb-0.5">
            <Activity className={`w-3 h-3 shrink-0 ${focusedNode.accentText}`} />
            <span className="text-[10px] font-mono uppercase tracking-wider text-[var(--muted-foreground)] font-semibold">
              {hoveredPath ? "Preview Query" : "Simulated Dispatch"}
            </span>
            <span
              className={`text-[9px] font-mono font-semibold px-1.5 py-0.2 rounded-full ${focusedNode.accentBg} ${focusedNode.accentText}`}
            >
              → {focusedNode.id.toUpperCase()}
            </span>
          </div>
          <p className="text-xs font-medium text-[var(--foreground)] truncate">
            &ldquo;{focusedNode.sampleQuery}&rdquo;
          </p>
        </div>

        {isSpeaking && (
          <span className="shrink-0 inline-flex items-center gap-1 text-[10px] font-mono text-sky-500 bg-sky-500/10 border border-sky-500/25 px-2 py-0.5 rounded-full">
            <Volume2 className="w-3 h-3 animate-pulse" />
            TTS
          </span>
        )}
      </div>

      {/* 4 Interactive Route Engine Cards */}
      <div className="space-y-2">
        {ROUTE_NODES.map((node) => {
          const Icon = node.icon;
          const isFocused = node.id === focusedPath;

          return (
            <button
              key={node.id}
              type="button"
              onMouseEnter={() => setHoveredPath(node.id)}
              onMouseLeave={() => setHoveredPath(null)}
              onClick={() => handleSelect(node)}
              className={`group w-full text-left rounded-2xl p-2.5 sm:p-3 border transition-all duration-200 cursor-pointer flex items-center gap-3 ${
                isFocused
                  ? `${node.accentBg} ${node.accentBorder} shadow-sm`
                  : "bg-[var(--surface-subtle-bg)] border-[var(--border)] hover:border-[var(--primary)]/30"
              }`}
            >
              {/* Engine Icon */}
              <div
                className={`shrink-0 w-9 h-9 rounded-xl flex items-center justify-center border transition-transform duration-200 group-hover:scale-105 ${
                  isFocused
                    ? `${node.accentBg} ${node.accentBorder} ${node.accentText}`
                    : "bg-[var(--background)]/60 border-[var(--border)] text-[var(--muted-foreground)]"
                }`}
              >
                <Icon className="w-4 h-4" />
              </div>

              {/* Engine Info */}
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-1.5">
                  <span
                    className={`w-1.5 h-1.5 rounded-full shrink-0 ${node.dotColor} ${
                      isFocused ? "animate-pulse" : "opacity-60"
                    }`}
                  />
                  <span className="text-xs font-bold text-[var(--foreground)] truncate">
                    {node.name}
                  </span>
                  <span
                    className={`hidden sm:inline-block text-[9px] font-mono font-semibold px-1.5 py-0.5 rounded-md ${node.accentBg} ${node.accentText}`}
                  >
                    {node.badge}
                  </span>
                </div>
                <p className="text-[11px] text-[var(--muted-foreground)] truncate mt-0.5">
                  {node.description}
                </p>
              </div>

              {/* Latency + Action */}
              <div className="shrink-0 flex items-center gap-1.5">
                <span className="text-[10px] font-mono font-semibold px-2 py-0.5 rounded-lg bg-[var(--background)]/70 border border-[var(--border)] text-[var(--foreground)]">
                  {node.latency}
                </span>
                <ArrowUpRight
                  className={`w-3.5 h-3.5 transition-transform duration-200 ${
                    isFocused
                      ? `${node.accentText} translate-x-0.5 -translate-y-0.5`
                      : "text-[var(--muted-foreground)] opacity-50 group-hover:opacity-100"
                  }`}
                />
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
