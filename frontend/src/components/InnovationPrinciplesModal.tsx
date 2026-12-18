"use client";

import React, { useState } from "react";
import {
  X,
  Cpu,
  Database,
  ShieldCheck,
  Briefcase,
  Bot,
  Sparkles,
  Layers,
  ArrowRight,
  CheckCircle2,
  Workflow,
  Terminal,
  Activity,
  Zap,
} from "lucide-react";
import { InnovationPrinciple } from "@/types/chat";

interface InnovationPrinciplesModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSelectQuery?: (query: string) => void;
}

export const INNOVATION_PRINCIPLES_DATA: InnovationPrinciple[] = [
  {
    id: "P1_NEURO_SYMBOLIC_SYNERGY",
    title: "Neuro-Symbolic Cognitive Synergy",
    badge: "Sub-millisecond Dispatch (>750 QPS)",
    summary:
      "Blends fast, deterministic linguistic grammar parsing (spaCy POS dependency trees & regex gates) with local Small Language Model (SLM) semantic verification for ambiguous query boundaries, eliminating arbitrary hallucination.",
    icon: "Cpu",
    mechanisms: [
      "spaCy POS dependency parsing runs at sub-1.5ms latency",
      "Deterministic grammatical intent classifier (>750 queries/sec)",
      "Local evidence checks for boundary and hybrid cases",
      "Zero cloud token leakage for internal institutional routing",
    ],
  },
  {
    id: "P2_DUAL_DIALECT_OFFLOAD",
    title: "Local SQLite Query Planning",
    badge: "Local Storage",
    summary:
      "Local SQLite stores academic and placement records, and the application cites the rows or aggregates it uses.",
    icon: "Database",
    mechanisms: [
      "Parameterized lookup queries",
      "Strict offload planning hierarchy (CRITICAL -> HIGH -> MEDIUM -> LOW)",
      "Local ingestion of institution-provided SQLite data",
      "Live health probing with latency and connection status telemetry",
    ],
  },
  {
    id: "P3_HARD_GROUNDING_AUDIT",
    title: "Hard Grounding & Cryptographic Citation Traceability",
    badge: "Auditability Guaranteed",
    summary:
      "Every factual claim is validated against cited relational database records or hybrid vector documents with relevance score thresholding (>= 0.28). Queries outside verified campus knowledge are transparently refused.",
    icon: "ShieldCheck",
    mechanisms: [
      "FastEmbed L2-normalized FAISS IndexFlatIP cosine similarity",
      "BM25 lexical + Dense vector Reciprocal Rank Fusion (RRF)",
      "Meta Llama Guard & OWASP LLM01 compliance security screening",
      "Transparent audit codes and citation confidence scores on every answer",
    ],
  },
  {
    id: "P4_ANTI_RANDOM_TALENT",
    title: "Anti-Random Talent & Placement Vectoring",
    badge: "100% Deterministic Matching",
    summary:
      "Replaces stochastic candidate filtering with a deterministic mathematical formula: 60% Verified Skill Overlap + 25% Academic CGPA Merit + 15% Attendance Compliance, coupled with diagnostic skill-gap roadmaps.",
    icon: "Briefcase",
    mechanisms: [
      "Deterministic weighted scoring matrix with zero randomness",
      "Automated skill-gap diagnostics and interview recommendation lists",
      "Dual-directional search: Match candidates to openings or roles to students",
      "Verified course mastery badges derived from technical assessment tracks",
    ],
  },
  {
    id: "P5_AUTONOMOUS_AGENTIC_LOOP",
    title: "Self-Reflective Autonomous Agentic Frame",
    badge: "5 Specialized Collaborative Agents",
    summary:
      "A modular multi-agent frame where a Supervisor Agent coordinates specialist agents (SQL Relational Specialist, Neural Policy Researcher, Placement Advisor, Grounding Auditor) with explicit deliberation and self-reflection.",
    icon: "Bot",
    mechanisms: [
      "Coordinator Supervisor plans and decomposes multi-step goals",
      "Specialist tool invocation with latency and parameter audit trails",
      "Grounding & Security Auditor verifies answer faithfulness to evidence",
      "Exposes full Agent Thought, Tool Artifact, and Reflection logs in UI",
    ],
  },
];

