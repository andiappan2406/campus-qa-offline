"use client";

import React, { useState, useRef, useEffect } from "react";
import {
  Send,
  GraduationCap,
  ShieldCheck,
  Bot,
  Copy,
  Check,
  Zap,
  Database,
  Search,
  Cpu,
  ArrowUpRight,
  Lock,
  Volume2,
  VolumeX,
  Square,
  Sparkles,
  ThumbsUp,
  ThumbsDown,
  ShieldAlert,
  Globe,
  ChevronDown,
  Download,
} from "lucide-react";
import { ConfidenceBadge } from "./ConfidenceBadge";
import { SourceCitationChip } from "./SourceCitationChip";
import { VoiceMicButton } from "./VoiceMicButton";
import { Message, RoutingPath, UserRole } from "@/types/chat";
import { cn } from "@/lib/utils";
import { CircularSpaceCanvas } from "./CircularSpaceCanvas";
import { VoiceResponseController } from "@/lib/useVoiceResponse";

type ContentBlock =
  | { type: "heading"; level: number; text: string }
  | { type: "table"; headers: string[]; rows: string[][] }
  | { type: "code"; language: string; code: string }
  | { type: "p"; text: string }
  | { type: "ul"; items: string[] }
  | { type: "ol"; items: string[] };

function parseContentToBlocks(content: string): ContentBlock[] {
  const lines = content.split("\n");
  const blocks: ContentBlock[] = [];
  let pendingList: { type: "ul" | "ol"; items: string[] } | null = null;
  let inCodeBlock = false;
  let codeLang = "";
  let codeLines: string[] = [];

  let i = 0;
  while (i < lines.length) {
    const rawLine = lines[i];
    const trimmed = rawLine.trim();

    // Check code block markers
    if (trimmed.startsWith("```")) {
      if (inCodeBlock) {
        blocks.push({ type: "code", language: codeLang, code: codeLines.join("\n") });
        inCodeBlock = false;
        codeLines = [];
        codeLang = "";
      } else {
        if (pendingList) {
          blocks.push(pendingList);
          pendingList = null;
        }
        inCodeBlock = true;
        codeLang = trimmed.slice(3).trim();
        codeLines = [];
      }
      i++;
      continue;
    }

    if (inCodeBlock) {
      codeLines.push(rawLine);
      i++;
      continue;
    }

    if (!trimmed) {
      if (pendingList) {
        blocks.push(pendingList);
        pendingList = null;
      }
      i++;
      continue;
    }

    // Check Markdown Table: | Col 1 | Col 2 |
    if (
      trimmed.startsWith("|") &&
      trimmed.endsWith("|") &&
      lines[i + 1] &&
      lines[i + 1].trim().startsWith("|") &&
      lines[i + 1].includes("---")
    ) {
      if (pendingList) {
        blocks.push(pendingList);
        pendingList = null;
      }
      const rawHeaderParts = trimmed.split("|");
      const headers = rawHeaderParts
        .slice(1, rawHeaderParts.length - 1)
        .map((s) => s.trim());

      i += 2; // skip header line and separator line
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().startsWith("|") && lines[i].trim().endsWith("|")) {
        const rawRowParts = lines[i].trim().split("|");
        const cells = rawRowParts
          .slice(1, rawRowParts.length - 1)
          .map((s) => s.trim());
        if (cells.length > 0) {
          rows.push(cells);
        }
        i++;
      }
      if (headers.length > 0) {
        blocks.push({ type: "table", headers, rows });
      }
      continue;
    }

    // Check Markdown Heading: ### or ##
    const headingMatch = trimmed.match(/^(#{1,4})\s+(.+)$/);
    if (headingMatch) {
      if (pendingList) {
        blocks.push(pendingList);
        pendingList = null;
      }
      blocks.push({
        type: "heading",
        level: headingMatch[1].length,
        text: headingMatch[2].trim(),
      });
      i++;
      continue;
    }

    // Check Unordered List
    if (trimmed.startsWith("- ") || trimmed.startsWith("* ") || trimmed.startsWith("• ")) {
      const itemText = trimmed.replace(/^[-*•]\s+/, "").trim();
      if (!pendingList || pendingList.type !== "ul") {
        if (pendingList) blocks.push(pendingList);
        pendingList = { type: "ul", items: [itemText] };
      } else {
        pendingList.items.push(itemText);
      }
      i++;
      continue;
    }

    // Check Ordered List
    const orderedMatch = trimmed.match(/^(\d+)\.\s+(.*)$/);
    if (orderedMatch) {
      const itemText = orderedMatch[2].trim();
      if (!pendingList || pendingList.type !== "ol") {
        if (pendingList) blocks.push(pendingList);
        pendingList = { type: "ol", items: [itemText] };
      } else {
        pendingList.items.push(itemText);
      }
      i++;
      continue;
    }

    if (pendingList) {
      blocks.push(pendingList);
      pendingList = null;
    }
    blocks.push({ type: "p", text: rawLine });
    i++;
  }

  if (pendingList) {
    blocks.push(pendingList);
  }
  if (inCodeBlock && codeLines.length > 0) {
    blocks.push({ type: "code", language: codeLang, code: codeLines.join("\n") });
  }

  return blocks;
}

function cleanMessageDisplay(raw: string): string {
  // Strip out any redundant markdown disclaimer quotes or banners from the body so only clean content is rendered
  return raw
    .replace(/^>\s*🌐\s*\*\*External Knowledge Disclaimer:\*\*.*?(?:\n\n|\n|$)/im, "")
    .replace(/^>\s*\*This response was synthesized using general institutional reasoning.*?(?:\n\n|\n|$)/im, "")
    .trim();
}

function FormattedMessageContent({ content }: { content: string }) {
  const cleaned = cleanMessageDisplay(content);
  const blocks = parseContentToBlocks(cleaned || content);
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);

  const copyTableCsv = (headers: string[], rows: string[][], idx: number) => {
    const csvContent = [
      headers.map((h) => `"${h.replace(/"/g, '""')}"`).join(","),
      ...rows.map((r) => r.map((c) => `"${c.replace(/"/g, '""')}"`).join(",")),
    ].join("\n");
    navigator.clipboard.writeText(csvContent);
    setCopiedIdx(idx);
    setTimeout(() => setCopiedIdx(null), 2000);
  };

  const downloadTableCsv = (headers: string[], rows: string[][]) => {
    const csvContent = [
      headers.map((h) => `"${h.replace(/"/g, '""')}"`).join(","),
      ...rows.map((r) => r.map((c) => `"${c.replace(/"/g, '""')}"`).join(",")),
    ].join("\n");
    const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `table_export_${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  const copyCodeText = (code: string, idx: number) => {
    navigator.clipboard.writeText(code);
    setCopiedIdx(idx);
    setTimeout(() => setCopiedIdx(null), 2000);
  };

  const renderInline = (text: string): React.ReactNode[] => {
    const parts = text.split(/(\[[^\]]+\]\(https?:\/\/[^)]+\)|\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g);
    return parts.map((part, idx) => {
      const linkMatch = part.match(/^\[([^\]]+)\]\((https?:\/\/[^)]+)\)$/);
      if (linkMatch) {
        return (
          <a
            key={idx}
            href={linkMatch[2]}
            target="_blank"
            rel="noopener noreferrer"
            className="text-sky-500 hover:text-sky-400 underline underline-offset-2 font-medium"
          >
            {linkMatch[1]}
          </a>
        );
      }
      if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
        return (
          <strong key={idx} className="font-semibold text-white">
            {part.slice(2, -2)}
          </strong>
        );
      }
      if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
        return (
          <em key={idx} className="italic text-slate-200">
            {part.slice(1, -1)}
          </em>
        );
      }
      if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
        return (
          <code
            key={idx}
            className="px-1.5 py-0.5 rounded bg-[#040711] text-sky-300 font-mono text-xs border border-slate-700/60 shadow-xs"
          >
            {part.slice(1, -1)}
          </code>
        );
      }
      return part;
    });
  };

  const renderTableCell = (cell: string) => {
    const trimmed = cell.trim();
    // Status badges
    const lower = trimmed.toLowerCase();
    if (lower === "admitted" || lower.includes("eligible") || lower === "pass" || lower.includes("cleared") || lower === "active") {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
          {trimmed}
        </span>
      );
    }
    if (lower === "waitlisted" || lower.includes("shortage") || lower.includes("hold") || lower.includes("partial")) {
      return (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-amber-500/15 text-amber-300 border border-amber-500/30">
          <span className="w-1.5 h-1.5 rounded-full bg-amber-400" />
          {trimmed}
        </span>
      );
    }
    // Student ID / Course Code / Date
    if (/^[A-Z]{2,4}\d{3,4}$/.test(trimmed) || /^[UST]\d{3,4}$/.test(trimmed)) {
      return (
        <span className="px-1.5 py-0.5 rounded bg-sky-950/60 text-sky-300 font-mono text-xs border border-sky-800/40">
          {trimmed}
        </span>
      );
    }
    // Number format
    if (/^[\d,]+(?:\.\d+)?%?$/.test(trimmed)) {
      return <span className="font-mono text-slate-100 font-medium">{trimmed}</span>;
    }
    return <span>{renderInline(trimmed)}</span>;
  };

  return (
    <div className="space-y-3">
      {blocks.map((block, idx) => {
        if (block.type === "heading") {
          return (
            <div
              key={idx}
              className="flex items-center gap-2 pt-2.5 pb-1 border-l-2 border-sky-400 pl-3 my-2 text-white font-semibold text-sm sm:text-base tracking-tight"
            >
              <span>{renderInline(block.text)}</span>
            </div>
          );
        }

        if (block.type === "table") {
          const isCopied = copiedIdx === idx;
          return (
            <div
              key={idx}
              className="my-3.5 overflow-hidden rounded-xl border border-slate-800 bg-[#070b14] shadow-xl"
            >
              <div className="overflow-x-auto max-w-full">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="border-b border-slate-800 bg-slate-900/90 text-slate-300">
                      {block.headers.map((h, hIdx) => (
                        <th
                          key={hIdx}
                          className="py-2.5 px-3.5 font-semibold uppercase tracking-wider text-[11px] text-sky-300 whitespace-nowrap"
                        >
                          {h.replace(/_/g, " ")}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/50">
                    {block.rows.map((row, rIdx) => (
                      <tr
                        key={rIdx}
                        className="hover:bg-slate-800/30 transition-colors odd:bg-slate-950/30"
                      >
                        {row.map((cell, cIdx) => (
                          <td
                            key={cIdx}
                            className="py-2 px-3.5 text-slate-200 whitespace-nowrap align-middle"
                          >
                            {renderTableCell(cell)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="px-3.5 py-1.5 bg-slate-900/80 border-t border-slate-800/80 flex items-center justify-between text-[11px] text-slate-400">
                <span className="flex items-center gap-1.5">
                  <Database className="w-3 h-3 text-sky-400" />
                  <span className="font-mono text-slate-300 font-medium">{block.rows.length}</span> records
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => copyTableCsv(block.headers, block.rows, idx)}
                    className="flex items-center gap-1 px-2 py-0.5 rounded text-[10px] text-slate-300 hover:text-white hover:bg-slate-800 transition-colors cursor-pointer"
                    title="Copy CSV to clipboard"
                  >
                    {isCopied ? (
                      <>
                        <Check className="w-3 h-3 text-emerald-400" />
                        <span className="text-emerald-300">Copied CSV</span>
                      </>
                    ) : (
                      <>
                        <Copy className="w-3 h-3 text-slate-400" />
                        <span>Copy CSV</span>
                      </>
                    )}
                  </button>
                  <button
                    type="button"
                    onClick={() => downloadTableCsv(block.headers, block.rows)}
                    className="flex items-center gap-1 px-2 py-0.5 rounded text-[10px] text-sky-400 hover:text-sky-300 hover:bg-sky-950/50 transition-colors cursor-pointer"
                    title="Download table as .CSV file"
                  >
                    <Download className="w-3 h-3" />
                    <span>Download CSV</span>
                  </button>
                </div>
              </div>
            </div>
          );
        }

        if (block.type === "code") {
          const isCopied = copiedIdx === idx;
          return (
            <div
              key={idx}
              className="my-3 overflow-hidden rounded-xl border border-slate-800 bg-[#040711] shadow-md font-mono text-xs"
            >
              <div className="flex items-center justify-between px-3.5 py-1.5 bg-slate-900/90 border-b border-slate-800 text-[11px] text-slate-400">
                <span className="uppercase text-[10px] font-bold text-sky-400 tracking-wider">
                  {block.language || "SQL / Code"}
                </span>
                <button
                  type="button"
                  onClick={() => copyCodeText(block.code, idx)}
                  className="flex items-center gap-1 px-2 py-0.5 rounded text-[10px] text-slate-300 hover:text-white hover:bg-slate-800 transition-colors cursor-pointer"
                >
                  {isCopied ? (
                    <>
                      <Check className="w-3 h-3 text-emerald-400" />
                      <span className="text-emerald-300">Copied</span>
                    </>
                  ) : (
                    <>
                      <Copy className="w-3 h-3 text-slate-400" />
                      <span>Copy</span>
                    </>
                  )}
                </button>
              </div>
              <pre className="p-3.5 overflow-x-auto text-sky-200 leading-relaxed font-mono text-xs">
                {block.code}
              </pre>
            </div>
          );
        }

        if (block.type === "ul") {
          return (
            <ul key={idx} className="space-y-1.5 my-2.5 text-[15px] text-slate-100 list-disc pl-5">
              {block.items.map((item, i) => (
                <li key={i} className="leading-relaxed">
                  {renderInline(item)}
                </li>
              ))}
            </ul>
          );
        }
        if (block.type === "ol") {
          return (
            <ol key={idx} className="space-y-1.5 my-2.5 text-[15px] text-slate-100 list-decimal pl-5">
              {block.items.map((item, i) => (
                <li key={i} className="leading-relaxed">
                  {renderInline(item)}
                </li>
              ))}
            </ol>
          );
        }
        return (
          <p key={idx} className="leading-relaxed text-[15px] text-slate-100 font-normal">
            {renderInline(block.text)}
          </p>
        );
      })}
    </div>
  );
}

interface ChatInterfaceProps {
  messages: Message[];
  isLoading: boolean;
  onSendMessage: (text: string) => void;
  currentRole: UserRole;
  userId: string;
  onSelectTrace: (msg: Message) => void;
  useLlm?: boolean;
  onToggleLlm?: () => void;
  voiceController?: VoiceResponseController;
  activePath?: RoutingPath | null;
}

export function ChatInterface({
  messages,
  isLoading,
  onSendMessage,
  currentRole,
  userId,
  onSelectTrace,
  useLlm = true,
  onToggleLlm,
  voiceController,
  activePath = null,
}: ChatInterfaceProps) {
  const [input, setInput] = useState("");
  const [copiedMsgId, setCopiedMsgId] = useState<string | null>(null);
  const [expandedDetailsMap, setExpandedDetailsMap] = useState<Record<string, boolean>>({});
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const toggleDetails = (msgId: string) => {
    setExpandedDetailsMap((prev) => ({
      ...prev,
      [msgId]: !prev[msgId],
    }));
  };

  // Auto scroll to bottom on message update
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isLoading) return;
    onSendMessage(input.trim());
    setInput("");
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  const handleVoiceTranscript = (transcript: string) => {
    setInput((prev) => (prev ? `${prev} ${transcript}` : transcript));
    if (textareaRef.current) {
      textareaRef.current.focus();
    }
  };

  const [feedbackMap, setFeedbackMap] = useState<Record<string, "thumbs_up" | "thumbs_down">>({});

  const handleCopyText = (content: string, id: string) => {
    navigator.clipboard.writeText(content);
    setCopiedMsgId(id);
    setTimeout(() => setCopiedMsgId(null), 2000);
  };

  const handleFeedback = async (msgId: string, rating: "thumbs_up" | "thumbs_down", query?: string) => {
    setFeedbackMap((prev) => ({ ...prev, [msgId]: rating }));
    try {
      await fetch("/api/v1/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message_id: msgId,
          user_id: userId,
          rating,
          query: query || "",
        }),
      });
    } catch (err) {
      console.error("Failed to submit feedback telemetry:", err);
    }
  };

  const policySuggestions = [
    {
      label: "Library hours",
      question: "What are the central library hours?",
      route: "vector" as RoutingPath,
      badge: "Policy",
      icon: Search,
    },
    {
      label: "Placement role ROL0001",
      question: "Tell me about ROL0001",
      route: "sql" as RoutingPath,
      badge: "Placement",
      icon: Database,
    },
  ];
  const suggestions = currentRole === "student" ? [
    {
      label: "My attendance",
      question: "What is my current attendance?",
      route: "sql" as RoutingPath,
      badge: "Student record",
      icon: Database,
    },
    {
      label: "Exam eligibility",
      question: "Is my attendance enough for exams?",
      route: "vector" as RoutingPath,
      badge: "Records and policy",
      icon: Search,
    },
    ...policySuggestions,
  ] : policySuggestions;

  const getPathIcon = (path: RoutingPath) => {
    switch (path) {
      case "cache":
        return <Zap className="w-3 h-3 text-emerald-400" />;
      case "sql":
        return <Database className="w-3 h-3 text-sky-400" />;
      case "vector":
        return <Search className="w-3 h-3 text-indigo-400" />;
      case "llm":
        return <Cpu className="w-3 h-3 text-amber-400" />;
    }
  };

  return (
    <div className="flex-1 flex flex-col h-full overflow-hidden bg-[#090d16] backdrop-blur-md relative z-10">
      {/* Floating Global Speaking Status Bar */}
      {voiceController?.isSpeaking && (
        <div className="px-4 py-2 bg-sky-500/10 border-b border-sky-500/20 flex items-center justify-between text-xs text-sky-200 animate-in fade-in duration-200 shrink-0">
          <div className="flex items-center gap-2.5">
            <div className="flex items-center gap-0.5">
              <span className="w-1 bg-sky-400 rounded-full animate-soundwave-1" />
              <span className="w-1 bg-sky-400 rounded-full animate-soundwave-2" />
              <span className="w-1 bg-sky-400 rounded-full animate-soundwave-3" />
              <span className="w-1 bg-sky-400 rounded-full animate-soundwave-4" />
            </div>
            <span className="font-mono text-[11px] font-semibold text-sky-300">
              Voice Respond Speaking...
            </span>
          </div>

          <button
            type="button"
            onClick={() => voiceController.stop()}
            className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 border border-rose-500/40 text-rose-200 hover:text-white transition-all text-[11px] font-mono cursor-pointer"
          >
            <Square className="w-3 h-3 fill-current" />
            <span>Stop Audio</span>
          </button>
        </div>
      )}

      {/* Messages Scroll Area */}
      <div className="flex-1 overflow-y-auto px-3 sm:px-6 py-4 sm:py-6 space-y-4 sm:space-y-6">
        {messages.length === 0 ? (
          /* Empty State / Celestial Visual Portal */
          <div className="max-w-3xl mx-auto h-full flex flex-col justify-center items-center text-center py-6 sm:py-10 animate-in fade-in duration-200">
            {/* Header Kicker */}
            <div className="mb-3 flex flex-wrap items-center justify-center gap-1.5 sm:gap-2 text-[11px] sm:text-xs font-semibold uppercase tracking-widest text-sky-400">
              <span className="inline-block h-1.5 w-1.5 rounded-full bg-sky-400 animate-pulse" />
              <span>Multi-Route Institutional Engine</span>
              <span className="text-slate-600" aria-hidden="true">·</span>
              <span className="text-slate-400">Interactive Space Nexus</span>
            </div>

            <h2 className="text-2xl sm:text-4xl font-bold tracking-tight text-white mb-2 [text-wrap:balance]">
              Amypo Institutional Assistant
            </h2>
            <p className="text-xs sm:text-sm text-slate-300 max-w-lg mb-6 leading-relaxed">
              Instant answers verified through dual SQL-Vector routing with confidence telemetry and automated voice synthesis.
            </p>

            {/* Circular Space Motion Animation Compact Preview */}
            <div className="w-72 h-72 sm:w-80 sm:h-80 mb-6 relative flex items-center justify-center">
              <CircularSpaceCanvas
                compact={true}
                activePath={activePath}
                isSpeaking={voiceController?.isSpeaking}
                onRunSampleQuery={(q) => onSendMessage(q)}
                className="w-full h-full"
              />
            </div>

            {/* 3 Visual Pillars */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 sm:gap-3 w-full max-w-2xl mb-6 text-left">
              <div className="p-3.5 rounded-2xl bg-slate-900/80 border border-slate-800 shadow-sm flex items-start gap-2.5">
                <div className="p-1.5 rounded-xl bg-emerald-500/10 text-emerald-400 border border-emerald-500/25 shrink-0">
                  <Zap className="w-4 h-4" />
                </div>
                <div>
                  <div className="text-xs font-semibold text-white">Multi-Route Engine</div>
                  <div className="text-[11px] text-slate-400 leading-tight mt-0.5">
                    Cache (&lt;10ms), SQL DB, Vector &amp; LLM
                  </div>
                </div>
              </div>

              <div className="p-3.5 rounded-2xl bg-slate-900/80 border border-slate-800 shadow-sm flex items-start gap-2.5">
                <div className="p-1.5 rounded-xl bg-sky-500/10 text-sky-400 border border-sky-500/25 shrink-0">
                  <Volume2 className="w-4 h-4" />
                </div>
                <div>
                  <div className="text-xs font-semibold text-white">Voice Responding</div>
                  <div className="text-[11px] text-slate-400 leading-tight mt-0.5">
                    Synthesized speech readout with audio waves
                  </div>
                </div>
              </div>

              <div className="p-3.5 rounded-2xl bg-slate-900/80 border border-slate-800 shadow-sm flex items-start gap-2.5">
                <div className="p-1.5 rounded-xl bg-indigo-500/10 text-indigo-300 border border-indigo-500/25 shrink-0">
                  <Lock className="w-4 h-4" />
                </div>
                <div>
                  <div className="text-xs font-semibold text-white">Campus Private</div>
                  <div className="text-[11px] text-slate-400 leading-tight mt-0.5">
                    100% self-hosted — zero external leakage
                  </div>
                </div>
              </div>
            </div>

            {/* Prompt Starter Pills */}
            <div className="w-full max-w-2xl space-y-2 text-left">
              <div className="flex items-center justify-between px-1">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Sample Pipeline Inquiries
                </span>
                <span className="text-[11px] font-mono text-sky-400">
                  Session: <span className="font-semibold text-white">#{userId}</span>
                </span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 sm:gap-2.5">
                {suggestions.map((item, index) => {
                  const Icon = item.icon;
                  return (
                    <button
                      key={index}
                      type="button"
                      onClick={() => onSendMessage(item.question)}
                      className="p-3.5 rounded-2xl bg-[#0e1422] hover:bg-[#131b2e] border border-white/[0.08] hover:border-sky-500/30 text-left transition-all duration-150 group cursor-pointer shadow-xs"
                    >
                      <div className="flex items-center justify-between gap-2 mb-1">
                        <span className="text-[13px] font-semibold text-white group-hover:text-sky-300 transition-colors">
                          {item.label}
                        </span>
                        <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-black/40 text-slate-300 group-hover:text-sky-300 transition-colors flex items-center gap-1 border border-white/10 shrink-0">
                          <Icon className="w-2.5 h-2.5" />
                          {item.badge}
                        </span>
                      </div>
                      <p className="text-xs text-slate-300 line-clamp-2 leading-relaxed">
                        {item.question}
                      </p>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        ) : (
          /* Message Stream */
          <div className="max-w-4xl mx-auto space-y-4 sm:space-y-6">
            {messages.map((message) => {
              const isUser = message.role === "user";
              const isSpeakingThisMsg =
                voiceController?.isSpeaking && voiceController?.currentSpeakingId === message.id;
              const isExternal = Boolean(
                message.isExternalKnowledge ||
                (message.trace?.path === "llm" && (!message.sources?.length || message.sources?.some(s => s.record_id?.startsWith("external:")))) ||
                message.content.includes("not from the institutional database") ||
                message.content.includes("External Knowledge") ||
                message.content.includes("not from the database")
              );

              return (
                <div
                  key={message.id}
                  className={cn(
                    "flex gap-2.5 sm:gap-4 transition-all duration-200 animate-message-fade-in",
                    isUser ? "justify-end" : "justify-start"
                  )}
                >
                  {/* Assistant Avatar */}
                  {!isUser && (
                    <div className="shrink-0 w-8 h-8 sm:w-9 sm:h-9 rounded-2xl bg-slate-900 border border-slate-800 flex items-center justify-center text-sky-400 shadow-md mt-1">
                      <Bot className="w-4 h-4" />
                    </div>
                  )}

                  {/* Message Bubble Container */}
                  <div
                    className={cn(
                      "flex flex-col max-w-[92%] sm:max-w-[82%]",
                      isUser ? "items-end" : "items-start"
                    )}
                  >
                    {/* User Bubble */}
                    {isUser ? (
                      <div className="rounded-2xl rounded-tr-sm px-4 py-3 bg-gradient-to-r from-sky-600 to-indigo-600 border border-sky-400/30 text-white shadow-lg shadow-sky-950/40 text-[14.5px] leading-relaxed break-words">
                        <p className="whitespace-pre-wrap">{message.content}</p>
                        <div className="mt-1.5 flex items-center justify-end gap-1.5 text-[10px] text-sky-100/80 font-mono">
                          <span suppressHydrationWarning>{message.timestamp}</span>
                        </div>
                      </div>
                    ) : (
                      /* Assistant Bubble */
                      <div className="w-full rounded-2xl rounded-tl-sm p-4 sm:p-5 bg-[#0e1422] border border-white/[0.08] shadow-xl space-y-3.5 text-slate-100 break-words backdrop-blur-xl">
                        {/* Top Action Bar (Voice, Copy, Feedback) */}
                        <div className="flex items-center justify-between pb-2 border-b border-white/[0.06]">
                          <div className="flex items-center gap-1.5 text-xs text-slate-300">
                            {/* Voice Respond (Speak / Stop) Button */}
                            {voiceController && (
                              <button
                                type="button"
                                onClick={() => voiceController.toggle(message.content, message.id)}
                                className={cn(
                                  "flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-mono transition-all cursor-pointer border",
                                  isSpeakingThisMsg
                                    ? "bg-sky-500/20 border-sky-400/50 text-sky-200 shadow-xs"
                                    : "bg-white/[0.04] hover:bg-white/[0.08] border-white/10 text-slate-300 hover:text-white"
                                )}
                                title={isSpeakingThisMsg ? "Stop speaking" : "Read response aloud"}
                                aria-label={isSpeakingThisMsg ? "Stop speaking response" : "Read response aloud"}
                              >
                                {isSpeakingThisMsg ? (
                                  <>
                                    <div className="flex items-center gap-0.5">
                                      <span className="w-0.5 bg-sky-400 rounded-full animate-soundwave-1" />
                                      <span className="w-0.5 bg-sky-400 rounded-full animate-soundwave-2" />
                                      <span className="w-0.5 bg-sky-400 rounded-full animate-soundwave-3" />
                                    </div>
                                    <span className="text-[10px] text-sky-200">Speaking</span>
                                  </>
                                ) : (
                                  <>
                                    <Volume2 className="w-3.5 h-3.5 text-slate-300" />
                                    <span className="text-[10px] hidden sm:inline text-slate-300">Voice</span>
                                  </>
                                )}
                              </button>
                            )}

                            {/* Feedback Ratings */}
                            <div className="flex items-center gap-0.5 border-l border-white/10 pl-1.5 ml-0.5">
                              <button
                                type="button"
                                onClick={() => handleFeedback(message.id, "thumbs_up")}
                                className={cn(
                                  "p-1 rounded-lg transition-colors cursor-pointer",
                                  feedbackMap[message.id] === "thumbs_up"
                                    ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                                    : "hover:bg-white/10 text-slate-400 hover:text-emerald-400"
                                )}
                                title="Good response"
                                aria-label="Rate response positively"
                              >
                                <ThumbsUp className="w-3.5 h-3.5" />
                              </button>
                              <button
                                type="button"
                                onClick={() => handleFeedback(message.id, "thumbs_down")}
                                className={cn(
                                  "p-1 rounded-lg transition-colors cursor-pointer",
                                  feedbackMap[message.id] === "thumbs_down"
                                    ? "bg-rose-500/20 text-rose-300 border border-rose-500/40"
                                    : "hover:bg-white/10 text-slate-400 hover:text-rose-400"
                                )}
                                title="Needs improvement"
                                aria-label="Rate response negatively"
                              >
                                <ThumbsDown className="w-3.5 h-3.5" />
                              </button>
                            </div>

                            {/* Copy Text Button */}
                            <button
                              type="button"
                              onClick={() => handleCopyText(message.content, message.id)}
                              className="p-1 rounded-lg hover:bg-white/10 text-slate-400 hover:text-white transition-colors cursor-pointer"
                              title="Copy answer"
                              aria-label="Copy answer to clipboard"
                            >
                              {copiedMsgId === message.id ? (
                                <Check className="w-3.5 h-3.5 text-emerald-400" />
                              ) : (
                                <Copy className="w-3.5 h-3.5" />
                              )}
                            </button>
                          </div>

                          {/* Down Arrow Toggle for Details */}
                          <button
                            type="button"
                            onClick={() => toggleDetails(message.id)}
                            className={cn(
                              "flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-mono transition-all border cursor-pointer select-none",
                              expandedDetailsMap[message.id]
                                ? "bg-sky-500/15 border-sky-500/40 text-sky-200 shadow-xs"
                                : "bg-white/[0.04] hover:bg-white/[0.08] border-white/10 text-slate-300 hover:text-white"
                            )}
                            title={expandedDetailsMap[message.id] ? "Hide technical details" : "Show source & technical details"}
                          >
                            <span className="text-[11px] font-sans font-medium">Details</span>
                            <ChevronDown
                              className={cn(
                                "w-3.5 h-3.5 transition-transform duration-200",
                                expandedDetailsMap[message.id] && "rotate-180 text-sky-400"
                              )}
                            />
                          </button>
                        </div>

                        {/* Answer Body - Clean Output with High Contrast Readability */}
                        <div className="text-[15px] leading-relaxed text-slate-100 font-sans">
                          <FormattedMessageContent content={message.content} />
                        </div>

                        {message.sources && message.sources.length > 0 && (
                          <SourceCitationChip sources={message.sources} />
                        )}

                        {/* Collapsible Details Drawer - Revealed ONLY after clicking dropdown */}
                        {expandedDetailsMap[message.id] && (
                          <div className="pt-3 border-t border-white/10 space-y-3 animate-in fade-in slide-from-top-1 duration-150">
                            {/* Origin Indicators & Confidence Percentage */}
                            <div className="flex flex-wrap items-center gap-2 p-2.5 rounded-xl bg-slate-950/70 border border-white/10">
                              {/* Source Origin Pill with Colored Dots: Green = Database, Orange = LLM, Blue = Internet */}
                              {(() => {
                                const isDb = Boolean(
                                  message.isDatabaseBacked ??
                                  (message.trace?.path === "sql" ||
                                    (message.sources && message.sources.length > 0 && !isExternal))
                                );
                                const isLlm = message.trace?.path === "llm" || Boolean(message.trace?.model);
                                const isIndexed = message.trace?.path === "vector" && Boolean(message.sources?.length);

                                if (isDb) {
                                  return (
                                    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                                      <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                                      <span>Database</span>
                                    </span>
                                  );
                                }
                                if (isIndexed) {
                                  return (
                                    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-blue-500/15 text-blue-300 border border-blue-500/30">
                                      <span className="w-2 h-2 rounded-full bg-blue-400 animate-pulse" />
                                      <span>Local Knowledge Index</span>
                                    </span>
                                  );
                                }
                                if (isLlm) {
                                  return (
                                    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-orange-500/15 text-orange-300 border border-orange-500/30">
                                      <span className="w-2 h-2 rounded-full bg-orange-400 animate-pulse" />
                                      <span>Local Model</span>
                                    </span>
                                  );
                                }
                                return (
                                  <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                                    <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                                    <span>Database</span>
                                  </span>
                                );
                              })()}

                              {/* Confidence Percentage Badge */}
                              {message.confidence !== undefined && (
                                <ConfidenceBadge confidence={message.confidence} />
                              )}

                              {/* Routing Path & Latency */}
                              {message.trace?.path && (
                                <button
                                  type="button"
                                  onClick={() => onSelectTrace(message)}
                                  title="Click to inspect full routing trace"
                                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-mono font-medium bg-slate-900 hover:bg-slate-800 text-slate-300 hover:text-sky-300 border border-slate-700 transition-colors cursor-pointer"
                                >
                                  {getPathIcon(message.trace.path)}
                                  <span className="uppercase">{message.trace.path}</span>
                                  {message.trace.latencyMs && (
                                    <span className="text-[10px] text-slate-400">
                                      • {message.trace.latencyMs}ms
                                    </span>
                                  )}
                                  <ArrowUpRight className="w-3 h-3 ml-0.5 opacity-60" />
                                </button>
                              )}
                            </div>

                            {/* Guardrail Notice inside dropdown */}
                            {message.guardrailStatus && message.guardrailStatus !== "VERIFIED_SAFE" && (
                              <div className="flex items-center gap-2 p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-200 text-xs">
                                <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0" />
                                <span><strong>Security Guardrail Active:</strong> {message.guardrailStatus}</span>
                              </div>
                            )}

                          </div>
                        )}

                        {/* Suggested Follow-up Pills */}
                        {message.suggestedFollowups && message.suggestedFollowups.length > 0 && (
                          <div className="pt-2 mt-2 border-t border-white/10 space-y-1.5 animate-message-fade-in">
                            <div className="flex items-center gap-1.5 text-[11px] font-mono text-sky-400">
                              <Sparkles className="w-3 h-3 text-sky-400 animate-pulse" />
                              <span>Related Follow-ups:</span>
                            </div>
                            <div className="flex flex-wrap gap-1.5">
                              {message.suggestedFollowups.map((followup, idx) => (
                                <button
                                  key={idx}
                                  type="button"
                                  onClick={() => onSendMessage(followup)}
                                  className="text-left text-xs px-2.5 py-1 rounded-xl bg-white/[0.04] hover:bg-slate-800 text-slate-300 hover:text-white border border-white/10 hover:border-slate-700 transition-all flex items-center gap-1.5 group cursor-pointer"
                                >
                                  <span>{followup}</span>
                                  <ArrowUpRight className="w-3 h-3 opacity-50 group-hover:opacity-100 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 transition-transform text-sky-400" />
                                </button>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </div>

                  {/* User Avatar */}
                  {isUser && (
                    <div className="shrink-0 w-8 h-8 sm:w-9 sm:h-9 rounded-2xl bg-slate-900 border border-slate-800 flex items-center justify-center text-sky-400 mt-1 shadow-md">
                      {currentRole === "student" ? (
                        <GraduationCap className="w-4 h-4 text-sky-400" />
                      ) : (
                        <ShieldCheck className="w-4 h-4 text-indigo-400" />
                      )}
                    </div>
                  )}
                </div>
              );
            })}

            {/* Loading Indicator with Particle Pulse */}
            {isLoading && (
              <div className="flex gap-2.5 sm:gap-4 items-start animate-message-fade-in">
                <div className="shrink-0 w-8 h-8 sm:w-9 sm:h-9 rounded-2xl bg-slate-900 border border-slate-800 text-sky-400 flex items-center justify-center shadow-md">
                  <Bot className="w-4 h-4 animate-spin" />
                </div>
                <div className="p-3.5 sm:p-4 rounded-2xl rounded-tl-sm bg-[#0d131f]/90 border border-slate-800 text-xs text-slate-300 flex items-center gap-3 shadow-lg">
                  <div className="flex gap-1.5">
                    <span className="w-2 h-2 rounded-full bg-sky-400 animate-bounce [animation-delay:-0.3s]" />
                    <span className="w-2 h-2 rounded-full bg-indigo-400 animate-bounce [animation-delay:-0.15s]" />
                    <span className="w-2 h-2 rounded-full bg-amber-400 animate-bounce" />
                  </div>
                  <span className="text-[11px] sm:text-xs font-mono text-sky-200">
                    Resolving orbital route, database &amp; citations...
                  </span>
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* Input Composer Console */}
      <div className="p-3 sm:p-5 border-t border-white/[0.08] bg-[#090d16]/95 backdrop-blur-2xl shrink-0">
        <div className="max-w-4xl mx-auto space-y-2">
          <form
            onSubmit={handleSubmit}
            className="relative flex items-end gap-1.5 sm:gap-2 p-1.5 sm:p-2 rounded-2xl bg-[#0e1422] border border-white/[0.08] focus-within:border-sky-500/50 focus-within:ring-2 focus-within:ring-sky-500/20 transition-all shadow-xl"
          >
            {/* Auto-expanding Textarea */}
            <textarea
              ref={textareaRef}
              value={input}
              onChange={(e) => {
                setInput(e.target.value);
                e.target.style.height = "auto";
                e.target.style.height = `${Math.min(e.target.scrollHeight, 180)}px`;
              }}
              onKeyDown={handleKeyDown}
              placeholder={`Ask as ${currentRole === "student" ? `Student #${userId}` : "Staff"}... (Enter to send)`}
              rows={1}
              suppressHydrationWarning
              className="flex-1 max-h-36 bg-transparent text-sm sm:text-[14.5px] text-white placeholder:text-slate-400 px-2 sm:px-3 py-1.5 sm:py-2 outline-none resize-none leading-relaxed min-w-0"
            />

            <div className="flex items-center gap-1 sm:gap-1.5 pb-0.5 shrink-0">
              {/* Voice Mic Button */}
              <VoiceMicButton
                onTranscript={handleVoiceTranscript}
                onStartListening={() => voiceController?.stop()}
                disabled={isLoading}
              />

              {/* Submit Button */}
              <button
                type="submit"
                disabled={!input.trim() || isLoading}
                aria-label="Send message"
                suppressHydrationWarning
                className={cn(
                  "p-2 sm:p-2.5 rounded-xl transition-all duration-200 flex items-center justify-center cursor-pointer select-none shadow-md",
                  input.trim() && !isLoading
                    ? "bg-gradient-to-r from-sky-500 to-blue-600 hover:from-sky-400 hover:to-blue-500 text-white shadow-sky-950/40"
                    : "bg-white/5 text-slate-600 border border-white/5 cursor-not-allowed"
                )}
              >
                <Send className="w-4 h-4" />
              </button>
            </div>
          </form>

          {/* Quick status line, LLM Toggle, & Auto-Voice Response Toggle */}
          <div className="flex flex-col sm:flex-row items-center justify-between gap-1.5 text-[10px] sm:text-[11px] text-slate-400 px-1 font-mono">
            <div className="flex items-center gap-1.5 sm:gap-2">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
              <span>Self-Hosted Local Engine</span>
              <span className="hidden sm:inline opacity-70">• SQLite + FastEmbed + FAISS</span>
            </div>

            <div className="flex items-center gap-2">
              {/* Auto Voice Response Toggle */}
              {voiceController && (
                <button
                  type="button"
                  onClick={() => voiceController.setAutoSpeak((prev) => !prev)}
                  title={`Click to toggle Auto Voice Response (Currently ${voiceController.autoSpeak ? "ON" : "OFF"})`}
                  className={cn(
                    "flex items-center gap-1.5 px-2.5 py-0.5 rounded-md border text-[11px] font-sans font-medium transition-all cursor-pointer select-none",
                    voiceController.autoSpeak
                      ? "bg-sky-500/15 text-sky-200 border-sky-500/40"
                      : "bg-slate-900/60 text-slate-400 hover:text-slate-200 border-slate-800"
                  )}
                >
                  {voiceController.autoSpeak ? (
                    <Volume2 className="w-3 h-3 text-sky-400 animate-pulse" />
                  ) : (
                    <VolumeX className="w-3 h-3 text-slate-500" />
                  )}
                  <span>Auto-Voice:</span>
                  <span className={cn("px-1 py-0.2 rounded text-[10px] font-bold font-mono", voiceController.autoSpeak ? "bg-sky-500 text-slate-950" : "bg-white/10 text-slate-400")}>
                    {voiceController.autoSpeak ? "ON" : "OFF"}
                  </span>
                </button>
              )}

                {/* LLM Toggle */}
              {onToggleLlm && (
                <button
                  type="button"
                  onClick={onToggleLlm}
                  title={`Toggle between Local model evidence selection and Direct Verbatim Extraction (currently ${useLlm ? "ON" : "OFF"})`}
                  className={cn(
                    "flex items-center gap-1.5 px-2 py-0.5 rounded-md border text-[11px] font-sans font-medium transition-all cursor-pointer select-none",
                    useLlm
                      ? "bg-amber-500/15 text-amber-200 border-amber-500/40"
                      : "bg-slate-900/60 text-slate-400 hover:text-slate-200 border-slate-800"
                  )}
                >
                  <Cpu className={cn("w-3 h-3", useLlm ? "text-amber-400 animate-pulse" : "text-slate-500")} />
                  <span>LLM:</span>
                  <span className={cn("px-1 py-0.2 rounded text-[10px] font-bold font-mono", useLlm ? "bg-amber-500 text-slate-950" : "bg-white/10 text-slate-400")}>
                    {useLlm ? "ACTIVE" : "OFF"}
                  </span>
                </button>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
