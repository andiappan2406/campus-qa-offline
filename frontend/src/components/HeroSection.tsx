"use client";

import React, { useState } from "react";
import {
  ArrowRight,
  GraduationCap,
  Briefcase,
  Search,
  Sparkles,
  Palette,
} from "lucide-react";
import { UserRole, RoutingPath } from "@/types/chat";
import { StudentIDPicker } from "./StudentIDPicker";
import { DEFAULT_STUDENT_ID, SAMPLE_STUDENT_IDS } from "@/lib/constants";
import { Logo } from "./Logo";
import { MultiRoutePipeline } from "./MultiRoutePipeline";
import { useTheme } from "@/lib/themeContext";

interface HeroSectionProps {
  onSelectRole: (role: UserRole, studentId?: string) => void;
  onRunQuickQuery: (query: string, role: UserRole, studentId?: string) => void;
  studentId?: string;
  onStudentIdChange?: (id: string) => void;
  isSpeaking?: boolean;
  onOpenPrinciples?: () => void;
}

export const HeroSection: React.FC<HeroSectionProps> = ({
  onSelectRole,
  onRunQuickQuery,
  studentId = DEFAULT_STUDENT_ID,
  onStudentIdChange,
  isSpeaking = false,
  onOpenPrinciples,
}) => {
  const [customInput, setCustomInput] = useState("");
  const [activeRolePreview, setActiveRolePreview] = useState<UserRole>("student");
  const [selectedStudentId, setSelectedStudentId] = useState<string>(studentId);
  const [previewRoute, setPreviewRoute] = useState<RoutingPath | null>(null);
  const { theme, setTheme, themes } = useTheme();

  const handleStudentIdChange = (newId: string) => {
    setSelectedStudentId(newId);
    onStudentIdChange?.(newId);
  };

  const studentExamples = [
    { text: "What is my current attendance in CSE301?", path: "sql" as RoutingPath },
    { text: "What are the hostel check-in timings and curfew rules?", path: "cache" as RoutingPath },
    { text: "What is the policy for relative grading and exam cutoffs?", path: "vector" as RoutingPath },
    { text: "What is photosynthesis and how does it convert sunlight?", path: "llm" as RoutingPath },
  ];

  const staffExamples = [
    { text: "Suggest students for Google SDE role", path: "sql" as RoutingPath },
    { text: "What are the examination conduct rules for invigilating faculty?", path: "vector" as RoutingPath },
    { text: "Explain academic regulations for grade moderation", path: "vector" as RoutingPath },
    { text: "Draft a concise rationale for quantum cryptography curriculum", path: "llm" as RoutingPath },
  ];

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (customInput.trim()) {
      onRunQuickQuery(
        customInput.trim(),
        activeRolePreview,
        activeRolePreview === "student" ? selectedStudentId : undefined
      );
    }
  };

  const handleCanvasNodeSelect = (query: string, path: RoutingPath) => {
    setPreviewRoute(path);
    onRunQuickQuery(
      query,
      activeRolePreview,
      activeRolePreview === "student" ? selectedStudentId : undefined
    );
  };

  return (
    <section className="relative min-h-screen overflow-hidden pt-5 pb-14 sm:pt-7 sm:pb-20">
      <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        {/* Clean Top Navigation Bar with Live Theme Switcher */}
        <div className="mb-8 sm:mb-10 flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-[var(--border)]">
          <div className="flex items-center gap-2.5">
            <div className="p-1.5 rounded-xl bg-blue-500/10 border border-blue-500/20">
              <Logo size={24} />
            </div>
            <div>
              <span className="text-sm font-bold tracking-tight text-[var(--foreground)] block leading-none">
                AMYPO
              </span>
              <span className="text-[11px] text-[var(--muted-foreground)] font-medium">
                Campus Intelligence Hub
              </span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex items-center gap-1 p-1 rounded-xl glass-panel">
              <Palette className="w-3.5 h-3.5 text-[var(--muted-foreground)] ml-1.5 mr-0.5" />
              {themes.map((t) => {
                const active = t.id === theme;
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setTheme(t.id)}
                    title={t.description}
                    className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[11px] font-medium transition-all cursor-pointer ${
                      active
                        ? "bg-[var(--primary)] text-[var(--primary-foreground)] shadow-xs"
                        : "text-[var(--muted-foreground)] hover:text-[var(--foreground)] hover:bg-black/5 dark:hover:bg-white/5"
                    }`}
                  >
                    <span
                      className="w-2 h-2 rounded-full border border-black/15"
                      style={{ backgroundColor: t.swatches[1] }}
                    />
                    <span className="hidden sm:inline">{t.name.split(" ")[1] || t.name}</span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 items-center gap-10 lg:grid-cols-12 lg:gap-10">
          {/* Left Column: Headline, Role Cards, Search */}
          <div className="lg:col-span-7 space-y-6">
            {/* Kicker badge */}
            <div className="flex flex-wrap items-center gap-2">
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-sky-500/10 border border-sky-500/20 text-sky-300 text-xs font-mono tracking-wider">
                <span className="w-1.5 h-1.5 rounded-full bg-sky-400 animate-ping" />
                <span className="font-semibold uppercase tracking-widest text-[11px]">
                  Autonomous Multi-Route Intelligence
                </span>
                <span className="text-sky-700">·</span>
                <span className="text-sky-400/80">Self-Hosted Campus Hub</span>
              </div>

              {onOpenPrinciples && (
                <button
                  type="button"
                  onClick={onOpenPrinciples}
                  className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-slate-900/80 hover:bg-slate-800 border border-slate-700/60 hover:border-slate-600 text-slate-300 hover:text-white text-xs font-mono transition-all cursor-pointer shadow-xs group"
                >
                  <Sparkles className="w-3 h-3 text-violet-400 group-hover:rotate-12 transition-transform" />
                  <span className="font-semibold">5 Working Principles</span>
                  <ArrowRight className="w-2.5 h-2.5 text-slate-400 group-hover:translate-x-0.5 transition-transform" />
                </button>
              )}
            </div>

            {/* Headline */}
            <h1 className="text-3xl sm:text-5xl lg:text-6xl font-bold tracking-tight text-[var(--foreground)] leading-[1.12] [text-wrap:balance]">
              Instant, Grounded Answers with{" "}
              <span className="bg-gradient-to-r from-blue-600 via-indigo-500 to-emerald-500 bg-clip-text text-transparent">
                Multi-Route Intelligence.
              </span>
            </h1>

            {/* Description */}
            <p className="max-w-2xl text-sm sm:text-base lg:text-lg text-slate-300 leading-relaxed">
              Synthesized with mathematical citations directly on local campus hardware.
              Routes across <strong className="text-emerald-400 font-semibold">L1 Semantic Cache</strong>,{" "}
              <strong className="text-sky-400 font-semibold">Relational SQL</strong>,{" "}
              <strong className="text-indigo-400 font-semibold">Vector Embeddings</strong>, and{" "}
              <strong className="text-amber-400 font-semibold">Neural SLM</strong> with zero external cloud leaks.
            </p>

            {/* Role Selection Cards */}
            <div className="pt-2">
              <div className="mb-3 flex items-center justify-between text-xs font-medium uppercase tracking-wider text-slate-400">
                <span>Select Institutional Persona to Enter</span>
                {activeRolePreview === "student" && (
                  <span className="hidden sm:inline font-mono text-[11px] text-sky-400 font-semibold">
                    Active Student ID: #{selectedStudentId}
                  </span>
                )}
              </div>

              <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
                {/* Student Role Card */}
                <div
                  onMouseEnter={() => {
                    setActiveRolePreview("student");
                    setPreviewRoute("sql");
                  }}
                  className={`group relative flex flex-col justify-between rounded-2xl border p-5 text-left transition-all duration-200 cursor-pointer glass-panel-interactive ${
                    activeRolePreview === "student"
                      ? "border-blue-500/50 ring-2 ring-blue-500/20 shadow-lg"
                      : "border-[var(--border)] hover:border-blue-500/35"
                  }`}
                  onClick={() => onSelectRole("student", selectedStudentId)}
                >
                  <div className="flex w-full items-center justify-between">
                    <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-sky-500/10 text-sky-400 border border-sky-500/25 shadow-xs">
                      <GraduationCap className="h-5 w-5" />
                    </span>
                    <button
                      type="button"
                      suppressHydrationWarning
                      onClick={(e) => {
                        e.stopPropagation();
                        onSelectRole("student", selectedStudentId);
                      }}
                      className="text-xs font-semibold text-sky-300 group-hover:translate-x-1 transition-transform flex items-center gap-1 cursor-pointer py-1 px-2.5 rounded-lg bg-sky-500/15 border border-sky-500/30 hover:bg-sky-500/25"
                    >
                      Enter Portal <ArrowRight className="h-3.5 w-3.5" />
                    </button>
                  </div>

                  <div className="mt-4">
                    <h2 className="text-base sm:text-lg font-bold text-white group-hover:text-sky-200">
                      Student Portal
                    </h2>
                    <p className="mt-1 text-xs text-slate-400 leading-snug">
                      Access grades, attendance rates, course syllabi, fee deadlines, and hostel policies.
                    </p>
                  </div>

                  {/* Student ID Combobox directly in the card */}
                  <div
                    className="mt-3.5 pt-3 border-t border-white/10 flex items-center justify-between gap-2"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <span className="text-[11px] text-slate-400">
                      Profile ID:
                    </span>
                    <StudentIDPicker
                      value={selectedStudentId}
                      onChange={handleStudentIdChange}
                      availableIds={SAMPLE_STUDENT_IDS}
                      compact={true}
                    />
                  </div>
                </div>

                {/* Staff Role Card */}
                <div
                  onMouseEnter={() => {
                    setActiveRolePreview("staff");
                    setPreviewRoute("vector");
                  }}
                  className={`group relative flex flex-col justify-between rounded-2xl border p-5 text-left transition-all duration-200 cursor-pointer glass-panel-interactive ${
                    activeRolePreview === "staff"
                      ? "border-indigo-500/50 ring-2 ring-indigo-500/20 shadow-lg"
                      : "border-[var(--border)] hover:border-indigo-500/35"
                  }`}
                  onClick={() => onSelectRole("staff")}
                >
                  <div className="flex w-full items-center justify-between">
                    <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-500/10 text-indigo-300 border border-indigo-500/25 shadow-xs">
                      <Briefcase className="h-5 w-5" />
                    </span>
                    <button
                      type="button"
                      suppressHydrationWarning
                      onClick={(e) => {
                        e.stopPropagation();
                        onSelectRole("staff");
                      }}
                      className="text-xs font-semibold text-indigo-300 group-hover:translate-x-1 transition-transform flex items-center gap-1 cursor-pointer py-1 px-2.5 rounded-lg bg-indigo-500/15 border border-indigo-500/30 hover:bg-indigo-500/25"
                    >
                      Enter Portal <ArrowRight className="h-3.5 w-3.5" />
                    </button>
                  </div>

                  <div className="mt-4">
                    <h2 className="text-base sm:text-lg font-bold text-white group-hover:text-indigo-200">
                      Faculty &amp; Staff Deck
                    </h2>
                    <p className="mt-1 text-xs text-slate-400 leading-snug">
                      Institutional governance, examination protocols, syllabus cutoffs, and regulatory charters.
                    </p>
                  </div>

                  <div className="mt-3.5 pt-3 border-t border-white/10 flex items-center justify-between gap-2 text-[11px] text-slate-400">
                    <span>Staff Context:</span>
                    <span className="font-mono text-[10px] font-semibold text-indigo-300 bg-indigo-500/10 px-2 py-0.5 rounded border border-indigo-500/25">
                      Policy &amp; Handbook
                    </span>
                  </div>
                </div>
              </div>
            </div>

            {/* Quick Search Input Box */}
            <form onSubmit={handleSearchSubmit} className="pt-1">
              <div className="relative flex items-center rounded-2xl border border-white/10 bg-slate-900/90 p-1.5 shadow-xl focus-within:border-sky-500/50 focus-within:ring-2 focus-within:ring-sky-500/20 transition-all backdrop-blur-xl">
                <Search className="ml-3 h-4 w-4 text-sky-400 shrink-0" />
                <input
                  type="text"
                  suppressHydrationWarning
                  value={customInput}
                  onChange={(e) => setCustomInput(e.target.value)}
                  placeholder={
                    activeRolePreview === "student"
                      ? `Ask as Student #${selectedStudentId} (e.g. "What is my attendance?")`
                      : 'Ask institutional governance (e.g. "What is the policy for relative grading?")'
                  }
                  className="w-full min-w-0 bg-transparent px-3 py-2 text-xs sm:text-sm text-white placeholder:text-slate-500 focus:outline-none"
                />
                <button
                  type="submit"
                  suppressHydrationWarning
                  className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-sky-500 to-blue-600 hover:from-sky-400 hover:to-blue-500 px-4 py-2 text-xs font-semibold text-white transition cursor-pointer shrink-0 shadow-md shadow-sky-950/40"
                >
                  <span>Query</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </div>
            </form>

            {/* Quick Inquiries Pills with orbital route preview */}
            <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
              <span className="font-semibold text-slate-300 text-[11px] sm:text-xs">
                Quick routes:
              </span>
              {(activeRolePreview === "student" ? studentExamples : staffExamples).map(
                (q, idx) => (
                  <button
                    key={idx}
                    type="button"
                    suppressHydrationWarning
                    onMouseEnter={() => setPreviewRoute(q.path)}
                    onClick={() =>
                      onRunQuickQuery(
                        q.text,
                        activeRolePreview,
                        activeRolePreview === "student" ? selectedStudentId : undefined
                      )
                    }
                    className="cursor-pointer text-left text-slate-300 bg-slate-900/80 hover:bg-slate-800 hover:text-sky-300 px-3 py-1.5 rounded-xl border border-slate-800 hover:border-slate-700 text-[11px] sm:text-xs transition-all duration-150 shadow-xs select-none flex items-center gap-1.5"
                  >
                    <span
                      className={`w-1.5 h-1.5 rounded-full ${
                        q.path === "cache"
                          ? "bg-emerald-400"
                          : q.path === "sql"
                          ? "bg-sky-400"
                          : q.path === "vector"
                          ? "bg-indigo-400"
                          : "bg-amber-400"
                      }`}
                    />
                    <span>&ldquo;{q.text}&rdquo;</span>
                  </button>
                )
              )}
            </div>
          </div>

          {/* Right Column: Interactive Multi-Route Pipeline */}
          <div className="lg:col-span-5 flex flex-col items-center justify-center">
            <div className="relative w-full max-w-lg rounded-3xl glass-panel shadow-2xl p-3 sm:p-4 overflow-hidden flex flex-col justify-between gap-3">
              {/* Top Card Header */}
              <div className="relative z-10 flex items-center justify-between px-1 pt-1 pb-2.5 border-b border-[var(--border)]">
                <div className="flex items-center gap-2">
                  <div className="p-1.5 rounded-xl bg-sky-500/10 border border-sky-500/20 text-sky-500">
                    <Logo size={22} />
                  </div>
                  <div>
                    <span className="text-[10px] font-mono uppercase tracking-widest text-sky-500 block font-semibold">
                      Live Routing Engine
                    </span>
                    <span className="text-xs font-bold text-[var(--foreground)]">
                      AMYPO Multi-Route Pipeline
                    </span>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <span className="inline-flex items-center gap-1.5 text-[10px] font-mono text-emerald-600 dark:text-emerald-400 bg-emerald-500/10 border border-emerald-500/25 px-2.5 py-0.5 rounded-full font-medium">
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
                    4 Engines Ready
                  </span>
                </div>
              </div>

              {/* Interactive Multi-Route Pipeline */}
              <div className="relative w-full flex-1 flex items-center justify-center">
                <MultiRoutePipeline
                  activePath={previewRoute}
                  isSpeaking={isSpeaking}
                  onRunSampleQuery={handleCanvasNodeSelect}
                />
              </div>

              {/* Bottom Interactive HUD Telemetry */}
              <div className="relative z-10 grid grid-cols-3 gap-2 pt-2 border-t border-[var(--border)] text-[10px] font-mono text-[var(--muted-foreground)]">
                <div className="p-2 rounded-xl bg-[var(--surface-subtle-bg)] border border-[var(--border)] text-center">
                  <span className="text-[var(--muted-foreground)] block">Confidentiality</span>
                  <span className="font-semibold text-emerald-500">100% On-Campus</span>
                </div>
                <div className="p-2 rounded-xl bg-[var(--surface-subtle-bg)] border border-[var(--border)] text-center">
                  <span className="text-[var(--muted-foreground)] block">Voice Engine</span>
                  <span className="font-semibold text-sky-500">Speech Audio</span>
                </div>
                <div className="p-2 rounded-xl bg-[var(--surface-subtle-bg)] border border-[var(--border)] text-center">
                  <span className="text-[var(--muted-foreground)] block">Routing Latency</span>
                  <span className="font-semibold text-amber-500">&lt; 10ms Cache</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};