const SAMPLE_PRINCIPLE_QUERIES: Record<string, string[]> = {
  P1_NEURO_SYMBOLIC_SYNERGY: [
    "What is my attendance percentage?",
    "Hello there!",
    "What are my registered courses for this semester?",
  ],
  P2_DUAL_DIALECT_OFFLOAD: [
    "What is my current semester GPA and academic standing?",
    "Who is my assigned faculty mentor?",
    "What are the fee dues for my student profile?",
  ],
  P3_HARD_GROUNDING_AUDIT: [
    "What are the central library operating hours and borrowing rules?",
    "What is the hostel check-in timings and curfew policy?",
    "What is the capital of Mars?", // Demonstrates zero-hallucination refusal!
  ],
  P4_ANTI_RANDOM_TALENT: [
    "Suggest students for Google SDE opening",
    "Which company openings match my skills and CGPA?",
    "Suggest students for Microsoft AI Engineer role",
  ],
  P5_AUTONOMOUS_AGENTIC_LOOP: [
    "Is my attendance high enough for the semester exams?",
    "Suggest candidates for Google and check exam eligibility",
    "Explain academic regulations for grade moderation",
  ],
};

export const InnovationPrinciplesModal: React.FC<InnovationPrinciplesModalProps> = ({
  isOpen,
  onClose,
  onSelectQuery,
}) => {
  const [selectedPrincipleId, setSelectedPrincipleId] = useState<string>(
    INNOVATION_PRINCIPLES_DATA[0].id
  );

  if (!isOpen) return null;

  const currentPrinciple =
    INNOVATION_PRINCIPLES_DATA.find((p) => p.id === selectedPrincipleId) ||
    INNOVATION_PRINCIPLES_DATA[0];

  const getIcon = (iconName: string) => {
    switch (iconName) {
      case "Cpu":
        return <Cpu className="w-5 h-5 text-cyan-400" />;
      case "Database":
        return <Database className="w-5 h-5 text-sky-400" />;
      case "ShieldCheck":
        return <ShieldCheck className="w-5 h-5 text-emerald-400" />;
      case "Briefcase":
        return <Briefcase className="w-5 h-5 text-amber-400" />;
      case "Bot":
        return <Bot className="w-5 h-5 text-violet-400" />;
      default:
        return <Sparkles className="w-5 h-5 text-cyan-400" />;
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6 md:p-8 bg-black/75 backdrop-blur-md animate-message-fade-in">
      <div className="relative w-full max-w-5xl max-h-[90vh] flex flex-col rounded-2xl border border-white/10 bg-[#0d131f] text-slate-100 shadow-2xl overflow-hidden">
        {/* Top Header Bar */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-white/10 bg-[#090d16]">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-xl bg-sky-500/10 border border-sky-500/25 text-sky-400">
              <Zap className="w-5 h-5 animate-pulse" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-bold text-white tracking-tight">
                  System Innovation &amp; Working Principles
                </h2>
                <span className="text-[10px] uppercase font-mono font-bold tracking-wider px-2 py-0.5 rounded-full bg-sky-500/10 text-sky-300 border border-sky-500/20">
                  Architectural Blueprint
                </span>
              </div>
              <p className="text-xs text-slate-400">
                Core scientific axioms powering AMYPO&apos;s Neuro-Symbolic Agentic Architecture
              </p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-white/5 transition-colors cursor-pointer"
            title="Close dialog"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Modal Body: Left Sidebar Selector + Right Detail View */}
        <div className="flex-1 flex flex-col md:flex-row min-h-0 overflow-hidden">
          {/* Left Navigation: 5 Principles */}
          <div className="w-full md:w-80 border-b md:border-b-0 md:border-r border-white/10 bg-slate-950/60 p-3 space-y-1.5 overflow-y-auto">
            <div className="px-3 py-2 text-[11px] font-mono uppercase tracking-wider text-slate-400 font-semibold flex items-center gap-2">
              <Workflow className="w-3.5 h-3.5 text-sky-400" />
              <span>5 Core Working Principles</span>
            </div>

            {INNOVATION_PRINCIPLES_DATA.map((principle, index) => {
              const isSelected = principle.id === selectedPrincipleId;
              return (
                <button
                  key={principle.id}
                  onClick={() => setSelectedPrincipleId(principle.id)}
                  className={`w-full text-left p-3 rounded-xl transition-all flex items-start gap-3 border cursor-pointer ${
                    isSelected
                      ? "bg-sky-500/15 border-sky-500/40 shadow-xs"
                      : "bg-white/[0.02] border-white/5 hover:bg-white/[0.05] hover:border-white/10"
                  }`}
                >
                  <div className="mt-0.5 shrink-0">{getIcon(principle.icon)}</div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-1 mb-1">
                      <span className="text-[10px] font-mono text-slate-500 font-bold">
                        0{index + 1}
                      </span>
                      <span className="text-[10px] font-mono text-sky-400/90 truncate max-w-[120px]">
                        {principle.badge}
                      </span>
                    </div>
                    <div
                      className={`text-sm font-semibold truncate ${
                        isSelected ? "text-sky-200" : "text-slate-200"
                      }`}
                    >
                      {principle.title}
                    </div>
                  </div>
                </button>
              );
            })}

            {/* Agent Framework Badge Box */}
            <div className="mt-4 p-3 rounded-xl bg-indigo-500/10 border border-indigo-500/20 text-xs space-y-1.5">
              <div className="flex items-center gap-1.5 font-bold text-indigo-300">
                <Bot className="w-4 h-4 text-indigo-400" />
                <span>Multi-Agent Framework</span>
              </div>
              <p className="text-[11px] text-slate-400 leading-relaxed">
                5 specialized autonomous agents deliberate collaboratively across SQL, Vector RAG, and Security Gates.
              </p>
            </div>
          </div>

          {/* Right Content Area: Detailed Principle Walkthrough */}
          <div className="flex-1 p-6 overflow-y-auto space-y-6">
            {/* Header of selected principle */}
            <div className="space-y-2">
              <div className="flex items-center gap-2">
                <span className="px-2.5 py-0.5 rounded-full bg-cyan-950/70 border border-cyan-500/30 text-cyan-300 text-xs font-mono font-medium">
                  {currentPrinciple.badge}
                </span>
                <span className="text-xs text-stone-500 font-mono">
                  ID: {currentPrinciple.id}
                </span>
              </div>
              <h3 className="text-2xl font-bold text-white tracking-tight flex items-center gap-3">
                {getIcon(currentPrinciple.icon)}
                {currentPrinciple.title}
              </h3>
              <p className="text-stone-300 text-sm leading-relaxed">
                {currentPrinciple.summary}
              </p>
            </div>

            {/* Implementation Mechanisms Card */}
            <div className="rounded-xl border border-white/10 bg-white/[0.02] p-5 space-y-3">
              <h4 className="text-xs font-mono font-bold uppercase tracking-wider text-cyan-300 flex items-center gap-2">
                <Layers className="w-4 h-4" />
                <span>Underlying Architectural Mechanisms</span>
              </h4>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {currentPrinciple.mechanisms.map((mech, i) => (
                  <div
                    key={i}
                    className="flex items-start gap-2.5 text-xs text-stone-300 bg-white/[0.02] border border-white/5 p-3 rounded-lg"
                  >
                    <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                    <span>{mech}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Interactive Try Query Section */}
            <div className="rounded-xl border border-white/10 bg-gradient-to-r from-cyan-950/20 via-transparent to-violet-950/20 p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-mono font-bold uppercase tracking-wider text-stone-300 flex items-center gap-2">
                  <Terminal className="w-4 h-4 text-cyan-400" />
                  <span>Verify In Real-Time (Click to Run Query)</span>
                </h4>
                <span className="text-[11px] text-stone-500">Live Telemetry & Traces</span>
              </div>

              <div className="flex flex-wrap gap-2">
                {(SAMPLE_PRINCIPLE_QUERIES[currentPrinciple.id] || []).map((query, i) => (
                  <button
                    key={i}
                    onClick={() => {
                      onClose();
                      onSelectQuery?.(query);
                    }}
                    className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-white/5 hover:bg-cyan-500/20 border border-white/10 hover:border-cyan-500/40 text-xs text-stone-200 hover:text-white transition-all group"
                  >
                    <span>{query}</span>
                    <ArrowRight className="w-3.5 h-3.5 text-stone-500 group-hover:text-cyan-400 transition-transform group-hover:translate-x-0.5" />
                  </button>
                ))}
              </div>
            </div>

            {/* Multi-Agent Architectural Collaboration Note */}
            <div className="p-4 rounded-xl border border-white/10 bg-white/[0.01] flex items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <Activity className="w-5 h-5 text-emerald-400" />
                <div className="text-xs">
                  <span className="font-semibold text-white">Full Transparency & Open Auditing: </span>
                  <span className="text-stone-400">
                    Inspect the right-hand Routing & Agentic Frame side-drawer in any conversation turn to view the exact thoughts, tool calls, and reflection scores.
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Modal Footer */}
        <div className="flex items-center justify-between px-6 py-3 border-t border-white/10 bg-[#060913]/90 text-xs text-stone-400">
          <div className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping" />
            <span className="text-[11px] font-mono text-emerald-300">
              5 Active Working Principles Enforced
            </span>
          </div>

          <button
            onClick={onClose}
            className="px-4 py-1.5 rounded-lg bg-white/10 hover:bg-white/20 text-white font-medium text-xs transition-colors"
          >
            Close Blueprint
          </button>
        </div>
      </div>
    </div>
  );
};
