"use client";

import React, { useState, useEffect } from "react";
import {
  Briefcase,
  CheckCircle2,
  AlertCircle,
  X,
  Building2,
  GraduationCap,
  ArrowRight,
  Filter,
  Search,
  Award,
} from "lucide-react";
import { CompanyOpening, RecommendedOpening } from "@/types/chat";

interface PlacementMatcherModalProps {
  isOpen: boolean;
  onClose: () => void;
  activeStudentId?: string;
  onSelectQuery: (query: string) => void;
}

export function PlacementMatcherModal({
  isOpen,
  onClose,
  activeStudentId,
  onSelectQuery,
}: PlacementMatcherModalProps) {
  const [activeTab, setActiveTab] = useState<"catalogue" | "student">("catalogue");
  const [openings, setOpenings] = useState<CompanyOpening[]>([]);
  const [selectedOpeningId, setSelectedOpeningId] = useState("");
  const [studentRecommendations, setStudentRecommendations] = useState<RecommendedOpening[]>([]);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [searchFilter, setSearchFilter] = useState("");

  useEffect(() => {
    if (!isOpen || (activeTab === "student" && !activeStudentId)) return;
    const controller = new AbortController();
    const catalogue = activeTab === "catalogue";
    const endpoint = catalogue
      ? "/api/v1/placement/openings"
      : `/api/v1/placement/suggest-roles?student_id=${encodeURIComponent(activeStudentId ?? "")}`;

    async function loadRoles() {
      setStatus("loading");
      try {
        const res = await fetch(endpoint, { signal: controller.signal });
        if (!res.ok) throw new Error("Could not load placement records");
        const data = await res.json();
        if (controller.signal.aborted) return;
        if (catalogue) setOpenings(data.openings);
        else setStudentRecommendations(data.recommended_openings);
        setStatus("ready");
      } catch {
        if (!controller.signal.aborted) setStatus("error");
      }
    }
    void loadRoles();
    return () => controller.abort();
  }, [isOpen, activeTab, activeStudentId]);

  if (!isOpen) return null;

  const filteredOpenings = openings.filter(
    (o) =>
      o.opening_id.toLowerCase().includes(searchFilter.toLowerCase()) ||
      o.company_name.toLowerCase().includes(searchFilter.toLowerCase()) ||
      o.role_title.toLowerCase().includes(searchFilter.toLowerCase()) ||
      o.required_skills.some((s) => s.toLowerCase().includes(searchFilter.toLowerCase()))
  );

  const currentOpening = filteredOpenings.find((o) => o.opening_id === selectedOpeningId) ?? filteredOpenings[0];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-md p-3 sm:p-6 overflow-y-auto">
      <div className="relative w-full max-w-5xl bg-[#0d131f] rounded-2xl shadow-2xl border border-white/10 flex flex-col max-h-[92vh] overflow-hidden animate-in fade-in zoom-in-95 duration-200">
        {/* Top Header */}
        <div className="px-5 py-4 border-b border-white/10 bg-[#090d16] flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-center text-amber-400">
              <Briefcase className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-bold text-white font-serif">
                  Placement roles
                </h2>
              </div>
              <p className="text-xs text-slate-400">
                Roles and requirements from the placement database snapshot
              </p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="p-2 rounded-xl text-slate-400 hover:text-white hover:bg-white/10 transition-colors"
            title="Close modal"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* View Mode Toggle Tabs */}
        <div className="px-5 pt-3 border-b border-white/10 bg-slate-950/60 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2">
              <button
                onClick={() => setActiveTab("catalogue")}
                className={`px-4 py-2 text-sm font-semibold rounded-t-xl border-b-2 transition-all flex items-center gap-2 ${
                  activeTab === "catalogue"
                    ? "border-amber-400 text-amber-300 bg-white/[0.04] shadow-xs"
                    : "border-transparent text-slate-400 hover:text-white"
                }`}
              >
                <Building2 className="w-4 h-4" />
                Role catalogue
              </button>

            {activeStudentId && <button
              onClick={() => setActiveTab("student")}
              className={`px-4 py-2 text-sm font-semibold rounded-t-xl border-b-2 transition-all flex items-center gap-2 ${
                activeTab === "student"
                  ? "border-emerald-400 text-emerald-300 bg-white/[0.04] shadow-xs"
                  : "border-transparent text-slate-400 hover:text-white"
              }`}
            >
              <GraduationCap className="w-4 h-4" />
              My matches
            </button>}
          </div>

        </div>

        {/* Modal Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-5">
          {status === "loading" ? (
            <p role="status" className="text-sm text-slate-300">Loading placement records…</p>
          ) : status === "error" ? (
            <p role="alert" className="text-sm text-rose-300">Could not load placement records.</p>
          ) : activeTab === "catalogue" ? (
            /* ─────────────────────────────────────────────────────────────────
               PLACEMENT ROLE CATALOGUE
               ───────────────────────────────────────────────────────────────── */
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
              {/* Left Column: Company Openings Selector */}
              <div className="lg:col-span-4 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
                    <Building2 className="w-3.5 h-3.5 text-amber-400" />
                    Select Company Opening
                  </h3>
                  <span className="text-xs text-slate-500 font-medium">{openings.length} Recorded roles</span>
                </div>

                {/* Filter input */}
                <div className="relative">
                  <Search className="w-3.5 h-3.5 absolute left-3 top-2.5 text-slate-400" />
                  <input
                    type="text"
                    value={searchFilter}
                    onChange={(e) => setSearchFilter(e.target.value)}
                    placeholder="Search company or skill..."
                    className="w-full text-xs pl-8 pr-3 py-2 rounded-xl border border-slate-800 bg-slate-900/90 text-white placeholder-slate-500 focus:outline-none focus:border-amber-500 focus:ring-1 focus:ring-amber-500/30"
                  />
                </div>

                {/* Openings list */}
                <div className="space-y-2 max-h-[460px] overflow-y-auto pr-1">
                  {filteredOpenings.map((op) => {
                    const isSelected = op.opening_id === currentOpening?.opening_id;
                    return (
                      <button
                        key={op.opening_id}
                        onClick={() => setSelectedOpeningId(op.opening_id)}
                        className={`w-full text-left p-3 rounded-xl border transition-all ${
                          isSelected
                            ? "border-amber-500/60 bg-amber-500/10 shadow-xs ring-1 ring-amber-500/30"
                            : "border-white/10 bg-white/[0.02] hover:border-white/20 hover:bg-white/[0.05]"
                        }`}
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-xs text-white">{op.company_name}</span>
                          <span className="text-[11px] font-semibold text-emerald-300 bg-emerald-500/15 px-2 py-0.5 rounded-full border border-emerald-500/30">
                            {op.ctc}
                          </span>
                        </div>
                        <p className="text-xs text-slate-300 font-medium mt-1 truncate">{op.role_title} · {op.opening_id}</p>
                        <div className="flex flex-wrap gap-1 mt-2">
                          {op.required_skills.slice(0, 3).map((sk) => (
                            <span
                              key={sk}
                              className="text-[10px] px-1.5 py-0.2 rounded bg-slate-800 text-slate-300 font-mono border border-slate-700/60"
                            >
                              {sk}
                            </span>
                          ))}
                          {op.required_skills.length > 3 && (
                            <span className="text-[10px] text-slate-500">+{op.required_skills.length - 3}</span>
                          )}
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Selected role details */}
              <div className="lg:col-span-8 space-y-4">
                {!currentOpening && <p className="text-sm text-slate-400">No roles match this search.</p>}
                {currentOpening && (
                  <>
                    {/* Role Requirements Banner */}
                    <div className="p-4 rounded-xl bg-slate-900/90 border border-white/10 shadow-xs space-y-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <span className="text-xs font-bold text-amber-400 tracking-wide uppercase">
                            {currentOpening.company_name}
                          </span>
                          <h3 className="text-base font-bold text-white font-serif">
                            {currentOpening.role_title}
                          </h3>
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="text-xs px-2.5 py-1 rounded-full bg-emerald-500/15 text-emerald-300 font-bold border border-emerald-500/30">
                            💰 {currentOpening.ctc}
                          </span>
                          <span className="text-xs px-2.5 py-1 rounded-full bg-slate-800 text-slate-300 font-medium border border-slate-700">
                            📍 {currentOpening.location}
                          </span>
                        </div>
                      </div>

                      {/* Required Tech Stack */}
                      <div>
                        <span className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                          Required Tech Stack:
                        </span>
                        <div className="flex flex-wrap gap-1.5 mt-1">
                          {currentOpening.required_skills.map((sk) => (
                            <span
                              key={sk}
                              className="text-xs px-2 py-0.5 rounded-lg bg-amber-500/10 text-amber-300 font-semibold border border-amber-500/25"
                            >
                              {sk}
                            </span>
                          ))}
                        </div>
                      </div>

                      {/* Criteria & Eligibility Cutoffs */}
                      <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-white/10 text-xs text-slate-400">
                        <span>
                          <strong className="text-slate-200">Min CGPA:</strong> {currentOpening.min_cgpa}
                        </span>
                        <span>•</span>
                        <span>
                          <strong className="text-slate-200">Min Attendance:</strong> {currentOpening.min_attendance}%
                        </span>
                        <span>•</span>
                        <span>
                          <strong className="text-slate-200">Positions:</strong> {currentOpening.positions_open}
                        </span>
                        <span>•</span>
                        <span>
                          <strong className="text-slate-200">Recorded deadline:</strong> {currentOpening.deadline ?? "Unavailable"}
                        </span>
                      </div>
                    </div>

                    <button
                      onClick={() => {
                        onSelectQuery(`Tell me about ${currentOpening.opening_id}`);
                        onClose();
                      }}
                      className="rounded-lg bg-amber-500/15 px-4 py-2 text-sm font-semibold text-amber-300 hover:bg-amber-500/25"
                    >
                      Ask about {currentOpening.opening_id}
                    </button>
                  </>
                )}
              </div>
            </div>
          ) : (
            /* ─────────────────────────────────────────────────────────────────
               STUDENT MODE: My Recommended Company Roles
               ───────────────────────────────────────────────────────────────── */
            <div className="space-y-4">
              <div className="p-4 rounded-xl bg-slate-900/90 border border-white/10 shadow-xs flex flex-wrap items-center justify-between gap-3">
                <div>
                  <span className="text-xs font-bold text-amber-400 uppercase">
                    Personalized Opportunity Matcher
                  </span>
                  <h3 className="text-base font-bold text-white font-serif">
                    Role matches for {activeStudentId}
                  </h3>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Roles that meet academic requirements are ranked by your recorded skills.
                  </p>
                </div>

              </div>

              {studentRecommendations.length === 0 && (
                <p className="text-sm text-slate-400">No roles meet your recorded eligibility criteria.</p>
              )}
              {/* Recommended Openings Cards */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {studentRecommendations.map((op) => (
                  <div
                    key={op.opening_id}
                    className="p-4 rounded-xl bg-slate-900/80 border border-white/10 hover:border-amber-500/30 transition-all shadow-xs space-y-3"
                  >
                    <div className="flex items-start justify-between">
                      <div>
                        <span className="text-xs font-bold text-amber-400">{op.company_name}</span>
                        <h4 className="text-sm font-bold text-white">{op.role_title}</h4>
                        <span className="text-xs text-slate-400">
                          {op.ctc} | {op.location}
                        </span>
                      </div>

                      <div className="text-right flex flex-col items-end gap-1">
                        <span
                          className={`text-sm px-2.5 py-1 rounded-full font-bold border ${
                            op.match_percentage >= 85
                              ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
                              : "bg-sky-500/15 text-sky-300 border-sky-500/30"
                          }`}
                        >
                          {op.match_percentage}% Match
                        </span>
                      </div>
                    </div>

                    {/* Drive Attendance Advice Banner */}
                    {op.suggest_attend_status && (
                      <div
                        className={`p-2.5 rounded-lg border text-xs flex items-start gap-2 ${
                          op.suggest_attend_status.includes("Strongly Recommended")
                            ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-200"
                            : op.suggest_attend_status.includes("Recommended")
                            ? "bg-sky-500/10 border-sky-500/30 text-sky-200"
                            : op.suggest_attend_status.includes("Caution")
                            ? "bg-amber-500/10 border-amber-500/30 text-amber-200"
                            : "bg-rose-500/10 border-rose-500/30 text-rose-200"
                        }`}
                      >
                        <Award className="w-4 h-4 shrink-0 mt-0.5 text-emerald-400" />
                        <div>
                          <div className="font-bold flex items-center gap-1.5">
                            <span>Attendance Suggestion:</span>
                            <span className="underline decoration-1">{op.suggest_attend_status}</span>
                          </div>
                          {op.attend_guidance && (
                            <p className="mt-0.5 text-[11px] opacity-90 leading-relaxed">
                              {op.attend_guidance}
                            </p>
                          )}
                        </div>
                      </div>
                    )}

                    {/* Matched & Missing Skills */}
                    <div className="space-y-1.5">
                      <div>
                        <span className="text-[10px] font-bold text-slate-400 uppercase">Skills You Have:</span>
                        <div className="flex flex-wrap gap-1 mt-1">
                          {op.matched_skills.map((sk) => (
                            <span
                              key={sk}
                              className="text-[11px] px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-300 border border-emerald-500/25 font-medium"
                            >
                              ✓ {sk}
                            </span>
                          ))}
                        </div>
                      </div>

                      {op.missing_skills.length > 0 && (
                        <div>
                          <span className="text-[10px] font-bold text-slate-400 uppercase">
                            Recommended to Prepare:
                          </span>
                          <div className="flex flex-wrap gap-1 mt-1">
                            {op.missing_skills.map((sk) => (
                              <span
                                key={sk}
                                className="text-[11px] px-2 py-0.5 rounded bg-amber-500/10 text-amber-300 border border-amber-500/25"
                              >
                                {sk}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>

                    {/* Guidance */}
                    <p className="text-xs text-slate-300 bg-slate-950/60 p-2.5 rounded-lg border border-white/5">
                      {op.fit_rationale}
                    </p>

                    <div className="flex items-center justify-between pt-1">
                      <span className="text-[11px] text-slate-400">Recorded deadline: {op.deadline}</span>
                      <button
                        onClick={() => {
                          onSelectQuery(
                            `Am I eligible for ${op.opening_id}?`
                          );
                          onClose();
                        }}
                        className="text-xs text-amber-400 hover:text-amber-300 font-semibold hover:underline cursor-pointer"
                      >
                        Check eligibility →
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-5 py-3 border-t border-white/10 bg-slate-950/80 flex items-center justify-between text-xs text-slate-400">
          <span>AMYPO Career &amp; Placement Cell • Deterministic Skill Compatibility Engine</span>
          <button
            onClick={onClose}
            className="px-4 py-1.5 rounded-xl border border-slate-700 bg-slate-800 hover:bg-slate-700 text-slate-200 font-medium transition-colors cursor-pointer"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
