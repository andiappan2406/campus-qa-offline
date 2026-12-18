"use client";

import React, { useState, useEffect, useRef } from "react";
import {
  Activity,
  Trash2,
  Zap,
  Database,
  Search,
  Cpu,
  GraduationCap,
  ShieldCheck,
  Briefcase,
  Volume2,
  VolumeX,
  Command,
  Bot,
  Sparkles,
  TrendingUp,
  FileText,
  ChevronDown,
  SlidersHorizontal,
  Palette,
  Check,
} from "lucide-react";
import { DatabaseHealthStatus, RoutingPath, UserRole } from "@/types/chat";
import { cn } from "@/lib/utils";
import { Logo } from "./Logo";
import { VoiceResponseController } from "@/lib/useVoiceResponse";
import { useTheme } from "@/lib/themeContext";

interface HeaderProps {
  currentRole: UserRole;
  username: string;
  onSignOut: () => void;
  signingOut: boolean;
  lastRoutingPath?: RoutingPath | null;
  lastLatencyMs?: number | null;
  isTraceOpen: boolean;
  onToggleTrace: () => void;
  onClearChat: () => void;
  messageCount: number;
  useLlm?: boolean;
  onToggleLlm?: () => void;
  onOpenPlacementMatcher?: () => void;
  onOpenQuiz?: () => void;
  onOpenCommandPalette?: () => void;
  onOpenPrinciples?: () => void;
  onOpenCopilot?: () => void;
  onOpenPdfModal?: () => void;
  voiceController?: VoiceResponseController;
}

