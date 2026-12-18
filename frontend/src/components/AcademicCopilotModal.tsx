"use client";

import React, { useState, useEffect } from "react";
import {
  X,
  Gauge,
  Calculator,
  Compass,
  Sparkles,
  TrendingUp,
  AlertTriangle,
  CheckCircle2,
  ChevronRight,
  BookOpen,
  Target,
  ArrowUpRight,
  Percent,
} from "lucide-react";
import { SAMPLE_STUDENT_IDS } from "@/lib/constants";

interface AcademicCopilotModalProps {
  isOpen: boolean;
  onClose: () => void;
  activeStudentId: string;
  onStudentIdChange?: (id: string) => void;
  onSelectQuery: (query: string) => void;
}

interface AttendanceDiagnostic {
  course_code: string;
  course_name: string;
  current_pct: number;
  classes_attended: number;
  total_classes: number;
  target_pct: number;
  classes_needed: number;
  classes_safe_to_miss: number;
  diagnostic_summary: string;
}

interface GpaProjection {
  student_id: string;
  name: string;
  current_cgpa: number;
  completed_semesters: number;
  target_cgpa: number;
  next_sem_credits: number;
  required_sgpa: number;
  is_feasible: boolean;
  feasibility_assessment: string;
}

interface ReadinessData {
  student_id: string;
  student_name: string;
  company: string;
  role: string;
  readiness_score_pct: number;
  readiness_level: string;
  component_factors: {
    skill_fit_score: number;
    quiz_mastery_pct: number | null;
    academic_cgpa: number;
    attendance_pct: number;
  };
}

