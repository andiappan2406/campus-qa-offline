"use client";

import React, { useState, useEffect, useRef } from "react";
import {
  Search,
  Briefcase,
  Cpu,
  Volume2,
  Trash2,
  Download,
  FileText,
  CornerDownLeft,
  X,
  Command,
  Bot,
} from "lucide-react";
import { cn } from "@/lib/utils";

export interface CommandPaletteProps {
  isOpen: boolean;
  onClose: () => void;
  onOpenPlacementModal: () => void;
  useLlm: boolean;
  onToggleLlm: () => void;
  autoVoice: boolean;
  onToggleAutoVoice: () => void;
  onClearChat: () => void;
  onExportMarkdown: () => void;
  onExportJson: () => void;
  onToggleTrace?: () => void;
}

interface CommandItem {
  id: string;
  group: "Tools" | "Actions";
  title: string;
  subtitle?: string;
  icon: React.ElementType;
  badge?: string;
  action: () => void;
}

export function CommandPalette({
  isOpen,
  onClose,
  onOpenPlacementModal,
  useLlm,
  onToggleLlm,
  autoVoice,
  onToggleAutoVoice,
  onClearChat,
  onExportMarkdown,
  onExportJson,
  onToggleTrace,
}: CommandPaletteProps) {
  const [query, setQuery] = useState("");
  const [selectedIndex, setSelectedIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLDivElement>(null);

  // Global shortcut Ctrl+K / Cmd+K listener
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (isOpen) {
          onClose();
        } else {
          // Trigger open if closed
          const btn = document.getElementById("cmd-palette-trigger");
          if (btn) btn.click();
        }
      } else if (e.key === "Escape" && isOpen) {
        e.preventDefault();
        onClose();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose]);

  const prevIsOpenRef = useRef(isOpen);
  useEffect(() => {
    if (isOpen && !prevIsOpenRef.current) {
      setQuery("");
      setSelectedIndex(0);
      setTimeout(() => inputRef.current?.focus(), 50);
    }
    prevIsOpenRef.current = isOpen;
  }, [isOpen]);

  const allCommands: CommandItem[] = [
    // ── Tools ─────────────────────────────────────────────────────────────────
    {
      id: "tool-agentic",
      group: "Tools" as const,
      title: "Answer trace",
      subtitle: "View which records and policies supported the answer",
      icon: Bot,
      action: () => {
        onClose();
        onToggleTrace?.();
      },
    },
    {
      id: "tool-placement",
      group: "Tools" as const,
      title: "Placement roles",
      subtitle: "Browse recorded roles and compare your skills",
      icon: Briefcase,
      badge: "Workbench",
      action: () => {
        onClose();
        onOpenPlacementModal();
      },
    },
    {
      id: "toggle-llm",
      group: "Tools" as const,
      title: `Toggle Neural Synthesizer (${useLlm ? "Currently ON" : "Currently OFF"})`,
      subtitle: "Let the local model select a passage from the cited source",
      icon: Cpu,
      badge: useLlm ? "GGUF ON" : "OFF",
      action: () => {
        onToggleLlm();
        onClose();
      },
    },
    {
      id: "toggle-voice",
      group: "Tools" as const,
      title: `Toggle Auto Voice Speech (${autoVoice ? "Currently ON" : "Currently OFF"})`,
      subtitle: "Read assistant answers aloud automatically",
      icon: Volume2,
      badge: autoVoice ? "Voice ON" : "OFF",
      action: () => {
        onToggleAutoVoice();
        onClose();
      },
    },

    // ── Actions ───────────────────────────────────────────────────────────────
    {
      id: "export-markdown",
      group: "Actions" as const,
      title: "Export Chat as Markdown",
      subtitle: "Download audit report formatted in markdown",
      icon: FileText,
      badge: ".md",
      action: () => {
        onExportMarkdown();
        onClose();
      },
    },
    {
      id: "export-json",
      group: "Actions" as const,
      title: "Export Chat as JSON Transcript",
      subtitle: "Save full telemetry, sources, and routing traces",
      icon: Download,
      badge: ".json",
      action: () => {
        onExportJson();
        onClose();
      },
    },
    {
      id: "clear-chat",
      group: "Actions" as const,
      title: "Clear Conversation History",
      subtitle: "Reset chat thread and start fresh",
      icon: Trash2,
      badge: "Reset",
      action: () => {
        onClearChat();
        onClose();
      },
    },
  ];

  const filteredCommands = allCommands.filter((cmd) => {
    if (!query.trim()) return true;
    const q = query.toLowerCase();
    return (
      cmd.title.toLowerCase().includes(q) ||
      cmd.subtitle?.toLowerCase().includes(q) ||
      cmd.group.toLowerCase().includes(q)
    );
  });

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setSelectedIndex((prev) => (prev + 1) % Math.max(filteredCommands.length, 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setSelectedIndex((prev) => (prev - 1 + filteredCommands.length) % Math.max(filteredCommands.length, 1));
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (filteredCommands[selectedIndex]) {
        filteredCommands[selectedIndex].action();
      }
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-16 sm:pt-24 px-4 bg-black/75 backdrop-blur-md animate-fade-in">
      <div
        className="w-full max-w-xl rounded-2xl bg-[#0d131f] border border-white/15 shadow-2xl overflow-hidden flex flex-col max-h-[75vh]"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Search Input Bar */}
        <div className="relative flex items-center px-4 py-3.5 border-b border-white/10 bg-[#090d16]">
          <Search className="w-5 h-5 text-sky-400 mr-3 shrink-0" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setSelectedIndex(0);
            }}
            onKeyDown={handleKeyDown}
            placeholder="Type a command, persona, or action... (↑↓ to navigate)"
            className="w-full bg-transparent text-sm sm:text-base text-white placeholder:text-slate-500 outline-none"
          />
          <button
            type="button"
            onClick={onClose}
            className="p-1 rounded-lg hover:bg-white/10 text-slate-400 hover:text-white transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Command List */}
        <div ref={listRef} className="overflow-y-auto p-2 space-y-1">
          {filteredCommands.length === 0 ? (
            <div className="py-12 text-center text-slate-500 text-sm">
              No matching commands or actions found for &quot;{query}&quot;
            </div>
          ) : (
            filteredCommands.map((cmd, idx) => {
              const Icon = cmd.icon;
              const isSelected = idx === selectedIndex;
              return (
                <div
                  key={cmd.id}
                  onClick={() => cmd.action()}
                  onMouseEnter={() => setSelectedIndex(idx)}
                  className={cn(
                    "flex items-center justify-between px-3.5 py-2.5 rounded-xl cursor-pointer transition-all select-none",
                    isSelected
                      ? "bg-sky-500/20 text-sky-200 border border-sky-500/40 shadow-xs"
                      : "text-slate-300 hover:bg-white/[0.04] border border-transparent"
                  )}
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div
                      className={cn(
                        "w-8 h-8 rounded-lg flex items-center justify-center shrink-0 border",
                        isSelected
                          ? "bg-sky-500/25 border-sky-400/50 text-sky-300"
                          : "bg-white/5 border-white/10 text-slate-400"
                      )}
                    >
                      <Icon className="w-4 h-4" />
                    </div>
                    <div className="min-w-0">
                      <div className="text-xs sm:text-sm font-medium text-white truncate">
                        {cmd.title}
                      </div>
                      {cmd.subtitle && (
                        <div className="text-[11px] text-slate-400 truncate">
                          {cmd.subtitle}
                        </div>
                      )}
                    </div>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    {cmd.badge && (
                      <span
                        className={cn(
                          "px-2 py-0.5 rounded text-[10px] font-mono font-medium border",
                          cmd.badge === "Active"
                            ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
                            : "bg-white/5 text-slate-400 border-white/10"
                        )}
                      >
                        {cmd.badge}
                      </span>
                    )}
                    {isSelected && (
                      <CornerDownLeft className="w-3.5 h-3.5 text-sky-400 opacity-80" />
                    )}
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Footer info */}
        <div className="px-4 py-2 border-t border-white/10 bg-[#080c15] flex items-center justify-between text-[11px] font-mono text-slate-500">
          <div className="flex items-center gap-3">
            <span><kbd className="px-1.5 py-0.5 rounded bg-white/10 text-slate-300">↑↓</kbd> Navigate</span>
            <span><kbd className="px-1.5 py-0.5 rounded bg-white/10 text-slate-300">↵</kbd> Select</span>
            <span><kbd className="px-1.5 py-0.5 rounded bg-white/10 text-slate-300">esc</kbd> Dismiss</span>
          </div>
          <div className="flex items-center gap-1 text-sky-400">
            <Command className="w-3 h-3" />
            <span>Linear Palette</span>
          </div>
        </div>
      </div>
    </div>
  );
}
