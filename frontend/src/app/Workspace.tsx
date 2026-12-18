"use client";

import React, { useState, useRef } from "react";
import { Header } from "@/components/Header";
import { ChatInterface } from "@/components/ChatInterface";
import { RoutingTracePanel } from "@/components/RoutingTracePanel";
import { Message, RoutingTrace, AskResponseBody } from "@/types/chat";
import { formatTimestamp } from "@/lib/utils";
import { inferRoutingTrace } from "@/lib/traceInference";
import type { DemoAccount } from "@/types/account";
import { PlacementMatcherModal } from "@/components/PlacementMatcherModal";
import { CommandPalette } from "@/components/CommandPalette";
import { ActiveSceneBackground } from "@/components/ActiveSceneBackground";
import { Logo } from "@/components/Logo";
import { useVoiceResponse } from "@/lib/useVoiceResponse";

export default function Workspace({ account }: { account: DemoAccount }) {
  const currentRole = account.role;
  const userId = account.record_id;
  const isStaff = currentRole === "staff";
  const [signingOut, setSigningOut] = useState(false);
  const [logoutError, setLogoutError] = useState("");
  const [isTraceOpen, setIsTraceOpen] = useState<boolean>(false);
  const [selectedTrace, setSelectedTrace] = useState<RoutingTrace | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);
  const sessionId = useRef<string | null>(null);
  const [useLlm, setUseLlm] = useState<boolean>(true);
  const [isPlacementModalOpen, setIsPlacementModalOpen] = useState<boolean>(false);
  const [isCommandPaletteOpen, setIsCommandPaletteOpen] = useState<boolean>(false);

  // Initialize Voice Response (TTS) controller
  const voiceController = useVoiceResponse();

  const [messages, setMessages] = useState<Message[]>([
    {
      id: "welcome-msg",
      role: "assistant",
      content: isStaff
        ? "Ask about academic policies or browse placement roles."
        : "Ask about your attendance, GPA, courses, or campus policies.",
      timestamp: "",
    },
  ]);

  const signOut = async () => {
    setSigningOut(true);
    setLogoutError("");
    try {
      const response = await fetch("/api/v1/auth/logout", { method: "POST" });
      if (!response.ok) throw new Error("Sign-out failed");
      window.location.replace("/login");
    } catch {
      setLogoutError("Could not sign out. Try again.");
      setSigningOut(false);
    }
  };

  const handleSendMessage = async (questionText: string) => {
    voiceController.stop();
    const timestamp = formatTimestamp();

    // Append user message
    const userMsg: Message = {
      id: `user-${Date.now()}`,
      role: "user",
      content: questionText,
      timestamp,
      userId,
      userRole: currentRole,
    };

    setMessages((prev) => [...prev, userMsg]);
    setIsLoading(true);

    const startTime = Date.now();
    let data: AskResponseBody | null = null;
    let latencyMs = 0;
    let responseError = "";
    const usedEndpoint = "/api/v1/ask";
    if (!sessionId.current) sessionId.current = crypto.randomUUID();

    try {
      const response = await fetch(usedEndpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: questionText,
          user_id: userId,
          use_llm: useLlm,
          session_id: sessionId.current,
        }),
        signal: AbortSignal.timeout(95_000),
      });
      if (response.status === 401) {
        window.location.replace("/login");
        return;
      }
      if (response.ok) {
        data = await response.json();
        latencyMs = Date.now() - startTime;
      } else if (response.status === 403 || response.status === 503) {
        responseError = (await response.json()).detail;
      }
    } catch {
      // The UI presents a service-unavailable message below.
    }

    if (data) {
      const trace = inferRoutingTrace(data, latencyMs, usedEndpoint);
      if (data.telemetry) {
        trace.telemetry = data.telemetry;
      }
      if (data.guardrail_status) {
        trace.guardrailStatus = data.guardrail_status;
      }
      if (data.agentic_trace) {
        trace.agenticTrace = data.agentic_trace;
      }
      if (data.active_agents) {
        trace.activeAgents = data.active_agents;
      }
      if (data.principles_cited) {
        trace.principlesCited = data.principles_cited;
      }

      const assistantMsg: Message = {
        id: `asst-${Date.now()}`,
        role: "assistant",
        content: data.answer,
        timestamp: formatTimestamp(),
        confidence: data.confidence,
        sources: data.sources,
        trace: trace,
        suggestedFollowups: data.suggested_followups,
        telemetry: data.telemetry,
        guardrailStatus: data.guardrail_status,
        agenticTrace: data.agentic_trace,
        activeAgents: data.active_agents,
        principlesCited: data.principles_cited,
        isDatabaseBacked: data.is_database_backed ?? (data.route !== "external_knowledge" && !data.sources?.some(s => s.record_id?.startsWith("external:"))),
        isExternalKnowledge: data.is_external_knowledge ?? (data.route === "external_knowledge" || data.sources?.some(s => s.record_id?.startsWith("external:")) || data.answer?.includes("not from the institutional database")),
        disclaimer: data.disclaimer || ((data.is_external_knowledge || data.route === "external_knowledge") ? "🌐 Note: This information is not from the institutional database." : undefined),
      };

      setMessages((prev) => [...prev, assistantMsg]);
      setSelectedTrace(trace);

      // Trigger automatic voice read-aloud if Auto-Speak is enabled
      if (voiceController.autoSpeak) {
        voiceController.speak(data.answer, assistantMsg.id);
      }
    } else {
      const errorMsg: Message = {
        id: `err-${Date.now()}`,
        role: "assistant",
        content: responseError || "The local answering service is unavailable. Check that the backend is running.",
        timestamp: formatTimestamp(),
        confidence: 0.15,
        sources: [],
      };
      setMessages((prev) => [...prev, errorMsg]);
    }

    setIsLoading(false);
  };

  const handleSelectTrace = (msg: Message) => {
    if (msg.trace) {
      setSelectedTrace(msg.trace);
      setIsTraceOpen(true);
    }
  };

  const handleClearChat = () => {
    sessionId.current = null;
    voiceController.stop();
    setMessages([]);
    setSelectedTrace(null);
  };

  const handleExportMarkdown = () => {
    let md = `# AMYPO Institutional Q&A Audit Transcript\n`;
    md += `*Generated: ${new Date().toLocaleString()}*\n`;
    md += `*Persona: ${currentRole.toUpperCase()} (${userId})*\n\n---\n\n`;

    messages.forEach((m) => {
      if (m.role === "user") {
        md += `### 👤 User Query (${m.timestamp || "N/A"})\n${m.content}\n\n`;
      } else {
        md += `### 🤖 Assistant Answer\n${m.content}\n\n`;
        if (m.confidence !== undefined) {
          md += `**Confidence**: ${(m.confidence * 100).toFixed(1)}%\n`;
        }
        if (m.trace?.path) {
          md += `**Route**: \`${m.trace.path}\` (${m.trace.latencyMs}ms)\n`;
        }
        if (m.guardrailStatus) {
          md += `**Guardrail Status**: \`${m.guardrailStatus}\`\n`;
        }
        if (m.sources && m.sources.length > 0) {
          md += `**Citations / Sources**:\n`;
          m.sources.forEach((s) => {
            md += `- **${s.record_id}**: ${s.snippet}\n`;
          });
        }
        md += `\n---\n\n`;
      }
    });

    const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `amypo_transcript_${Date.now()}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleExportJson = () => {
    const dataToExport = {
      exported_at: new Date().toISOString(),
      role: currentRole,
      user_id: userId,
      messages: messages.map((m) => ({
        id: m.id,
        role: m.role,
        content: m.content,
        timestamp: m.timestamp,
        confidence: m.confidence,
        route: m.trace?.path,
        telemetry: m.telemetry,
        guardrail_status: m.guardrailStatus,
        sources: m.sources,
      })),
    };

    const blob = new Blob([JSON.stringify(dataToExport, null, 2)], {
      type: "application/json;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `amypo_session_${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="flex flex-col w-full h-screen overflow-hidden bg-[#080c15] text-slate-100 font-sans select-text relative">
      <ActiveSceneBackground />
      {logoutError && (
        <p role="alert" className="z-20 px-4 py-2 bg-rose-950 text-rose-100">{logoutError}</p>
      )}
      {/* Top Navigation Bar */}
      <Header
        currentRole={currentRole}
        username={account.username}
        onSignOut={signOut}
        signingOut={signingOut}
        lastRoutingPath={selectedTrace?.path || null}
        lastLatencyMs={selectedTrace?.latencyMs || null}
        isTraceOpen={isTraceOpen}
        onToggleTrace={() => setIsTraceOpen(!isTraceOpen)}
        onClearChat={handleClearChat}
        messageCount={messages.length}
        useLlm={useLlm}
        onToggleLlm={() => setUseLlm((prev) => !prev)}
        onOpenPlacementMatcher={() => setIsPlacementModalOpen(true)}
        onOpenCommandPalette={() => setIsCommandPaletteOpen(true)}
        voiceController={voiceController}
      />

      {/* Main Container: Chat on Left, Collapsible Routing Trace Panel on Right */}
      <div className="flex-1 flex min-h-0 relative overflow-hidden">
        {/* Chat Interface */}
        <ChatInterface
          messages={messages}
          isLoading={isLoading}
          onSendMessage={(q) => handleSendMessage(q)}
          currentRole={currentRole}
          userId={userId}
          onSelectTrace={handleSelectTrace}
          useLlm={useLlm}
          onToggleLlm={() => setUseLlm((prev) => !prev)}
          voiceController={voiceController}
          activePath={selectedTrace?.path || null}
        />

        {/* Collapsible Routing Trace Side Panel */}
        <RoutingTracePanel
          trace={selectedTrace}
          isOpen={isTraceOpen}
          onToggle={() => setIsTraceOpen(!isTraceOpen)}
          useLlm={useLlm}
          onToggleLlm={() => setUseLlm((prev) => !prev)}
        />
      </div>

      {/* Interactive Placement & Skill Matcher Modal */}
      <PlacementMatcherModal
        isOpen={isPlacementModalOpen}
        onClose={() => setIsPlacementModalOpen(false)}
        activeStudentId={isStaff ? undefined : userId}
        onSelectQuery={(q) => {
          handleSendMessage(q);
        }}
      />

      {/* Linear-Style Power User Command Palette (⌘K / Ctrl+K) */}
      <CommandPalette
        isOpen={isCommandPaletteOpen}
        onClose={() => setIsCommandPaletteOpen(false)}
        onOpenPlacementModal={() => {
          setIsPlacementModalOpen(true);
        }}
        onToggleTrace={() => {
          setIsTraceOpen((prev) => !prev);
        }}
        useLlm={useLlm}
        onToggleLlm={() => setUseLlm((prev) => !prev)}
        autoVoice={voiceController.autoSpeak}
        onToggleAutoVoice={() => voiceController.setAutoSpeak((prev) => !prev)}
        onClearChat={handleClearChat}
        onExportMarkdown={handleExportMarkdown}
        onExportJson={handleExportJson}
      />

      {/* Global Bottom Attribution Strip */}
      <footer className="relative z-10 w-full border-t border-white/10 bg-[#080c15]/90 backdrop-blur-md py-2.5 px-4 text-center select-none shrink-0">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
          <div className="flex items-center gap-2">
            <Logo size={20} />
            <span className="font-bold text-white tracking-tight">Amypo Intelligence</span>
            <span className="text-slate-600">|</span>
            <span className="text-[11px] text-slate-400">Multi-Route Institutional Orbit</span>
          </div>

          <div className="flex items-center gap-1.5 text-[11px] text-slate-400">
            <span>Engineered for Campus Confidentiality</span>
            <span className="text-slate-600">·</span>
            <span className="inline-flex items-center gap-1 font-medium text-sky-300 bg-sky-500/10 border border-sky-500/20 px-2.5 py-0.5 rounded-full">
              grafted by <span className="font-semibold text-sky-200 font-mono">darkplasma</span>
            </span>
          </div>
        </div>
      </footer>
    </div>
  );
}