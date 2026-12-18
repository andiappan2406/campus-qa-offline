"use client";

import React, { useState } from "react";
import {
  ChevronDown,
  Copy,
  Check,
  Layers,
  Database,
  BookOpen,
  FileText,
  Globe,
} from "lucide-react";
import { SourceCitation } from "@/types/chat";
import { cn } from "@/lib/utils";

interface SourceCitationChipProps {
  sources: SourceCitation[];
  className?: string;
}

export function SourceCitationChip({ sources, className }: SourceCitationChipProps) {
  const [expandedIndex, setExpandedIndex] = useState<number | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  if (!sources || sources.length === 0) return null;

  const handleCopySnippet = (snippet: string, recordId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    navigator.clipboard.writeText(snippet);
    setCopiedId(recordId);
    setTimeout(() => setCopiedId(null), 1800);
  };

  const toggleExpand = (idx: number) => {
    setExpandedIndex(expandedIndex === idx ? null : idx);
  };

  return (
    <div className={cn("mt-3 pt-3 border-t border-white/10 space-y-2", className)}>
      <div className="flex items-center gap-2 text-xs font-medium text-slate-400">
        <Layers className="w-3.5 h-3.5 text-sky-400" />
        <span>Authoritative Source Citations ({sources.length}):</span>
      </div>

      <div className="flex flex-col gap-2">
        {sources.map((source, index) => {
          const isExpanded = expandedIndex === index;
          const isCopied = copiedId === source.record_id;

          return (
            <div
              key={`${source.record_id}-${index}`}
              className={cn(
                "rounded-xl border transition-all duration-200 overflow-hidden",
                isExpanded
                  ? "bg-[var(--surface-bg)] border-[var(--accent-border)] shadow-md"
                  : "bg-[var(--surface-subtle-bg)] border-[var(--border)] hover:border-[var(--accent-border)] hover:bg-[var(--surface-hover-bg)]"
              )}
            >
              {/* Chip header / Trigger */}
              <button
                type="button"
                onClick={() => toggleExpand(index)}
                className="w-full px-3 py-2 text-left flex items-center justify-between gap-3 text-xs cursor-pointer select-none transition-colors"
                aria-expanded={isExpanded}
              >
                <div className="flex items-center gap-2 min-w-0">
                  <div className="p-1 rounded-md shrink-0">
                    {source.record_id.startsWith("pdf_") ? (
                      <span className="p-1 rounded-md bg-rose-500/10 text-rose-400 border border-rose-500/25 inline-flex">
                        <FileText className="w-3.5 h-3.5" />
                      </span>
                    ) : source.record_id.startsWith("external") ? (
                      <span className="p-1 rounded-md bg-amber-500/10 text-amber-400 border border-amber-500/25 inline-flex">
                        <Globe className="w-3.5 h-3.5" />
                      </span>
                    ) : source.record_id.startsWith("sql") || source.record_id.startsWith("student") || source.record_id.startsWith("staff") ? (
                      <span className="p-1 rounded-md bg-sky-500/10 text-sky-400 border border-sky-500/25 inline-flex">
                        <Database className="w-3.5 h-3.5" />
                      </span>
                    ) : (
                      <span className="p-1 rounded-md bg-indigo-500/10 text-indigo-400 border border-indigo-500/25 inline-flex">
                        <BookOpen className="w-3.5 h-3.5" />
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="font-mono text-[color:var(--foreground)] font-semibold text-xs px-1.5 py-0.5 rounded bg-[var(--surface-subtle-bg)] border border-[var(--border)] min-w-0 [overflow-wrap:anywhere]">
                      {source.record_id}
                    </span>
                    {source.title && (
                      <span className="text-slate-300 truncate text-[11px] font-medium hidden sm:inline">
                        {source.title}
                      </span>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  {source.score !== undefined && (
                    <span className="text-[10px] px-2 py-0.5 rounded-full bg-white/5 text-slate-300 border border-white/10 font-mono">
                      {(source.score * 100).toFixed(0)}% match
                    </span>
                  )}
                  <div
                    className={cn(
                      "p-1 rounded-md text-slate-400 transition-transform duration-200",
                      isExpanded && "rotate-180 text-sky-400"
                    )}
                  >
                    <ChevronDown className="w-3.5 h-3.5" />
                  </div>
                </div>
              </button>

              {/* Expandable Snippet Body */}
              {isExpanded && (
                <div className="px-3 pb-3 pt-1 border-t border-white/10 space-y-2.5 animate-in slide-from-top-1 duration-150">
                  {source.title && (
                    <div className="text-[11px] font-semibold text-white sm:hidden">
                      {source.title}
                    </div>
                  )}

                  <div className="relative rounded-xl p-3 pr-12 bg-[var(--surface-subtle-bg)] border border-[var(--border)] text-sm text-[color:var(--foreground)] leading-relaxed font-sans">
                    <p className="whitespace-pre-wrap [overflow-wrap:anywhere]">&ldquo;{source.snippet}&rdquo;</p>

                    <button
                      type="button"
                      onClick={(e) => handleCopySnippet(source.snippet, source.record_id, e)}
                      title="Copy citation snippet"
                      className="absolute top-2 right-2 p-1.5 rounded-lg bg-[var(--surface-bg)] hover:bg-[var(--surface-hover-bg)] text-[color:var(--foreground)] transition-colors border border-white/10 cursor-pointer shadow-xs"
                    >
                      {isCopied ? (
                        <Check className="w-3.5 h-3.5 text-emerald-400" />
                      ) : (
                        <Copy className="w-3.5 h-3.5" />
                      )}
                    </button>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[color:var(--muted-foreground)] pt-1">
                    <div className="flex items-center gap-1.5">
                      <span className="shrink-0">Collection:</span>
                      <span className="text-[color:var(--foreground)] font-mono [overflow-wrap:anywhere]">
                        {source.collection || "institutional_records"}
                      </span>
                    </div>

                    <div className="flex min-w-0 items-center gap-1.5 font-mono [overflow-wrap:anywhere]">
                      <span>record_id:</span>
                      <span className="text-[color:var(--foreground)] font-semibold">{source.record_id}</span>
                    </div>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
