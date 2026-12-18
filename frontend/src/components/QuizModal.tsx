"use client";

import React, { useState, useEffect } from "react";
import {
  HelpCircle,
  CheckCircle2,
  XCircle,
  X,
  Award,
  BookOpen,
  ArrowRight,
  RotateCcw,
  Sparkles,
  Trophy,
  Brain,
  Layers,
  ChevronRight,
  Clock,
  Briefcase,
} from "lucide-react";
import { QuizTopic, QuizQuestionItem, QuizEvaluationResult, TalentBadge } from "@/types/chat";
import { SAMPLE_STUDENT_IDS } from "@/lib/constants";
import { cn } from "@/lib/utils";

interface QuizModalProps {
  isOpen: boolean;
  onClose: () => void;
  activeStudentId: string;
  onStudentIdChange?: (id: string) => void;
  onOpenPlacementMatcher?: () => void;
}

export function QuizModal({
  isOpen,
  onClose,
  activeStudentId,
  onStudentIdChange,
  onOpenPlacementMatcher,
}: QuizModalProps) {
  const [topics, setTopics] = useState<QuizTopic[]>([]);
  const [selectedTopic, setSelectedTopic] = useState<string>("dbms");
  const [quizQuestions, setQuizQuestions] = useState<QuizQuestionItem[]>([]);
  const [quizTitle, setQuizTitle] = useState<string>("Database Management Systems");
  const [courseCode, setCourseCode] = useState<string>("CS501");
  const [userAnswers, setUserAnswers] = useState<Record<string, number>>({});
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [evaluationResult, setEvaluationResult] = useState<QuizEvaluationResult | null>(null);
  const [talentBadges, setTalentBadges] = useState<TalentBadge[]>([]);
  const [isLoadingQuiz, setIsLoadingQuiz] = useState<boolean>(false);
  const [activeStep, setActiveStep] = useState<"selection" | "taking" | "results">("selection");

  // Load available quiz tracks
  useEffect(() => {
    if (!isOpen) return;
    async function loadTopics() {
      try {
        const res = await fetch("/api/v1/quiz/topics");
        if (!res.ok) throw new Error("Local API request failed");
        {
          const data = await res.json();
          setTopics(data.topics || []);
        }
      } catch {
        setTopics([]);
      }
    }
    loadTopics();
    loadStudentBadges();
  }, [isOpen, activeStudentId]);

  async function loadStudentBadges() {
    try {
      const res = await fetch(`/api/v1/quiz/history?student_id=${encodeURIComponent(activeStudentId)}`);
      if (res.ok) {
        const data = await res.json();
        setTalentBadges(data.talent_badges || []);
      }
    } catch {
      // Ignored
    }
  }

  // Start selected quiz
  async function handleStartQuiz(topicKey: string) {
    setSelectedTopic(topicKey);
    setIsLoadingQuiz(true);
    setUserAnswers({});
    setEvaluationResult(null);

    try {
      const res = await fetch(`/api/v1/quiz/start?topic=${encodeURIComponent(topicKey)}&student_id=${encodeURIComponent(activeStudentId)}`);
      if (res.ok) {
        const data = await res.json();
        setQuizQuestions(data.questions || []);
        setQuizTitle(data.title || "Subject Assessment");
        setCourseCode(data.course_code || "");
        setActiveStep("taking");
      }
    } catch {
      setQuizQuestions([]);
    } finally {
      setIsLoadingQuiz(false);
    }
  }

  // Option selection
  const handleSelectOption = (questionId: string, optionIndex: number) => {
    setUserAnswers((prev) => ({
      ...prev,
      [questionId]: optionIndex,
    }));
  };

  // Submit quiz answers
  async function handleSubmitQuiz() {
    setIsSubmitting(true);
    try {
      const res = await fetch("/api/v1/quiz/submit", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          student_id: activeStudentId,
          topic_key: selectedTopic,
          answers: userAnswers,
        }),
      });

      if (res.ok) {
        const data: QuizEvaluationResult = await res.json();
        setEvaluationResult(data);
        setActiveStep("results");
        loadStudentBadges();
      }
    } catch (err) {
      console.error("Quiz submission error:", err);
    } finally {
      setIsSubmitting(false);
    }
  }

  if (!isOpen) return null;

  const answeredCount = Object.keys(userAnswers).length;
  const totalQuestions = quizQuestions.length;
  const isAllAnswered = totalQuestions > 0 && answeredCount === totalQuestions;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-6 bg-black/75 backdrop-blur-md overflow-hidden animate-in fade-in duration-200">
      <div className="relative w-full max-w-4xl max-h-[92vh] flex flex-col rounded-3xl bg-[#0d131f] border border-white/10 shadow-2xl overflow-hidden text-white">
        
        {/* Header */}
        <div className="px-5 py-4 border-b border-white/10 flex items-center justify-between bg-[#090d16] shrink-0">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-2xl bg-sky-500/10 border border-sky-500/25 shadow-xs">
              <Brain className="w-5 h-5 text-sky-400" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-base sm:text-lg font-bold tracking-tight text-white flex items-center gap-1.5">
                  Student Technical Assessment & Skill Quiz
                </h2>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-sky-500/10 text-sky-300 border border-sky-500/20 font-semibold uppercase">
                  Zero Hallucination
                </span>
              </div>
              <p className="text-xs text-slate-400">
                Verified question bank evaluating real course accuracy and specialized talent for placements.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {/* Student ID Picker */}
            <div className="hidden sm:flex items-center gap-1.5 px-2.5 py-1 rounded-xl bg-white/5 border border-white/10 text-xs">
              <span className="text-slate-400">Student:</span>
              <select
                value={activeStudentId}
                onChange={(e) => onStudentIdChange?.(e.target.value)}
                disabled={!onStudentIdChange}
                className="bg-transparent font-mono text-sky-300 font-semibold focus:outline-none cursor-pointer"
              >
                {(onStudentIdChange ? Array.from(new Set([activeStudentId, ...SAMPLE_STUDENT_IDS])) : [activeStudentId]).map((id) => (
                  <option key={id} value={id} className="bg-slate-900 text-white">
                    {id}
                  </option>
                ))}
              </select>
            </div>

            <button
              onClick={onClose}
              className="p-1.5 rounded-xl text-slate-400 hover:text-white hover:bg-white/10 transition-colors cursor-pointer"
            >
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Modal Body */}
        <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-6">

          {/* STEP 1: Quiz Topic Selection */}
          {activeStep === "selection" && (
            <div className="space-y-6">
              {/* Badges Banner */}
              {talentBadges.length > 0 && (
                <div className="p-4 rounded-2xl bg-gradient-to-r from-amber-950/40 to-cyan-950/40 border border-amber-500/30">
                  <div className="flex items-center gap-2 mb-2">
                    <Trophy className="w-4 h-4 text-amber-400" />
                    <span className="text-xs font-bold uppercase tracking-wider text-amber-300 font-mono">
                      Verified Skill Badges for {activeStudentId}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {talentBadges.map((b) => (
                      <span
                        key={b.topic_key}
                        className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-xl bg-black/40 border border-amber-400/30 text-xs text-amber-200 font-mono"
                      >
                        <span>🏅</span>
                        <span className="font-semibold">{b.title}</span>:
                        <span className="text-amber-400 font-bold">{b.best_score_pct}%</span>
                        <span className="text-[10px] text-stone-400">({b.mastery_level})</span>
                      </span>
                    ))}
                  </div>
                </div>
              )}

              <div>
                <h3 className="text-sm font-semibold text-stone-300 uppercase tracking-wider font-mono mb-3">
                  Select Assessment Track
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {topics.map((t) => (
                    <div
                      key={t.topic_key}
                      onClick={() => handleStartQuiz(t.topic_key)}
                      className={cn(
                        "p-4 rounded-2xl border transition-all duration-200 cursor-pointer flex flex-col justify-between group",
                        selectedTopic === t.topic_key
                          ? "bg-cyan-950/40 border-cyan-400/60 shadow-lg shadow-cyan-950/40"
                          : "bg-white/5 border-white/10 hover:border-cyan-400/40 hover:bg-white/10"
                      )}
                    >
                      <div>
                        <div className="flex items-center justify-between mb-1.5">
                          <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-cyan-950/80 text-cyan-300 border border-cyan-800/50 font-bold">
                            {t.course_code || t.category}
                          </span>
                          <span className="text-xs text-stone-400 flex items-center gap-1">
                            <HelpCircle className="w-3.5 h-3.5 text-stone-400" />
                            {t.total_questions} Questions
                          </span>
                        </div>
                        <h4 className="text-sm font-bold text-white group-hover:text-cyan-300 transition-colors">
                          {t.title}
                        </h4>
                        <p className="text-xs text-stone-400 mt-1 line-clamp-2">
                          {t.description}
                        </p>
                      </div>

                      <div className="mt-4 pt-3 border-t border-white/10 flex items-center justify-between">
                        <span className="text-[11px] font-mono text-cyan-400 font-semibold group-hover:translate-x-1 transition-transform flex items-center gap-1">
                          Start Assessment <ChevronRight className="w-3.5 h-3.5" />
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* STEP 2: Active Quiz Taking */}
          {activeStep === "taking" && (
            <div className="space-y-6">
              {/* Quiz Header Bar */}
              <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 p-4 rounded-2xl bg-white/5 border border-white/10">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-cyan-950 text-cyan-300 border border-cyan-700">
                      {courseCode}
                    </span>
                    <h3 className="text-base font-bold text-white">{quizTitle}</h3>
                  </div>
                  <p className="text-xs text-stone-400 mt-0.5">
                    Select the single most accurate option for each question. Explanations provided upon submission.
                  </p>
                </div>

                <div className="flex items-center gap-3 shrink-0">
                  <div className="text-right">
                    <span className="text-xs text-stone-400 font-mono">Progress:</span>{" "}
                    <span className="text-sm font-bold text-cyan-300 font-mono">
                      {answeredCount} / {totalQuestions}
                    </span>
                  </div>
                  <button
                    onClick={() => setActiveStep("selection")}
                    className="px-3 py-1.5 rounded-xl border border-white/15 bg-white/5 text-xs text-stone-300 hover:text-white hover:bg-white/10 cursor-pointer"
                  >
                    Change Track
                  </button>
                </div>
              </div>

              {/* Questions List */}
              <div className="space-y-6">
                {quizQuestions.map((q, idx) => {
                  const chosen = userAnswers[q.id];
                  return (
                    <div
                      key={q.id}
                      className="p-5 rounded-2xl bg-white/5 border border-white/10 space-y-3"
                    >
                      <div className="flex items-start gap-3">
                        <span className="flex items-center justify-center w-6 h-6 rounded-full bg-cyan-950 border border-cyan-500/40 text-cyan-300 text-xs font-mono font-bold shrink-0">
                          {idx + 1}
                        </span>
                        <h4 className="text-sm font-medium text-white leading-relaxed">
                          {q.question}
                        </h4>
                      </div>

                      <div className="grid grid-cols-1 gap-2 pt-2 pl-9">
                        {q.options.map((opt, optIdx) => {
                          const isSelected = chosen === optIdx;
                          return (
                            <button
                              key={optIdx}
                              type="button"
                              onClick={() => handleSelectOption(q.id, optIdx)}
                              className={cn(
                                "w-full text-left p-3 rounded-xl border text-xs sm:text-sm transition-all duration-150 cursor-pointer flex items-center justify-between",
                                isSelected
                                  ? "bg-sky-500/20 border-sky-400 text-sky-100 font-medium shadow-md shadow-sky-950/40"
                                  : "bg-slate-900/60 border-white/10 text-slate-300 hover:border-white/20 hover:bg-slate-850"
                              )}
                            >
                              <div className="flex items-center gap-2.5">
                                <span className={cn(
                                  "w-5 h-5 rounded-full border flex items-center justify-center text-[10px] font-mono",
                                  isSelected ? "border-sky-400 bg-sky-500 text-slate-950 font-bold" : "border-slate-600 text-slate-400"
                                )}>
                                  {String.fromCharCode(65 + optIdx)}
                                </span>
                                <span>{opt}</span>
                              </div>
                              {isSelected && <CheckCircle2 className="w-4 h-4 text-sky-400 shrink-0" />}
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  );
                })}
              </div>

              {/* Submit Action Bottom Bar */}
              <div className="sticky bottom-0 p-4 rounded-2xl bg-[#090d16]/95 border border-white/10 backdrop-blur-md flex items-center justify-between">
                <span className="text-xs text-slate-400">
                  {isAllAnswered ? "All questions answered. Ready for verification." : `Answer all questions (${totalQuestions - answeredCount} remaining)`}
                </span>

                <button
                  type="button"
                  onClick={handleSubmitQuiz}
                  disabled={!isAllAnswered || isSubmitting}
                  className={cn(
                    "px-5 py-2.5 rounded-xl font-bold text-xs sm:text-sm shadow-md transition-all flex items-center gap-2",
                    isAllAnswered && !isSubmitting
                      ? "bg-gradient-to-r from-sky-500 to-blue-600 text-white hover:from-sky-400 hover:to-blue-500 cursor-pointer shadow-sky-950/40"
                      : "bg-white/10 text-slate-500 cursor-not-allowed"
                  )}
                >
                  {isSubmitting ? "Evaluating..." : "Submit Quiz & Verify Skills"}
                  <ArrowRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}

          {/* STEP 3: Quiz Results & Detailed Explanation Breakdown */}
          {activeStep === "results" && evaluationResult && (
            <div className="space-y-6">
              {/* Score Highlight Banner */}
              <div className={cn(
                "p-6 rounded-3xl border flex flex-col sm:flex-row items-center justify-between gap-6",
                evaluationResult.passed
                  ? "bg-gradient-to-r from-emerald-950/60 to-cyan-950/60 border-emerald-500/40"
                  : "bg-gradient-to-r from-amber-950/60 to-red-950/60 border-amber-500/40"
              )}>
                <div className="space-y-1.5 text-center sm:text-left">
                  <div className="flex items-center justify-center sm:justify-start gap-2">
                    <span className={cn(
                      "px-2.5 py-0.5 rounded-full text-xs font-mono font-bold uppercase tracking-wider",
                      evaluationResult.passed ? "bg-emerald-400 text-black" : "bg-amber-400 text-black"
                    )}>
                      {evaluationResult.passed ? "Passed / Verified" : "Needs Review"}
                    </span>
                    <span className="text-xs text-stone-300 font-mono">
                      {evaluationResult.topic_title}
                    </span>
                  </div>

                  <h3 className="text-xl sm:text-2xl font-black text-white">
                    {evaluationResult.talent_badge}
                  </h3>
                  <p className="text-xs sm:text-sm text-stone-300 max-w-xl">
                    {evaluationResult.feedback}
                  </p>
                </div>

                <div className="flex items-center gap-4 shrink-0">
                  <div className="text-center p-3 rounded-2xl bg-black/40 border border-white/10 min-w-[100px]">
                    <div className="text-2xl sm:text-3xl font-black text-cyan-400 font-mono">
                      {evaluationResult.percentage}%
                    </div>
                    <div className="text-[10px] text-stone-400 uppercase font-mono mt-0.5">
                      {evaluationResult.score} / {evaluationResult.total_questions} Correct
                    </div>
                  </div>

                  {onOpenPlacementMatcher && (
                    <button
                      type="button"
                      onClick={() => {
                        onClose();
                        onOpenPlacementMatcher();
                      }}
                      className="px-4 py-3 rounded-2xl bg-amber-500 hover:bg-amber-400 text-black font-bold text-xs flex items-center gap-1.5 shadow-lg shadow-amber-500/20 cursor-pointer"
                    >
                      <Briefcase className="w-4 h-4" />
                      <span>View Role Matches</span>
                    </button>
                  )}
                </div>
              </div>

              {/* Detailed Breakdown */}
              <div>
                <h4 className="text-sm font-bold text-stone-300 uppercase tracking-wider font-mono mb-3">
                  Ground-Truth Answer Key & Technical Explanations
                </h4>

                <div className="space-y-4">
                  {evaluationResult.breakdown.map((item, idx) => (
                    <div
                      key={item.question_id}
                      className={cn(
                        "p-4 rounded-2xl border space-y-2.5",
                        item.is_correct
                          ? "bg-emerald-950/20 border-emerald-500/30"
                          : "bg-red-950/20 border-red-500/30"
                      )}
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex items-start gap-2.5">
                          {item.is_correct ? (
                            <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0 mt-0.5" />
                          ) : (
                            <XCircle className="w-5 h-5 text-red-400 shrink-0 mt-0.5" />
                          )}
                          <span className="text-sm font-semibold text-white">
                            {idx + 1}. {item.question}
                          </span>
                        </div>
                        <span className={cn(
                          "text-[10px] font-mono px-2 py-0.5 rounded font-bold uppercase shrink-0",
                          item.is_correct ? "bg-emerald-950 text-emerald-300" : "bg-red-950 text-red-300"
                        )}>
                          {item.is_correct ? "Correct (+1)" : "Incorrect (0)"}
                        </span>
                      </div>

                      <div className="text-xs space-y-1 pl-7 font-mono">
                        <div className="text-stone-300">
                          <span className="text-stone-500">Your Answer:</span>{" "}
                          <span className={item.is_correct ? "text-emerald-300 font-bold" : "text-red-300 font-bold"}>
                            {item.chosen_text}
                          </span>
                        </div>
                        {!item.is_correct && (
                          <div className="text-emerald-300">
                            <span className="text-stone-500">Correct Answer:</span>{" "}
                            <span className="font-bold">{item.correct_text}</span>
                          </div>
                        )}
                      </div>

                      <div className="mt-2 pt-2 border-t border-white/10 pl-7 text-xs text-stone-400 bg-black/20 p-2.5 rounded-xl">
                        <span className="font-bold text-cyan-300 font-mono">Concept Explanation: </span>
                        {item.explanation}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Retake or Switch Track */}
              <div className="flex items-center justify-between pt-2">
                <button
                  type="button"
                  onClick={() => handleStartQuiz(selectedTopic)}
                  className="px-4 py-2 rounded-xl border border-white/20 bg-white/5 text-xs text-stone-200 hover:text-white hover:bg-white/10 flex items-center gap-2 cursor-pointer font-medium"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                  Retake This Quiz
                </button>

                <button
                  type="button"
                  onClick={() => setActiveStep("selection")}
                  className="px-5 py-2 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-black text-xs font-bold flex items-center gap-2 cursor-pointer shadow-sm"
                >
                  Try Another Topic
                  <ArrowRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}

        </div>
      </div>
    </div>
  );
}