export function AcademicCopilotModal({
  isOpen,
  onClose,
  activeStudentId,
  onStudentIdChange,
  onSelectQuery,
}: AcademicCopilotModalProps) {
  const [activeTab, setActiveTab] = useState<"attendance" | "gpa" | "readiness">("attendance");
  const [targetAttendance, setTargetAttendance] = useState<number>(75);
  const [attendanceData, setAttendanceData] = useState<AttendanceDiagnostic[]>([]);
  const [targetGpa, setTargetGpa] = useState<number>(8.5);
  const [gpaData, setGpaData] = useState<GpaProjection | null>(null);
  const [selectedCompany, setSelectedCompany] = useState<string>("Google");
  const [readinessData, setReadinessData] = useState<ReadinessData | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(false);

  // Fetch Attendance Recovery Diagnostics
  useEffect(() => {
    if (!isOpen) return;
    async function fetchAttendance() {
      setIsLoading(true);
      try {
        const res = await fetch(
          `/api/v1/analytics/attendance-recovery?student_id=${activeStudentId}&target=${targetAttendance}`
        );
        if (!res.ok) throw new Error("Local API request failed");
        {
          const data = await res.json();
          setAttendanceData(data.recovery_diagnostics || []);
        }
      } catch {
        setAttendanceData([]);
      } finally {
        setIsLoading(false);
      }
    }
    fetchAttendance();
  }, [isOpen, activeStudentId, targetAttendance]);

  // Fetch GPA Goal Projection
  useEffect(() => {
    if (!isOpen) return;
    async function fetchGpa() {
      try {
        const res = await fetch(
          `/api/v1/analytics/gpa-projection?student_id=${activeStudentId}&target_cgpa=${targetGpa}`
        );
        if (!res.ok) throw new Error("Local API request failed");
        {
          const data = await res.json();
          setGpaData(data);
        }
      } catch {
        setGpaData(null);
      }
    }
    fetchGpa();
  }, [isOpen, activeStudentId, targetGpa]);

  // Fetch Interview Readiness Index
  useEffect(() => {
    if (!isOpen) return;
    async function fetchReadiness() {
      try {
        const res = await fetch(
          `/api/v1/placement/readiness-index?student_id=${activeStudentId}&target=${selectedCompany}`
        );
        if (!res.ok) throw new Error("Local API request failed");
        {
          const data = await res.json();
          setReadinessData(data);
        }
      } catch {
        setReadinessData(null);
      }
    }
    fetchReadiness();
  }, [isOpen, activeStudentId, selectedCompany]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-6 bg-black/75 backdrop-blur-md animate-in fade-in duration-200">
      <div className="relative w-full max-w-4xl max-h-[92vh] flex flex-col rounded-3xl border border-white/10 bg-[#0d131f] shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-white/10 bg-[#090d16]">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-2xl bg-sky-500/10 border border-sky-500/25 text-sky-400 shadow-xs">
              <Compass className="w-5 h-5 animate-spin-slow" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-bold text-white tracking-tight">Academic &amp; Placement Copilot</h2>
                <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded-full bg-sky-500/15 text-sky-300 border border-sky-500/30 uppercase">
                  Analytical Engine
                </span>
              </div>
              <p className="text-xs text-slate-400">
                Attendance Shortage Early Warning · GPA Goal Projection Simulator · Interview Pass Probability Index
              </p>
            </div>
          </div>

          <button
            onClick={onClose}
            className="p-2 rounded-xl text-slate-400 hover:text-white hover:bg-white/10 transition-colors cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Student Selector Sub-Bar */}
        <div className="px-6 py-2.5 bg-slate-950/60 border-b border-white/5 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-2">
            <span className="text-slate-400">Active Student:</span>
            <div className="flex items-center gap-1.5">
              {(onStudentIdChange ? Array.from(new Set([activeStudentId, ...SAMPLE_STUDENT_IDS])) : [activeStudentId]).map((sid) => (
                <button
                  key={sid}
                  onClick={() => onStudentIdChange?.(sid)}
                  disabled={!onStudentIdChange}
                  className={`px-2.5 py-1 rounded-lg font-mono text-xs font-semibold transition-all cursor-pointer ${
                    activeStudentId === sid
                      ? "bg-sky-500 text-slate-950 shadow-md shadow-sky-500/30"
                      : "bg-slate-900 text-slate-300 hover:bg-slate-800 border border-slate-800"
                  }`}
                >
                  {sid}
                </button>
              ))}
            </div>
          </div>

          {/* Tab Selector */}
          <div className="flex items-center gap-1 bg-slate-900/90 p-1 rounded-xl border border-white/10">
            <button
              onClick={() => setActiveTab("attendance")}
              className={`flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium transition-all cursor-pointer ${
                activeTab === "attendance"
                  ? "bg-sky-500 text-slate-950 font-semibold shadow-xs"
                  : "text-slate-300 hover:text-white"
              }`}
            >
              <Gauge className="w-3.5 h-3.5" />
              Attendance Early Warning
            </button>
            <button
              onClick={() => setActiveTab("gpa")}
              className={`flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium transition-all cursor-pointer ${
                activeTab === "gpa"
                  ? "bg-sky-500 text-slate-950 font-semibold shadow-xs"
                  : "text-slate-300 hover:text-white"
              }`}
            >
              <Calculator className="w-3.5 h-3.5" />
              GPA Simulator
            </button>
            <button
              onClick={() => setActiveTab("readiness")}
              className={`flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-medium transition-all cursor-pointer ${
                activeTab === "readiness"
                  ? "bg-sky-500 text-slate-950 font-semibold shadow-xs"
                  : "text-slate-300 hover:text-white"
              }`}
            >
              <Target className="w-3.5 h-3.5" />
              Interview Odds P(pass)
            </button>
          </div>
        </div>

        {/* Modal Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {/* TAB 1: ATTENDANCE RECOVERY */}
          {activeTab === "attendance" && (
            <div className="space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-4 p-4 rounded-2xl bg-white/[0.02] border border-white/10">
                <div>
                  <h3 className="text-sm font-bold text-white flex items-center gap-2">
                    <Gauge className="w-4 h-4 text-cyan-400" />
                    Target Threshold Calculator
                  </h3>
                  <p className="text-xs text-stone-400 mt-0.5">
                    Select target attendance threshold to compute exact consecutive classes required:
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {[75, 80, 85].map((pct) => (
                    <button
                      key={pct}
                      onClick={() => setTargetAttendance(pct)}
                      className={`px-3 py-1.5 rounded-xl font-mono text-xs font-bold transition-all ${
                        targetAttendance === pct
                          ? "bg-cyan-500 text-black shadow-md shadow-cyan-500/20"
                          : "bg-white/5 text-stone-300 border border-white/10 hover:bg-white/10"
                      }`}
                    >
                      {pct}% Threshold
                    </button>
                  ))}
                </div>
              </div>

              {/* Subject Breakdown Cards */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {attendanceData.map((s) => {
                  const hasShortage = s.classes_needed > 0;
                  return (
                    <div
                      key={s.course_code}
                      className={`p-4 rounded-2xl border transition-all ${
                        hasShortage
                          ? "bg-amber-950/20 border-amber-500/30 shadow-[0_0_20px_rgba(245,158,11,0.05)]"
                          : "bg-emerald-950/20 border-emerald-500/30 shadow-[0_0_20px_rgba(16,185,129,0.05)]"
                      }`}
                    >
                      <div className="flex items-start justify-between">
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-black/40 text-cyan-300 border border-cyan-800/40">
                              {s.course_code}
                            </span>
                            <span className="font-bold text-sm text-white">{s.course_name}</span>
                          </div>
                          <p className="text-xs text-stone-400 mt-1">
                            Attended: <strong className="text-white">{s.classes_attended}</strong> / {s.total_classes} classes
                          </p>
                        </div>
                        <span
                          className={`text-lg font-black font-mono ${
                            hasShortage ? "text-amber-400" : "text-emerald-400"
                          }`}
                        >
                          {s.current_pct}%
                        </span>
                      </div>

                      <div className="mt-4 pt-3 border-t border-white/5 flex items-center justify-between text-xs">
                        <div className="flex items-center gap-1.5">
                          {hasShortage ? (
                            <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
                          ) : (
                            <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                          )}
                          <span className={hasShortage ? "text-amber-200 font-medium" : "text-emerald-200 font-medium"}>
                            {s.diagnostic_summary}
                          </span>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>

              {/* Chat Shortcut */}
              <div className="flex justify-end pt-2">
                <button
                  onClick={() => {
                    onClose();
                    onSelectQuery(`How many classes do I need to attend to reach ${targetAttendance}% attendance?`);
                  }}
                  className="flex items-center gap-2 px-4 py-2 rounded-xl bg-cyan-950/80 hover:bg-cyan-900 border border-cyan-500/40 text-cyan-200 text-xs font-bold transition-all"
                >
                  Ask Copilot in Chat
                  <ArrowUpRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}

          {/* TAB 2: GPA SIMULATOR */}
          {activeTab === "gpa" && gpaData && (
            <div className="space-y-6">
              <div className="p-6 rounded-2xl bg-white/[0.02] border border-white/10 space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="text-sm font-bold text-white flex items-center gap-2">
                      <Calculator className="w-4 h-4 text-cyan-400" />
                      Cumulative GPA Goal Slider
                    </h3>
                    <p className="text-xs text-stone-400 mt-0.5">
                      Slide your target CGPA to simulate the required semester SGPA:
                    </p>
                  </div>
                  <span className="text-2xl font-black font-mono text-cyan-400">
                    {targetGpa.toFixed(2)}
                  </span>
                </div>

                <input
                  type="range"
                  min="6.5"
                  max="10.0"
                  step="0.1"
                  value={targetGpa}
                  onChange={(e) => setTargetGpa(parseFloat(e.target.value))}
                  className="w-full accent-cyan-400 cursor-pointer"
                />

                <div className="flex justify-between text-[11px] font-mono text-stone-400">
                  <span>Current: {gpaData.current_cgpa.toFixed(2)}</span>
                  <span>Target: {targetGpa.toFixed(2)}</span>
                  <span>Max Scale: 10.00</span>
                </div>
              </div>

              {/* Projection Result Card */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div className="p-4 rounded-2xl bg-white/[0.02] border border-white/10">
                  <span className="text-xs text-stone-400">Required Next Sem SGPA</span>
                  <div className="text-3xl font-black font-mono mt-1 text-cyan-300">
                    {gpaData.required_sgpa} <span className="text-sm text-stone-400">/ 10.0</span>
                  </div>
                </div>

                <div className="p-4 rounded-2xl bg-white/[0.02] border border-white/10">
                  <span className="text-xs text-stone-400">Feasibility Rating</span>
                  <div className="text-lg font-bold mt-1 text-white">
                    {gpaData.is_feasible ? "✅ Achievable" : "⚠️ Demanding"}
                  </div>
                  <p className="text-xs text-stone-400 mt-0.5">{gpaData.feasibility_assessment}</p>
                </div>

                <div className="p-4 rounded-2xl bg-white/[0.02] border border-white/10">
                  <span className="text-xs text-stone-400">Upcoming Semester Workload</span>
                  <div className="text-xl font-bold mt-1 text-white font-mono">
                    {gpaData.next_sem_credits} Credits
                  </div>
                  <p className="text-xs text-stone-400 mt-0.5">Approx. 6 theoretical & lab courses</p>
                </div>
              </div>

              <div className="flex justify-end pt-2">
                <button
                  onClick={() => {
                    onClose();
                    onSelectQuery(`Simulate target GPA ${targetGpa} for next semester`);
                  }}
                  className="flex items-center gap-2 px-4 py-2 rounded-xl bg-cyan-950/80 hover:bg-cyan-900 border border-cyan-500/40 text-cyan-200 text-xs font-bold transition-all"
                >
                  Ask Copilot in Chat
                  <ArrowUpRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}

          {/* TAB 3: READINESS ODDS P(PASS) */}
          {activeTab === "readiness" && readinessData && (
            <div className="space-y-6">
              <div className="flex flex-wrap items-center justify-between gap-4 p-4 rounded-2xl bg-white/[0.02] border border-white/10">
                <div>
                  <h3 className="text-sm font-bold text-white flex items-center gap-2">
                    <Target className="w-4 h-4 text-cyan-400" />
                    Target Company Placement Drive
                  </h3>
                  <p className="text-xs text-stone-400 mt-0.5">
                    Readiness score based on recorded inputs:
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  {["Google", "Microsoft", "Amazon", "Zoho"].map((comp) => (
                    <button
                      key={comp}
                      onClick={() => setSelectedCompany(comp)}
                      className={`px-3 py-1.5 rounded-xl font-semibold text-xs transition-all ${
                        selectedCompany === comp
                          ? "bg-cyan-500 text-black shadow-md shadow-cyan-500/20"
                          : "bg-white/5 text-stone-300 border border-white/10 hover:bg-white/10"
                      }`}
                    >
                      {comp}
                    </button>
                  ))}
                </div>
              </div>

              {/* Probability Banner */}
              <div className="p-6 rounded-2xl bg-gradient-to-br from-cyan-950/40 via-purple-950/30 to-black border border-cyan-500/40 flex flex-wrap items-center justify-between gap-6">
                <div>
                  <span className="text-xs font-mono uppercase text-cyan-400 font-bold tracking-wider">
                    {readinessData.company} · {readinessData.role}
                  </span>
                  <div className="flex items-baseline gap-3 mt-1">
                    <span className="text-4xl font-black font-mono text-white">
                      {readinessData.readiness_score_pct}%
                    </span>
                    <span className="text-sm font-semibold text-cyan-300">
                      [{readinessData.readiness_level}]
                    </span>
                  </div>
                  <p className="text-xs text-stone-400 mt-2 max-w-md">
                    Deterministic Formula: <code>P(pass) = (0.45 × Skill) + (0.25 × Quiz) + (0.20 × GPA) + (0.10 × Attendance)</code>
                  </p>
                </div>

                <div className="grid grid-cols-2 gap-3 text-xs font-mono">
                  <div className="p-2.5 rounded-xl bg-black/40 border border-white/10">
                    <span className="text-stone-400">Skill Fit (45%):</span>
                    <div className="text-white font-bold">{readinessData.component_factors.skill_fit_score}%</div>
                  </div>
                  <div className="p-2.5 rounded-xl bg-black/40 border border-white/10">
                    <span className="text-stone-400">Quiz Index (25%):</span>
                    <div className="text-white font-bold">{readinessData.component_factors.quiz_mastery_pct === null ? "No attempts" : `${readinessData.component_factors.quiz_mastery_pct}%`}</div>
                  </div>
                  <div className="p-2.5 rounded-xl bg-black/40 border border-white/10">
                    <span className="text-stone-400">CGPA Factor (20%):</span>
                    <div className="text-white font-bold">{readinessData.component_factors.academic_cgpa} / 10</div>
                  </div>
                  <div className="p-2.5 rounded-xl bg-black/40 border border-white/10">
                    <span className="text-stone-400">Attendance (10%):</span>
                    <div className="text-white font-bold">{readinessData.component_factors.attendance_pct}%</div>
                  </div>
                </div>
              </div>

              <div className="flex justify-end gap-3 pt-2">
                <button
                  onClick={() => {
                    onClose();
                    onSelectQuery(`What is my skill gap roadmap for ${selectedCompany}?`);
                  }}
                  className="flex items-center gap-2 px-4 py-2 rounded-xl bg-purple-950/80 hover:bg-purple-900 border border-purple-500/40 text-purple-200 text-xs font-bold transition-all"
                >
                  <BookOpen className="w-4 h-4" />
                  View 8-Week Learning Roadmap
                </button>
                <button
                  onClick={() => {
                    onClose();
                    onSelectQuery(`What is my interview readiness index for ${selectedCompany}?`);
                  }}
                  className="flex items-center gap-2 px-4 py-2 rounded-xl bg-cyan-950/80 hover:bg-cyan-900 border border-cyan-500/40 text-cyan-200 text-xs font-bold transition-all"
                >
                  Ask Copilot in Chat
                  <ArrowUpRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