export function Header({
  currentRole,
  username,
  onSignOut,
  signingOut,
  lastRoutingPath,
  lastLatencyMs,
  isTraceOpen,
  onToggleTrace,
  onClearChat,
  messageCount,
  useLlm = true,
  onToggleLlm,
  onOpenPlacementMatcher,
  onOpenQuiz,
  onOpenCommandPalette,
  onOpenPrinciples,
  onOpenCopilot,
  onOpenPdfModal,
  voiceController,
}: HeaderProps) {
  const getPathBadge = (path: RoutingPath) => {
    switch (path) {
      case "cache":
        return {
          icon: Zap,
          label: "Cache",
          classes: "bg-emerald-500/10 text-emerald-300 border-emerald-500/25",
        };
      case "sql":
        return {
          icon: Database,
          label: "SQL DB",
          classes: "bg-sky-500/10 text-sky-300 border-sky-500/25",
        };
      case "vector":
        return {
          icon: Search,
          label: "Vector",
          classes: "bg-indigo-500/10 text-indigo-300 border-indigo-500/25",
        };
      case "llm":
        return {
          icon: Cpu,
          label: "LLM",
          classes: "bg-amber-500/10 text-amber-300 border-amber-500/25",
        };
      default:
        return null;
    }
  };

  const pathBadge = lastRoutingPath ? getPathBadge(lastRoutingPath) : null;
  const isStudent = currentRole === "student";

  const [dbStatus, setDbStatus] = useState<DatabaseHealthStatus | null>(null);
  const [showDbDetails, setShowDbDetails] = useState<boolean>(false);
  const [showToolsMenu, setShowToolsMenu] = useState<boolean>(false);
  const [showThemeMenu, setShowThemeMenu] = useState<boolean>(false);
  const { theme, themeMeta, setTheme, themes } = useTheme();

  const dbRef = useRef<HTMLDivElement>(null);
  const toolsRef = useRef<HTMLDivElement>(null);
  const themeRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (dbRef.current && !dbRef.current.contains(event.target as Node)) {
        setShowDbDetails(false);
      }
      if (toolsRef.current && !toolsRef.current.contains(event.target as Node)) {
        setShowToolsMenu(false);
      }
      if (themeRef.current && !themeRef.current.contains(event.target as Node)) {
        setShowThemeMenu(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  useEffect(() => {
    let isMounted = true;
    const fetchDbStatus = async () => {
      try {
        const res = await fetch("/api/v1/database/status");
        const data = res.ok ? await res.json() : null;
        if (isMounted) {
          setDbStatus(data?.status === "ok" && typeof data.database_engine === "string"
            && Array.isArray(data.institutional_databases) && data.record_counts ? data : null);
        }
      } catch {
        if (isMounted) setDbStatus(null);
      }
    };
    fetchDbStatus();
    const interval = setInterval(fetchDbStatus, 20000);
    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, []);

  return (
    <header className="sticky top-0 z-40 w-full border-b border-white/[0.08] bg-[#090d16]/95 backdrop-blur-2xl">
      <div className="max-w-7xl mx-auto px-3 sm:px-6">
        {/* Main Row */}
        <div className="h-14 sm:h-16 flex items-center justify-between gap-2 sm:gap-4">
          {/* Branding */}
          <div className="flex items-center gap-2.5 sm:gap-3 shrink-0">
            <div className="relative flex items-center justify-center p-1.5 rounded-xl bg-slate-900/90 border border-white/10 shadow-md hover:border-sky-500/40 transition-colors duration-200">
              <Logo size={28} />
              <span
                className="absolute -bottom-0.5 -right-0.5 w-2 h-2 rounded-full bg-emerald-400 border-2 border-[#080c15]"
                title="Campus Autonomous Intelligence: Online"
              />
            </div>
            <div>
              <div className="flex items-center gap-1.5 sm:gap-2">
                <span className="font-bold text-sm sm:text-base tracking-tight text-white flex items-center gap-1">
                  Amypo <span className="text-sky-400 font-medium">Q&A</span>
                </span>
                <span className="text-[9px] sm:text-[10px] font-mono font-medium px-1.5 py-0.5 rounded-md bg-sky-500/10 text-sky-400 border border-sky-500/20 hidden sm:inline-block">
                  v2.0 Orbit
                </span>
              </div>
              <p className="text-[10px] sm:text-[11px] text-slate-400 hidden md:block">
                Institutional Intelligence · <span className="text-slate-300 font-medium">Campus Grounded</span>
              </p>
            </div>
          </div>

          <div className="hidden md:flex items-center gap-2 text-xs text-slate-300">
            <span>{isStudent ? "Student" : "Staff"}</span>
            <span className="font-mono font-semibold text-sky-300">{username}</span>
          </div>

          {/* Right Actions: Clean, Streamlined, Professional Bar */}
          <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
            <button type="button" onClick={onSignOut} disabled={signingOut}
              className="rounded-xl border border-slate-700 px-2.5 py-1.5 text-xs font-semibold text-slate-200 hover:bg-slate-800 focus-visible:outline-2 focus-visible:outline-sky-400 disabled:opacity-60">
              {signingOut ? "Signing out…" : "Sign out"}
            </button>
            {/* Live Database Telemetry Indicator */}
            <div ref={dbRef} className="relative hidden md:flex items-center">
              <button
                type="button"
                onClick={() => setShowDbDetails(!showDbDetails)}
                title="Database status"
                aria-expanded={showDbDetails}
                className={cn(
                  "flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl border text-xs font-medium shadow-xs transition-all cursor-pointer select-none",
                  dbStatus
                    ? "bg-slate-900/80 hover:bg-slate-800 text-slate-200 border-slate-800 hover:border-slate-700"
                    : "bg-white/[0.03] text-slate-400 border-white/10 hover:bg-white/[0.07]"
                )}
              >
                <div className="relative flex items-center justify-center">
                  <Database className={cn("w-3.5 h-3.5", dbStatus ? "text-emerald-400" : "text-slate-400")} />
                  <span
                    className={cn(
                      "absolute -bottom-0.5 -right-0.5 w-1.5 h-1.5 rounded-full",
                      dbStatus ? "bg-emerald-400 animate-pulse" : "bg-amber-400"
                    )}
                  />
                </div>
                <span className="font-mono text-[10px] sm:text-[11px] font-semibold text-slate-200">
                  {dbStatus?.database_engine ?? "Unavailable"}
                </span>
              </button>

              {showDbDetails && (
                <div className="absolute right-0 top-full mt-2 w-72 rounded-2xl bg-[#0e1422] border border-white/15 shadow-2xl p-3 z-50 text-xs text-slate-200">
                  <div className="flex items-center justify-between pb-2 border-b border-white/10">
                    <span className="font-bold text-white">Database status</span>
                    {dbStatus?.read_only && <span className="text-sky-300">Read only</span>}
                  </div>
                  {dbStatus ? (
                    <dl className="mt-2 space-y-1.5 text-slate-300">
                      {dbStatus.institutional_databases.map((database) => {
                        const label = { student: "Students", placement: "Placement roles", knowledge: "Policy documents" }[database] ?? database;
                        const count = dbStatus.record_counts[database];
                        return (
                          <div key={database} className="flex justify-between gap-3">
                            <dt>{label}</dt>
                            <dd className="font-mono text-white">{typeof count === "number" ? count.toLocaleString() : "Unavailable"}</dd>
                          </div>
                        );
                      })}
                    </dl>
                  ) : (
                    <p className="mt-2 text-slate-400">Database status is unavailable.</p>
                  )}
                </div>
              )}
            </div>

            {/* Local Model Toggle Button */}
            {onToggleLlm && (
              <button
                type="button"
                onClick={onToggleLlm}
                title={`Local passage selection is ${useLlm ? "ON" : "OFF"}. Click to toggle.`}
                className={cn(
                  "flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl border text-xs font-medium transition-all duration-150 cursor-pointer select-none",
                  useLlm
                    ? "bg-amber-500/15 text-amber-200 border-amber-500/40 shadow-xs"
                    : "bg-slate-900/70 hover:bg-slate-800 text-slate-400 hover:text-white border-slate-800 hover:border-slate-700"
                )}
              >
                <Cpu className={cn("w-3.5 h-3.5 shrink-0", useLlm ? "text-amber-400 animate-pulse" : "text-slate-500")} />
                <span className="font-mono text-[11px] font-semibold flex items-center gap-1">
                  <span>LLM</span>
                  <span className={cn("text-[9px] px-1 py-0.2 rounded font-bold uppercase", useLlm ? "bg-amber-500 text-black" : "bg-white/10 text-slate-400")}>
                    {useLlm ? "ON" : "OFF"}
                  </span>
                </span>
              </button>
            )}

            {/* Academic & Placement Copilot Button */}
            {onOpenCopilot && (
              <button
                type="button"
                onClick={onOpenCopilot}
                title="Open Academic Attendance & GPA Copilot"
                className="hidden xl:flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl border border-slate-800 hover:border-slate-700 bg-slate-900/70 hover:bg-slate-800 text-slate-200 hover:text-white text-xs font-medium transition-all cursor-pointer shadow-xs select-none"
              >
                <TrendingUp className="w-3.5 h-3.5 text-emerald-400" />
                <span className="text-[11px] font-medium">Copilot</span>
                <span className="px-1.5 py-0.2 rounded-full text-[9px] bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 font-bold uppercase tracking-wider">
                  Live
                </span>
              </button>
            )}

            {/* Theme Switcher */}
            <div ref={themeRef} className="relative flex items-center">
              <button
                type="button"
                onClick={() => setShowThemeMenu(!showThemeMenu)}
                title={`Theme: ${themeMeta.name}`}
                className={cn(
                  "flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl border text-xs font-medium transition-all duration-150 cursor-pointer select-none",
                  showThemeMenu
                    ? "bg-emerald-500/15 text-emerald-200 border-emerald-500/40 shadow-xs"
                    : "bg-slate-900/70 hover:bg-slate-800 text-slate-200 hover:text-white border-slate-800 hover:border-slate-700"
                )}
              >
                <Palette className="w-3.5 h-3.5 text-emerald-400" />
                <span className="hidden lg:inline text-[11px] font-medium">{themeMeta.name}</span>
                <span
                  className="w-2 h-2 rounded-full border border-white/30"
                  style={{ backgroundColor: themeMeta.swatches[1] }}
                />
              </button>

              {showThemeMenu && (
                <div className="absolute right-0 top-full mt-2 w-64 rounded-2xl bg-[#0e1422] border border-white/15 shadow-2xl p-2 z-50 text-xs text-slate-200 space-y-1 animate-in fade-in zoom-in-95 duration-150">
                  <div className="px-3 py-1.5 text-[10px] font-semibold text-slate-400 uppercase tracking-wider border-b border-white/10 mb-1">
                    UI Theme
                  </div>
                  {themes.map((t) => {
                    const active = t.id === theme;
                    return (
                      <button
                        key={t.id}
                        type="button"
                        onClick={() => {
                          setTheme(t.id);
                          setShowThemeMenu(false);
                        }}
                        className={cn(
                          "w-full flex items-center justify-between p-2 rounded-xl text-left transition-colors cursor-pointer",
                          active
                            ? "bg-white/[0.1] text-white"
                            : "hover:bg-white/[0.06] text-slate-300 hover:text-white"
                        )}
                      >
                        <div className="flex items-center gap-2.5 min-w-0">
                          <div className="flex -space-x-1 shrink-0">
                            {t.swatches.map((hex, idx) => (
                              <span
                                key={idx}
                                className="w-3.5 h-3.5 rounded-full border border-white/25"
                                style={{ backgroundColor: hex }}
                              />
                            ))}
                          </div>
                          <div className="min-w-0">
                            <div className="font-semibold text-xs truncate">{t.name}</div>
                            <div className="text-[10px] text-slate-400 truncate">{t.description}</div>
                          </div>
                        </div>
                        {active && <Check className="w-3.5 h-3.5 text-emerald-400 shrink-0 ml-1" />}
                      </button>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Tools Dropdown Menu - Clean, Simple, Professional Organization */}
            <div ref={toolsRef} className="relative flex items-center">
              <button
                type="button"
                onClick={() => setShowToolsMenu(!showToolsMenu)}
                title="View All Campus Tools & Engines"
                className={cn(
                  "flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl border text-xs font-medium transition-all duration-150 cursor-pointer select-none",
                  showToolsMenu
                    ? "bg-sky-500/15 text-sky-200 border-sky-500/40 shadow-xs"
                    : "bg-slate-900/70 hover:bg-slate-800 text-slate-200 hover:text-white border-slate-800 hover:border-slate-700"
                )}
              >
                <SlidersHorizontal className="w-3.5 h-3.5 text-sky-400" />
                <span className="text-[11px] font-medium">Tools</span>
                <ChevronDown className={cn("w-3 h-3 text-slate-400 transition-transform duration-150", showToolsMenu && "rotate-180 text-sky-400")} />
              </button>

              {/* Tools Dropdown Content */}
              {showToolsMenu && (
                <div className="absolute right-0 top-full mt-2 w-72 rounded-2xl bg-[#0e1422] border border-white/15 shadow-2xl p-2 z-50 text-xs text-slate-200 space-y-1 animate-in fade-in zoom-in-95 duration-150">
                  <div className="px-3 py-1.5 text-[10px] font-semibold text-slate-400 uppercase tracking-wider border-b border-white/10 mb-1">
                    Campus Intelligence Tools
                  </div>

                  {onOpenPlacementMatcher && (
                    <button
                      type="button"
                      onClick={() => {
                        setShowToolsMenu(false);
                        onOpenPlacementMatcher();
                      }}
                      className="w-full flex items-center justify-between p-2 rounded-xl hover:bg-white/[0.06] text-left transition-colors cursor-pointer text-slate-200 hover:text-white group"
                    >
                      <div className="flex items-center gap-2.5">
                        <div className="p-1.5 rounded-lg bg-amber-500/10 text-amber-400 border border-amber-500/25">
                          <Briefcase className="w-3.5 h-3.5" />
                        </div>
                        <div>
                          <div className="font-semibold text-xs text-white">Role Matcher</div>
                          <div className="text-[10px] text-slate-400">Browse roles and compare recorded skills</div>
                        </div>
                      </div>
                      <span className="text-[9px] px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300 font-bold uppercase">
                        Match
                      </span>
                    </button>
                  )}

                  {onOpenQuiz && (
                    <button
                      type="button"
                      onClick={() => {
                        setShowToolsMenu(false);
                        onOpenQuiz();
                      }}
                      className="w-full flex items-center justify-between p-2 rounded-xl hover:bg-white/[0.06] text-left transition-colors cursor-pointer text-slate-200 hover:text-white group"
                    >
                      <div className="flex items-center gap-2.5">
                        <div className="p-1.5 rounded-lg bg-sky-500/10 text-sky-400 border border-sky-500/25">
                          <GraduationCap className="w-3.5 h-3.5" />
                        </div>
                        <div>
                          <div className="font-semibold text-xs text-white">Skill Quiz</div>
                          <div className="text-[10px] text-slate-400">Technical assessments & self-checks</div>
                        </div>
                      </div>
                      <span className="text-[9px] px-1.5 py-0.5 rounded bg-sky-500/20 text-sky-300 font-bold uppercase">
                        Quiz
                      </span>
                    </button>
                  )}

                  {onOpenPdfModal && (
                    <button
                      type="button"
                      onClick={() => {
                        setShowToolsMenu(false);
                        onOpenPdfModal();
                      }}
                      className="w-full flex items-center justify-between p-2 rounded-xl hover:bg-white/[0.06] text-left transition-colors cursor-pointer text-slate-200 hover:text-white group"
                    >
                      <div className="flex items-center gap-2.5">
                        <div className="p-1.5 rounded-lg bg-rose-500/10 text-rose-400 border border-rose-500/25">
                          <FileText className="w-3.5 h-3.5" />
                        </div>
                        <div>
                          <div className="font-semibold text-xs text-white">PDF Knowledge Docs</div>
                          <div className="text-[10px] text-slate-400">Upload and query campus handbooks</div>
                        </div>
                      </div>
                      <span className="text-[9px] px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-300 font-bold uppercase">
                        Docs
                      </span>
                    </button>
                  )}

                  {onOpenCopilot && (
                    <button
                      type="button"
                      onClick={() => {
                        setShowToolsMenu(false);
                        onOpenCopilot();
                      }}
                      className="w-full flex items-center justify-between p-2 rounded-xl hover:bg-white/[0.06] text-left transition-colors cursor-pointer text-slate-200 hover:text-white group"
                    >
                      <div className="flex items-center gap-2.5">
                        <div className="p-1.5 rounded-lg bg-emerald-500/10 text-emerald-400 border border-emerald-500/25">
                          <TrendingUp className="w-3.5 h-3.5" />
                        </div>
                        <div>
                          <div className="font-semibold text-xs text-white">Academic Copilot</div>
                          <div className="text-[10px] text-slate-400">Attendance & GPA projection simulator</div>
                        </div>
                      </div>
                      <span className="text-[9px] px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300 font-bold uppercase">
                        Live
                      </span>
                    </button>
                  )}

                  {onOpenPrinciples && (
                    <button
                      type="button"
                      onClick={() => {
                        setShowToolsMenu(false);
                        onOpenPrinciples();
                      }}
                      className="w-full flex items-center justify-between p-2 rounded-xl hover:bg-white/[0.06] text-left transition-colors cursor-pointer text-slate-200 hover:text-white group"
                    >
                      <div className="flex items-center gap-2.5">
                        <div className="p-1.5 rounded-lg bg-violet-500/10 text-violet-400 border border-violet-500/25">
                          <Sparkles className="w-3.5 h-3.5" />
                        </div>
                        <div>
                          <div className="font-semibold text-xs text-white">Innovation Principles</div>
                          <div className="text-[10px] text-slate-400">5 autonomous architectural principles</div>
                        </div>
                      </div>
                    </button>
                  )}

                  {/* Voice Speak Toggle Item */}
                  {voiceController && (
                    <button
                      type="button"
                      onClick={() => voiceController.setAutoSpeak((prev) => !prev)}
                      className="w-full flex items-center justify-between p-2 rounded-xl hover:bg-white/[0.06] text-left transition-colors cursor-pointer text-slate-200 hover:text-white group"
                    >
                      <div className="flex items-center gap-2.5">
                        <div className="p-1.5 rounded-lg bg-sky-500/10 text-sky-400 border border-sky-500/25">
                          {voiceController.autoSpeak ? <Volume2 className="w-3.5 h-3.5" /> : <VolumeX className="w-3.5 h-3.5 text-slate-400" />}
                        </div>
                        <div>
                          <div className="font-semibold text-xs text-white">Auto Voice Readout</div>
                          <div className="text-[10px] text-slate-400">Read responses automatically</div>
                        </div>
                      </div>
                      <span className={cn("text-[9px] px-1.5 py-0.5 rounded font-bold uppercase", voiceController.autoSpeak ? "bg-sky-500 text-black" : "bg-white/10 text-slate-400")}>
                        {voiceController.autoSpeak ? "ON" : "OFF"}
                      </span>
                    </button>
                  )}

                  {onOpenCommandPalette && (
                    <button
                      type="button"
                      onClick={() => {
                        setShowToolsMenu(false);
                        onOpenCommandPalette();
                      }}
                      className="w-full flex items-center justify-between p-2 rounded-xl hover:bg-white/[0.06] text-left transition-colors cursor-pointer text-slate-200 hover:text-white group"
                    >
                      <div className="flex items-center gap-2.5">
                        <div className="p-1.5 rounded-lg bg-white/5 text-slate-300 border border-white/10">
                          <Command className="w-3.5 h-3.5" />
                        </div>
                        <div>
                          <div className="font-semibold text-xs text-white">Command Palette</div>
                          <div className="text-[10px] text-slate-400">Search commands and navigation</div>
                        </div>
                      </div>
                      <kbd className="px-1.5 py-0.5 rounded text-[9px] font-mono bg-white/5 text-slate-400 border border-white/10">
                        ⌘K
                      </kbd>
                    </button>
                  )}
                </div>
              )}
            </div>

            {/* Last Route Pill & Side Panel Toggle */}
            <button
              type="button"
              onClick={onToggleTrace}
              title="Toggle Routing Trace panel"
              className={cn(
                "flex items-center gap-1.5 px-2.5 sm:px-3 py-1.5 rounded-xl border text-xs font-medium transition-all duration-150 cursor-pointer select-none",
                isTraceOpen
                  ? "bg-sky-500/20 text-sky-200 border-sky-500/40 shadow-xs"
                  : "bg-slate-900/70 hover:bg-slate-800 text-slate-200 hover:text-white border-slate-800 hover:border-slate-700"
              )}
            >
              <Activity className={cn("w-3.5 h-3.5 shrink-0", isTraceOpen ? "text-sky-400" : "text-sky-400")} />
              <span className="hidden sm:inline font-medium">Trace</span>

              {pathBadge && (
                <span
                  className={cn(
                    "hidden lg:flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-mono border",
                    pathBadge.classes
                  )}
                >
                  <pathBadge.icon className="w-2.5 h-2.5" />
                  <span>{pathBadge.label}</span>
                  {lastLatencyMs !== undefined && lastLatencyMs !== null && (
                    <span className="opacity-75">{lastLatencyMs}ms</span>
                  )}
                </span>
              )}
            </button>

            {/* Clear conversation button */}
            {messageCount > 0 && (
              <button
                type="button"
                onClick={onClearChat}
                title="Reset conversation"
                className="p-1.5 sm:p-2 rounded-xl text-slate-400 hover:text-rose-400 hover:bg-rose-500/10 border border-transparent hover:border-rose-500/20 transition-all cursor-pointer"
              >
                <Trash2 className="w-3.5 h-3.5 sm:w-4 sm:h-4" />
              </button>
            )}
          </div>
        </div>

        {/* Mobile Sub-Bar */}
        <div className="md:hidden pb-2.5 pt-0.5 border-t border-white/5 flex items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-1.5 text-slate-400 text-[11px]">
            {isStudent ? (
              <GraduationCap className="w-3.5 h-3.5 text-sky-400" />
            ) : (
              <ShieldCheck className="w-3.5 h-3.5 text-indigo-400" />
            )}
            <span>{isStudent ? "Student" : "Staff"}</span>
          </div>

          <div className="flex items-center gap-2">
            <span className="font-mono text-[11px] font-semibold text-sky-300">{username}</span>

            {pathBadge && (
              <span
                className={cn(
                  "flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-mono border",
                  pathBadge.classes
                )}
              >
                <pathBadge.icon className="w-2.5 h-2.5" />
                <span>{pathBadge.label}</span>
              </span>
            )}
          </div>
        </div>
      </div>
    </header>
  );
}
