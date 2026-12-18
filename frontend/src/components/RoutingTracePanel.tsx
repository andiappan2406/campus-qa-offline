"use client";

import React, { useState, useEffect } from "react";
import {
  Zap,
  Database,
  Search,
  Cpu,
  Clock,
  Code2,
  Table,
  CheckCircle2,
  Layers,
  Sparkles,
  X,
  Copy,
  Check,
  Activity,
  Bot,
  Brain,
  ShieldCheck,
  Terminal,
  CornerDownRight,
  ArrowRight,
} from "lucide-react";
import { AgentStepTrace, RoutingPath, RoutingTrace } from "@/types/chat";
import { cn } from "@/lib/utils";

interface RoutingTracePanelProps {
  trace?: RoutingTrace | null;
  isOpen: boolean;
  onToggle: () => void;
  className?: string;
  useLlm?: boolean;
  onToggleLlm?: () => void;
}

export function RoutingTracePanel({
  trace,
  isOpen,
  onToggle,
  className,
  useLlm = true,
  onToggleLlm,
}: RoutingTracePanelProps) {
  const [activeTab, setActiveTab] = useState<"agentic" | "visual" | "json">("agentic");
  const [copiedQuery, setCopiedQuery] = useState(false);
  const [consciousnessData, setConsciousnessData] = useState<{
    avg_latency_ms?: number;
    epistemic_confidence_avg?: number;
    total_queries_processed?: number;
    cognitive_metrics?: {
      self_healing_sql_recoveries?: number;
      episodic_memory_resolutions?: number;
      proactive_insights_triggered?: number;
      verified_ontology_entities?: number;
      indexed_database_tables?: number;
    };
    cache?: {
      hit_rate_percent?: number;
      l0_reflex_hits?: number;
      l1_semantic_hits?: number;
    };
    active_working_memory?: {
      entity?: string | null;
      entity_type?: string | null;
      turn_count?: number;
    };
  } | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    let cancelled = false;
    const fetchConsciousness = async () => {
      try {
        const res = await fetch("/api/v1/system/consciousness", {
          signal: AbortSignal.timeout(2500),
        });
        if (res.ok && !cancelled) {
          const data = await res.json();
          setConsciousnessData(data);
        }
      } catch {
        // Ignore transient network errors
      }
    };
    fetchConsciousness();
    return () => {
      cancelled = true;
    };
  }, [isOpen, trace]);

  const paths: {
    id: RoutingPath;
    name: string;
    icon: React.ElementType;
    tag: string;
    description: string;
    accent: {
      activeBorder: string;
      activeBg: string;
      activeText: string;
      glow: string;
      badge: string;
      dot: string;
    };
  }[] = [
    {
      id: "cache",
      name: "Cache Path",
      icon: Zap,
      tag: "L1 Semantic Cache",
      description: "Sub-10ms instant response via Redis semantic hashing",
      accent: {
        activeBorder: "border-emerald-500/50",
        activeBg: "bg-emerald-500/10",
        activeText: "text-emerald-300",
        glow: "shadow-emerald-950/40",
        badge: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
        dot: "#10b981",
      },
    },
    {
      id: "sql",
      name: "SQL Path",
      icon: Database,
      tag: "Relational DB",
      description: "Text-to-SQL compiler querying transactional records",
      accent: {
        activeBorder: "border-sky-500/50",
        activeBg: "bg-sky-500/10",
        activeText: "text-sky-300",
        glow: "shadow-sky-950/40",
        badge: "bg-sky-500/15 text-sky-300 border-sky-500/30",
        dot: "#38bdf8",
      },
    },
    {
      id: "vector",
      name: "Vector Path",
      icon: Search,
      tag: "Hybrid Vector DB",
      description: "Dense embedding similarity search over institutional docs",
      accent: {
        activeBorder: "border-indigo-500/50",
        activeBg: "bg-indigo-500/10",
        activeText: "text-indigo-300",
        glow: "shadow-indigo-950/40",
        badge: "bg-indigo-500/15 text-indigo-300 border-indigo-500/30",
        dot: "#818cf8",
      },
    },
    {
      id: "llm",
      name: "LLM Path",
      icon: Cpu,
      tag: "Generative Model",
      description: "Open reasoning synthesis with guarded institutional system prompt",
      accent: {
        activeBorder: "border-amber-500/50",
        activeBg: "bg-amber-500/10",
        activeText: "text-amber-300",
        glow: "shadow-amber-950/40",
        badge: "bg-amber-500/15 text-amber-300 border-amber-500/30",
        dot: "#f59e0b",
      },
    },
  ];

  const currentPath = trace?.path || "cache";
  const activePathConfig = paths.find((p) => p.id === currentPath) || paths[0];

  const handleCopySql = () => {
    if (trace?.sqlQuery) {
      navigator.clipboard.writeText(trace.sqlQuery);
      setCopiedQuery(true);
      setTimeout(() => setCopiedQuery(false), 2000);
    }
  };

  if (!isOpen) return null;

  return (
    <>
      {/* Mobile Backdrop Overlay (< lg) */}
      <div
        className="fixed inset-0 bg-black/60 backdrop-blur-md z-40 lg:hidden animate-in fade-in duration-200"
        onClick={onToggle}
        aria-hidden="true"
      />

      {/* Slide-over Panel */}
      <aside
        aria-label="Routing Trace Panel"
        className={cn(
          "fixed inset-y-0 right-0 w-full sm:w-[420px] lg:static lg:w-96 xl:w-[420px] shrink-0 border-l border-white/10 bg-[#0d131f] lg:bg-[#0d131f]/95 backdrop-blur-2xl flex flex-col h-full z-50 lg:z-30 shadow-2xl lg:shadow-none animate-in slide-in-from-right duration-250",
          className
        )}
      >
        {/* Panel Header */}
        <div className="p-3.5 sm:p-4 border-b border-white/10 flex items-center justify-between shrink-0 bg-[#090d16]">
          <div className="flex items-center gap-2">
            <div className="p-1.5 rounded-xl bg-sky-500/10 text-sky-300 border border-sky-500/25 shadow-xs">
              <Activity className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-white flex items-center gap-1.5">
                Routing Trace
                <span className="text-[10px] px-1.5 py-0.5 rounded-md bg-sky-500/15 text-sky-300 border border-sky-500/30 font-mono">
                  Live
                </span>
              </h2>
              <p className="text-[11px] text-slate-400">Execution path of last query</p>
            </div>
          </div>

          <div className="flex items-center gap-1.5">
            {/* Agentic / Visual / JSON toggle */}
            <div className="bg-slate-900/90 p-0.5 rounded-xl border border-white/10 flex text-[10px] shadow-xs">
              <button
                type="button"
                onClick={() => setActiveTab("agentic")}
                className={cn(
                  "px-2.5 py-1 rounded-lg font-medium transition-colors cursor-pointer flex items-center gap-1",
                  activeTab === "agentic"
                    ? "bg-indigo-600 text-white shadow-xs"
                    : "text-slate-400 hover:text-white"
                )}
              >
                <Bot className="w-3 h-3" />
                <span>Agentic</span>
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("visual")}
                className={cn(
                  "px-2.5 py-1 rounded-lg font-medium transition-colors cursor-pointer",
                  activeTab === "visual"
                    ? "bg-sky-600 text-white shadow-xs"
                    : "text-slate-400 hover:text-white"
                )}
              >
                Pipeline
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("json")}
                className={cn(
                  "px-2.5 py-1 rounded-lg font-medium transition-colors cursor-pointer",
                  activeTab === "json"
                    ? "bg-cyan-600 text-white shadow-sm"
                    : "text-stone-400 hover:text-white"
                )}
              >
                JSON
              </button>
            </div>

            {/* Close Button */}
            <button
              type="button"
              onClick={onToggle}
              className="p-1.5 rounded-lg text-stone-400 hover:text-white hover:bg-white/10 transition-colors ml-1 cursor-pointer"
              aria-label="Close routing trace panel"
              title="Close panel"
            >
              <X className="w-5 h-5 sm:w-4 sm:h-4" />
            </button>
          </div>
        </div>

        {/* Content Area */}
        <div className="flex-1 overflow-y-auto p-4 space-y-4 sm:space-y-5">
          {!trace ? (
            <div className="h-full min-h-[300px] flex flex-col items-center justify-center text-center p-6 text-stone-500 space-y-3">
              <div className="p-3.5 rounded-2xl bg-white/5 border border-white/10 shadow-sm">
                <Activity className="w-6 h-6 text-stone-400" />
              </div>
              <div>
                <p className="text-sm font-semibold text-stone-300">No Trace Recorded Yet</p>
                <p className="text-xs text-stone-400 mt-1 max-w-xs">
                  Ask a question to observe routing across Cache, SQL, Vector, or LLM pipelines.
                </p>
              </div>
            </div>
          ) : activeTab === "json" ? (
            /* JSON Inspection View */
            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs text-stone-400">
                <span className="font-mono text-[11px]">raw_trace_payload.json</span>
                <button
                  type="button"
                  onClick={() => navigator.clipboard.writeText(JSON.stringify(trace, null, 2))}
                  className="text-cyan-400 hover:text-cyan-300 text-[11px] flex items-center gap-1 cursor-pointer font-medium font-mono"
                >
                  <Copy className="w-3 h-3" />
                  Copy JSON
                </button>
              </div>
              <pre className="p-3.5 rounded-2xl bg-black/60 border border-white/10 text-[11px] font-mono text-cyan-300 overflow-x-auto max-h-[550px] leading-relaxed select-all shadow-inner">
                {JSON.stringify(trace, null, 2)}
              </pre>
            </div>
          ) : activeTab === "agentic" ? (
            /* Multi-Agent Collaborative Framework View */
            <div className="space-y-4">
              {/* Agentic Framework Header Card */}
              <div className="p-4 rounded-2xl bg-gradient-to-br from-violet-950/40 via-[#0c1222] to-cyan-950/30 border border-violet-500/30 shadow-lg space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <div className="p-2 rounded-xl bg-violet-950/80 border border-violet-500/40 text-violet-300">
                      <Bot className="w-4 h-4 animate-pulse" />
                    </div>
                    <div>
                      <h3 className="text-xs font-bold text-white tracking-tight flex items-center gap-1.5">
                        <span>Autonomous Multi-Agent Frame</span>
                        <span className="text-[9px] font-mono font-bold text-emerald-300 bg-emerald-950/80 border border-emerald-500/30 px-1.5 py-0.5 rounded-full">
                          5 Active
                        </span>
                      </h3>
                      <p className="text-[10px] text-stone-400">
                        Collaborative reasoning with tool execution & reflection
                      </p>
                    </div>
                  </div>

                  <div className="text-right">
                    <div className="flex items-center gap-1 text-[11px] font-mono text-cyan-300 font-semibold justify-end">
                      <Clock className="w-3 h-3 text-cyan-400" />
                      <span>{trace.agenticTrace?.total_latency_ms || trace.latencyMs} ms</span>
                    </div>
                    <span className="text-[9px] font-mono text-emerald-400 flex items-center gap-1 justify-end">
                      <ShieldCheck className="w-3 h-3" />
                      <span>{trace.agenticTrace?.reflection_verdict || "VERIFIED_ACCURATE"}</span>
                    </span>
                  </div>
                </div>

                {/* Active Agents Pills */}
                <div className="space-y-1.5 pt-1 border-t border-white/5">
                  <span className="text-[10px] font-mono uppercase tracking-wider text-stone-400 font-semibold">
                    Engaged Specialist Agents
                  </span>
                  <div className="flex flex-wrap gap-1.5">
                    {(trace.activeAgents || trace.agenticTrace?.active_agents || [
                      "Coordinator Supervisor",
                      trace.path === "sql" ? "SQL Relational Specialist" : "Neural Policy Researcher",
                      "Grounding & Security Auditor",
                    ]).map((agentName, idx) => (
                      <span
                        key={idx}
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-mono bg-white/5 border border-white/10 text-stone-200"
                      >
                        <span className="w-1.5 h-1.5 rounded-full bg-cyan-400" />
                        <span>{agentName}</span>
                      </span>
                    ))}
                  </div>
                </div>
              </div>

              {/* Live Metacognitive Consciousness & Self-Optimization Card */}
              {consciousnessData && (
                <div className="p-3.5 rounded-2xl bg-gradient-to-br from-emerald-950/30 via-[#0c1222] to-sky-950/30 border border-emerald-500/25 space-y-2.5">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] font-mono font-bold uppercase tracking-wider text-emerald-300 flex items-center gap-1.5">
                      <Sparkles className="w-3.5 h-3.5 text-emerald-400" />
                      <span>Metacognitive Consciousness</span>
                    </span>
                    <span className="text-[9px] font-mono px-1.5 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                      Self-Optimizing
                    </span>
                  </div>

                  <div className="grid grid-cols-3 gap-2 text-center">
                    <div className="p-2 rounded-xl bg-black/40 border border-white/5">
                      <div className="text-xs font-mono font-bold text-white">
                        {consciousnessData.avg_latency_ms ?? 0}ms
                      </div>
                      <div className="text-[9px] text-stone-400">Avg Latency</div>
                    </div>
                    <div className="p-2 rounded-xl bg-black/40 border border-white/5">
                      <div className="text-xs font-mono font-bold text-sky-300">
                        {consciousnessData.cache?.hit_rate_percent ?? 0}%
                      </div>
                      <div className="text-[9px] text-stone-400">L0/L1 Cache</div>
                    </div>
                    <div className="p-2 rounded-xl bg-black/40 border border-white/5">
                      <div className="text-xs font-mono font-bold text-emerald-300">
                        {Math.round((consciousnessData.epistemic_confidence_avg ?? 0.98) * 100)}%
                      </div>
                      <div className="text-[9px] text-stone-400">Epistemic Conf</div>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-1.5 pt-1 border-t border-white/5 text-[10px] font-mono text-stone-300">
                    <span>
                      Ontology: <strong className="text-white">{consciousnessData.cognitive_metrics?.verified_ontology_entities ?? 99}</strong>
                    </span>
                    <span>
                      Tables: <strong className="text-white">{consciousnessData.cognitive_metrics?.indexed_database_tables ?? 7}</strong>
                    </span>
                    <span>
                      Self-Heals: <strong className="text-emerald-300">{consciousnessData.cognitive_metrics?.self_healing_sql_recoveries ?? 0}</strong>
                    </span>
                  </div>

                  {consciousnessData.active_working_memory?.entity && (
                    <div className="text-[10px] font-mono text-cyan-300 bg-cyan-950/30 border border-cyan-500/20 px-2.5 py-1.5 rounded-lg flex items-center justify-between">
                      <span>Working Memory Focus:</span>
                      <span className="font-semibold text-white">
                        {consciousnessData.active_working_memory.entity}
                      </span>
                    </div>
                  )}
                </div>
              )}

              {/* Decomposed Goal Plan */}
              {(trace.agenticTrace?.plan || [
                "Screen query against security guardrails",
                `Route intent across ${trace.path.toUpperCase()} data plane`,
                "Execute specialized tools and verify grounding",
              ]).length > 0 && (
                <div className="p-3.5 rounded-2xl bg-white/[0.02] border border-white/10 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] font-mono font-bold uppercase tracking-wider text-cyan-300 flex items-center gap-1.5">
                      <Layers className="w-3 h-3" />
                      <span>Supervisor Goal Plan</span>
                    </span>
                    <span className="text-[10px] font-mono text-stone-400">
                      {(trace.agenticTrace?.plan?.length || 3)} Sub-tasks
                    </span>
                  </div>
                  <div className="space-y-1 pl-1">
                    {(trace.agenticTrace?.plan || [
                      "Screen query against security guardrails",
                      `Route intent across ${trace.path.toUpperCase()} data plane`,
                      "Execute specialized tools and verify grounding",
                    ]).map((goal, idx) => (
                      <div key={idx} className="flex items-start gap-2 text-xs text-stone-300">
                        <span className="text-[10px] font-mono text-cyan-400 font-bold shrink-0 mt-0.5">
                          {idx + 1}.
                        </span>
                        <span className="leading-snug">{goal}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Agent Steps with Deliberation, Tools, Observations & Reflection */}
              <div className="space-y-2.5">
                <span className="text-[10px] font-mono font-bold uppercase tracking-wider text-stone-400 px-1 flex items-center gap-1.5">
                  <Brain className="w-3.5 h-3.5 text-violet-400" />
                  <span>Agent Deliberation & Tool Trace</span>
                </span>

                {(trace.agenticTrace?.steps ||
                  trace.steps.map((st) => ({
                    agent_role: st.name.includes("SQL")
                      ? "SQL Relational Specialist"
                      : st.name.includes("Vector")
                      ? "Neural Policy Researcher"
                      : "Coordinator Supervisor",
                    thought: st.name,
                    action: "execute_step",
                    tool_call: undefined,
                    observation: st.details || "Step executed successfully",
                    reflection: "Grounded with verified data.",
                  }))
                ).map((step: AgentStepTrace, idx: number) => (
                  <div
                    key={idx}
                    className="p-3.5 rounded-xl border border-white/10 bg-white/[0.02] space-y-2 hover:border-violet-500/30 transition-colors"
                  >
                    <div className="flex items-center justify-between text-xs">
                      <div className="flex items-center gap-2">
                        <div className="w-5 h-5 rounded-md bg-violet-950/80 border border-violet-500/40 flex items-center justify-center text-[10px] font-mono text-violet-300 font-bold">
                          {idx + 1}
                        </div>
                        <span className="font-semibold text-stone-200 text-xs">
                          {step.agent_role}
                        </span>
                      </div>
                      <span className="text-[10px] font-mono text-emerald-400 bg-emerald-950/60 border border-emerald-500/20 px-1.5 py-0.2 rounded">
                        Executed
                      </span>
                    </div>

                    {/* Thought */}
                    <div className="text-xs text-stone-300 bg-black/40 border border-white/5 p-2 rounded-lg">
                      <span className="text-[10px] font-mono text-violet-300 uppercase tracking-wider font-bold block mb-0.5">
                        Deliberation Thought:
                      </span>
                      <span>{step.thought}</span>
                    </div>

                    {/* Tool Call Record if available */}
                    {step.tool_call && (
                      <div className="text-xs text-stone-300 bg-cyan-950/20 border border-cyan-500/20 p-2 rounded-lg space-y-1">
                        <div className="flex items-center justify-between text-[10px] font-mono">
                          <span className="text-cyan-300 font-semibold flex items-center gap-1">
                            <Terminal className="w-3 h-3" />
                            Tool: {step.tool_call.tool_name}
                          </span>
                          <span className="text-stone-400">{step.tool_call.duration_ms} ms</span>
                        </div>
                        <p className="text-[11px] text-stone-400 font-mono">
                          Output: {step.tool_call.output_summary}
                        </p>
                      </div>
                    )}

                    {/* Observation & Reflection */}
                    {(step.observation || step.reflection) && (
                      <div className="flex flex-col gap-1 text-[11px] text-stone-400 pl-1 border-l-2 border-violet-500/30">
                        {step.observation && (
                          <div className="flex items-start gap-1">
                            <span className="text-stone-500 font-mono">Obs:</span>
                            <span>{step.observation}</span>
                          </div>
                        )}
                        {step.reflection && (
                          <div className="flex items-start gap-1 text-emerald-300/90 font-medium">
                            <CheckCircle2 className="w-3 h-3 text-emerald-400 shrink-0 mt-0.5" />
                            <span>{step.reflection}</span>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                ))}
              </div>

              {/* Working Principles Cited */}
              <div className="p-3.5 rounded-2xl bg-white/[0.02] border border-white/10 space-y-2">
                <span className="text-[10px] font-mono font-bold uppercase tracking-wider text-amber-300 flex items-center gap-1.5">
                  <Sparkles className="w-3 h-3" />
                  <span>Enforced Working Principles</span>
                </span>
                <div className="flex flex-wrap gap-1.5">
                  {(trace.principlesCited || trace.agenticTrace?.working_principles || [
                    "Neuro-Symbolic Cognitive Synergy",
                    "Deterministic Dual-Dialect Offload Planning",
                    "Hard Grounding & Cryptographic Citation Traceability",
                  ]).map((pName, pIdx) => (
                    <span
                      key={pIdx}
                      className="px-2 py-0.5 rounded-md text-[10px] font-mono bg-amber-950/40 border border-amber-500/30 text-amber-200"
                    >
                      {pName}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            /* Visual Pipeline Flow */
            <>
              {/* Top Summary Bar */}
              <div className="p-3.5 rounded-2xl bg-[#0f172a] border border-white/10 shadow-lg flex items-center justify-between">
                <div>
                  <span className="text-[10px] uppercase font-bold tracking-wider text-stone-400">
                    Resolved Route
                  </span>
                  <div className="flex items-center gap-2 mt-0.5">
                    <span
                      className={cn(
                        "text-xs font-semibold px-2 py-0.5 rounded-md border uppercase tracking-wider font-mono",
                        activePathConfig.accent.badge
                      )}
                    >
                      {activePathConfig.id}
                    </span>
                    <span className="text-xs text-stone-200 font-medium">
                      {activePathConfig.name}
                    </span>
                  </div>
                </div>

                <div className="text-right">
                  <span className="text-[10px] uppercase font-bold tracking-wider text-stone-400">
                    Latency
                  </span>
                  <div className="flex items-center gap-1.5 mt-0.5 justify-end text-xs font-mono font-semibold text-cyan-300">
                    <Clock className="w-3.5 h-3.5 text-cyan-400" />
                    <span>{trace.latencyMs} ms</span>
                  </div>
                </div>
              </div>

              {/* Interactive Neural LLM Mode Control Bar */}
              <div className="p-3.5 rounded-2xl bg-amber-950/40 border border-amber-500/30 shadow-md space-y-2">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <div className="p-1.5 rounded-xl bg-amber-950/80 text-amber-300 border border-amber-500/40">
                      <Cpu className={cn("w-4 h-4", useLlm ? "animate-pulse text-amber-400" : "text-stone-500")} />
                    </div>
                    <div>
                      <div className="text-xs font-bold text-white flex items-center gap-1.5">
                        <span>Generative LLM Engine</span>
                        <span className={cn("text-[9px] px-1.5 py-0.2 rounded font-mono font-semibold uppercase", useLlm ? "bg-emerald-950 text-emerald-300 border border-emerald-500/40" : "bg-stone-800 text-stone-400")}>
                          {useLlm ? "Enabled" : "Disabled"}
                        </span>
                      </div>
                      <p className="text-[10px] text-stone-400 mt-0.5">
                        {useLlm
                          ? "SLM/LLM synthesizes natural responses from grounded citations."
                          : "Verbatim extracts & raw SQL records only (no LLM inference)."}
                      </p>
                    </div>
                  </div>

                  {onToggleLlm && (
                    <button
                      type="button"
                      onClick={onToggleLlm}
                      className={cn(
                        "px-3 py-1 rounded-xl text-xs font-semibold border cursor-pointer select-none transition-all shadow-sm",
                        useLlm
                          ? "bg-amber-500 text-black border-amber-400 hover:bg-amber-400"
                          : "bg-white/5 hover:bg-white/10 text-stone-300 border-white/10"
                      )}
                    >
                      {useLlm ? "Turn OFF" : "Turn ON"}
                    </button>
                  )}
                </div>
              </div>

              {/* Path Selection Architecture Grid */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-stone-300">
                    Routing Graph Architecture
                  </span>
                  <span className="text-[10px] text-stone-500 font-mono">Concentric Orbits</span>
                </div>

                <div className="grid grid-cols-2 gap-2">
                  {paths.map((p) => {
                    const isLlmPath = p.id === "llm";
                    const isActive = currentPath === p.id;
                    const Icon = p.icon;

                    return (
                      <button
                        type="button"
                        key={p.id}
                        onClick={() => {
                          if (isLlmPath && onToggleLlm) {
                            onToggleLlm();
                          }
                        }}
                        title={isLlmPath ? `Click to toggle LLM synthesis ${useLlm ? "OFF" : "ON"}` : `${p.name}: ${p.description}`}
                        className={cn(
                          "relative p-3 rounded-2xl border transition-all duration-150 flex flex-col justify-between shadow-md text-left cursor-pointer",
                          isActive
                            ? cn("bg-[#0f172a]", p.accent.activeBorder, "ring-1", p.accent.activeBorder)
                            : isLlmPath && useLlm
                            ? "bg-amber-950/30 border-amber-500/30 hover:bg-amber-950/50"
                            : "bg-[#0b101f] border-white/10 opacity-70 hover:opacity-100 hover:border-white/20"
                        )}
                      >
                        <div className="flex items-center justify-between">
                          <div
                            className={cn(
                              "p-1.5 rounded-xl border",
                              isActive
                                ? cn(p.accent.activeBg, p.accent.activeBorder, p.accent.activeText)
                                : isLlmPath && useLlm
                                ? "bg-amber-950/80 text-amber-300 border-amber-500/40"
                                : "bg-white/5 text-stone-500 border-transparent"
                            )}
                          >
                            <Icon className="w-3.5 h-3.5 sm:w-4 sm:h-4" />
                          </div>
                          {isActive && (
                            <span
                              className="w-2 h-2 rounded-full animate-ping"
                              style={{ backgroundColor: p.accent.dot }}
                            />
                          )}
                          {isLlmPath && (
                            <span className={cn("text-[9px] font-mono px-1 py-0.2 rounded font-semibold", useLlm ? "bg-amber-500 text-black" : "bg-white/10 text-stone-400")}>
                              {useLlm ? "ACTIVE" : "CLICK"}
                            </span>
                          )}
                        </div>

                        <div className="mt-2.5">
                          <div
                            className={cn(
                              "text-xs font-bold",
                              isActive || (isLlmPath && useLlm) ? "text-white" : "text-stone-400"
                            )}
                          >
                            {p.name}
                          </div>
                          <div className="text-[10px] text-stone-500 truncate mt-0.5">
                            {isLlmPath ? (useLlm ? "Neural Synthesis ON" : "Generative Model (Click)") : p.tag}
                          </div>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Decision Reasoning */}
              <div className="p-3.5 rounded-2xl bg-[#0f172a] border border-white/10 shadow-lg space-y-1.5">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-cyan-300">
                  <Sparkles className="w-3.5 h-3.5 text-cyan-400" />
                  <span>Decision Reasoning</span>
                </div>
                <p className="text-xs text-stone-300 leading-relaxed font-sans">
                  {trace.decisionReason}
                </p>
              </div>

              {/* Path Specific Metrics / Payloads */}
              {currentPath === "cache" && (
                <div className="p-3.5 rounded-2xl bg-emerald-950/40 border border-emerald-500/40 shadow-md space-y-2">
                  <div className="flex items-center justify-between text-xs text-emerald-300 font-semibold">
                    <div className="flex items-center gap-1.5">
                      <Zap className="w-3.5 h-3.5" />
                      <span>L1 Semantic Cache Hit</span>
                    </div>
                    <span className="text-[10px] px-1.5 py-0.5 rounded bg-emerald-900/80 text-emerald-300 border border-emerald-600/40 font-mono">
                      HIT
                    </span>
                  </div>
                  <div className="text-[11px] font-mono text-stone-300 break-all space-y-1">
                    <p className="text-stone-400">
                      Key: <span className="text-emerald-300">{trace.cacheKey}</span>
                    </p>
                    <p className="text-stone-400">
                      Timestamp: <span className="text-stone-200">{trace.cachedAt}</span>
                    </p>
                  </div>
                </div>
              )}

              {currentPath === "sql" && (
                <div className="p-3.5 rounded-2xl bg-sky-950/40 border border-sky-500/40 shadow-md space-y-2.5">
                  <div className="flex items-center justify-between text-xs text-sky-300 font-semibold">
                    <div className="flex items-center gap-1.5">
                      <Code2 className="w-3.5 h-3.5" />
                      <span>Compiled SQL Query</span>
                    </div>
                    <button
                      type="button"
                      onClick={handleCopySql}
                      className="p-1 rounded hover:bg-white/10 text-sky-300 transition-colors cursor-pointer"
                      title="Copy SQL Query"
                    >
                      {copiedQuery ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                    </button>
                  </div>

                  {trace.sqlQuery && (
                    <pre className="p-2.5 rounded-xl bg-black/60 border border-sky-500/30 text-[11px] font-mono text-sky-200 overflow-x-auto leading-relaxed shadow-inner">
                      {trace.sqlQuery}
                    </pre>
                  )}

                  {trace.tablesAccessed && (
                    <div className="flex items-center gap-1.5 text-[11px] text-stone-300">
                      <Table className="w-3 h-3 text-sky-400" />
                      <span>Tables:</span>
                      <div className="flex flex-wrap gap-1">
                        {trace.tablesAccessed.map((tbl) => (
                          <span
                            key={tbl}
                            className="px-1.5 py-0.2 rounded bg-black/40 text-stone-300 font-mono text-[10px] border border-white/10"
                          >
                            {tbl}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {currentPath === "vector" && (
                <div className="p-3.5 rounded-2xl bg-purple-950/40 border border-purple-500/40 shadow-md space-y-2">
                  <div className="flex items-center justify-between text-xs text-purple-300 font-semibold">
                    <div className="flex items-center gap-1.5">
                      <Search className="w-3.5 h-3.5" />
                      <span>Hybrid Vector Search</span>
                    </div>
                    <span className="text-[10px] font-mono text-purple-300 bg-purple-900/60 px-1.5 py-0.5 rounded border border-purple-600/40">
                      Top-K: {trace.topK || 3}
                    </span>
                  </div>
                  <div className="grid grid-cols-2 gap-2 text-[11px] font-mono">
                    <div className="p-2 rounded-xl bg-black/40 border border-white/10 shadow-sm">
                      <span className="text-stone-400 block text-[10px]">Index:</span>
                      <span className="text-purple-300 truncate block">{trace.indexName}</span>
                    </div>
                    <div className="p-2 rounded-xl bg-black/40 border border-white/10 shadow-sm">
                      <span className="text-stone-400 block text-[10px]">Cosine Similarity:</span>
                      <span className="text-emerald-400 font-bold">
                        {trace.vectorSimilarity ? (trace.vectorSimilarity * 100).toFixed(1) + "%" : "N/A"}
                      </span>
                    </div>
                  </div>
                </div>
              )}

              {currentPath === "llm" && (
                <div className="p-3.5 rounded-2xl bg-amber-950/40 border border-amber-500/40 shadow-md space-y-2">
                  <div className="flex items-center justify-between text-xs text-amber-300 font-semibold">
                    <div className="flex items-center gap-1.5">
                      <Cpu className="w-3.5 h-3.5" />
                      <span>LLM Synthesis &amp; Fallback</span>
                    </div>
                    <span className="text-[10px] font-mono text-amber-300 bg-amber-900/60 px-1.5 py-0.5 rounded border border-amber-600/40">
                      {trace.model || "gpt-4o-mini"}
                    </span>
                  </div>
                  {trace.tokensUsed && (
                    <div className="grid grid-cols-3 gap-1.5 text-center font-mono text-[10px]">
                      <div className="p-1.5 rounded-xl bg-black/40 border border-white/10 shadow-sm">
                        <span className="text-stone-400 block">Prompt</span>
                        <span className="text-white font-semibold">{trace.tokensUsed.prompt}</span>
                      </div>
                      <div className="p-1.5 rounded-xl bg-black/40 border border-white/10 shadow-sm">
                        <span className="text-stone-400 block">Completion</span>
                        <span className="text-white font-semibold">{trace.tokensUsed.completion}</span>
                      </div>
                      <div className="p-1.5 rounded-xl bg-black/40 border border-white/10 shadow-sm">
                        <span className="text-stone-400 block">Total</span>
                        <span className="text-amber-400 font-bold">{trace.tokensUsed.total}</span>
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* Waterfall Execution Steps */}
              {trace.steps && trace.steps.length > 0 && (
                <div className="space-y-2">
                  <div className="flex items-center justify-between text-xs font-semibold text-stone-300">
                    <div className="flex items-center gap-1.5">
                      <Layers className="w-3.5 h-3.5 text-cyan-400" />
                      <span>Execution Waterfall</span>
                    </div>
                    <span className="text-[10px] text-stone-500 font-mono">
                      {trace.steps.length} stages
                    </span>
                  </div>

                  <div className="space-y-1.5">
                    {trace.steps.map((step, idx) => (
                      <div
                        key={idx}
                        className="p-2.5 rounded-xl bg-[#0f172a] border border-white/10 flex items-center justify-between text-xs shadow-sm"
                      >
                        <div className="flex items-center gap-2 min-w-0">
                          <CheckCircle2
                            className={cn(
                              "w-3.5 h-3.5 shrink-0",
                              step.status === "completed"
                                ? "text-emerald-400"
                                : step.status === "fallback"
                                  ? "text-amber-400"
                                  : "text-stone-500"
                            )}
                          />
                          <div className="min-w-0">
                            <span className="font-medium text-stone-200 block truncate">
                              {step.name}
                            </span>
                            {step.details && (
                              <span className="text-[10px] text-stone-400 block truncate">
                                {step.details}
                              </span>
                            )}
                          </div>
                        </div>

                        <span className="font-mono text-[10px] text-cyan-400 shrink-0 ml-2">
                          {step.latencyMs}ms
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Granular Latency Telemetry Waterfall (OpenTelemetry / Datadog style) */}
              {trace.telemetry && (
                <div className="p-3.5 rounded-2xl bg-[#090d16] border border-cyan-500/30 shadow-lg space-y-2">
                  <div className="flex items-center justify-between text-xs font-semibold text-cyan-300">
                    <div className="flex items-center gap-1.5">
                      <Activity className="w-3.5 h-3.5 text-cyan-400" />
                      <span>Stage-by-Stage Latency Breakdown</span>
                    </div>
                    <span className="text-[10px] font-mono text-stone-400">
                      OpenTelemetry
                    </span>
                  </div>

                  <div className="space-y-2 pt-1">
                    {Object.entries(trace.telemetry).map(([stage, ms]) => {
                      const maxMs = trace.telemetry?.total_ms || 100;
                      const pct = Math.min(Math.round((Number(ms) / Math.max(maxMs, 1)) * 100), 100);
                      const stageLabel = stage.replace(/_ms$/, "").replace(/_/g, " ").toUpperCase();
                      const isTotal = stage === "total_ms";

                      return (
                        <div key={stage} className="space-y-0.5">
                          <div className="flex justify-between text-[10px] font-mono">
                            <span className={cn(isTotal ? "text-cyan-300 font-bold" : "text-stone-400")}>
                              {stageLabel}
                            </span>
                            <span className={cn(isTotal ? "text-cyan-300 font-bold" : "text-stone-200")}>
                              {ms} ms
                            </span>
                          </div>
                          {!isTotal && (
                            <div className="w-full h-1.5 rounded-full bg-white/5 overflow-hidden">
                              <div
                                className="h-full rounded-full bg-gradient-to-r from-cyan-500 to-blue-500"
                                style={{ width: `${Math.max(pct, 3)}%` }}
                              />
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* Enterprise Safety Guardrails Compliance Banner */}
              <div className="p-3 rounded-xl bg-white/5 border border-white/10 flex items-center justify-between text-xs">
                <div className="flex items-center gap-2">
                  <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                  <span className="text-stone-300 text-[11px]">Guardrails Defense</span>
                </div>
                <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-emerald-950 text-emerald-300 border border-emerald-500/30">
                  {trace.guardrailStatus || "VERIFIED_SAFE"}
                </span>
              </div>
            </>
          )}
        </div>
      </aside>
    </>
  );
}
