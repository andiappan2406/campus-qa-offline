export type UserRole = "student" | "staff";

export type RoutingPath = "cache" | "sql" | "vector" | "llm";

export interface SourceCitation {
  record_id: string;
  snippet: string;
  title?: string;
  score?: number;
  collection?: string;
  url?: string;
}

export interface RoutingStep {
  name: string;
  status: "completed" | "skipped" | "fallback";
  latencyMs: number;
  details?: string;
}

export interface RoutingTrace {
  path: RoutingPath;
  latencyMs: number;
  decisionReason: string;
  steps: RoutingStep[];
  // Path-specific metrics
  cachedAt?: string;
  cacheKey?: string;
  sqlQuery?: string;
  tablesAccessed?: string[];
  vectorSimilarity?: number;
  indexName?: string;
  topK?: number;
  isInferred?: boolean;
  model?: string;
  tokensUsed?: {
    prompt: number;
    completion: number;
    total: number;
  };
  telemetry?: Record<string, number>;
  guardrailStatus?: string;
  retrievalMethod?: string;
  agenticTrace?: AgenticTrace;
  activeAgents?: string[];
  principlesCited?: string[];
  isDatabaseBacked?: boolean;
  isExternalKnowledge?: boolean;
  disclaimer?: string;
}

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: string;
  confidence?: number; // 0.0 to 1.0
  sources?: SourceCitation[];
  trace?: RoutingTrace;
  userId?: string;
  userRole?: UserRole;
  isStreaming?: boolean;
  suggestedFollowups?: string[];
  telemetry?: Record<string, number>;
  guardrailStatus?: string;
  feedbackRating?: "thumbs_up" | "thumbs_down";
  agenticTrace?: AgenticTrace;
  activeAgents?: string[];
  principlesCited?: string[];
  isDatabaseBacked?: boolean;
  isExternalKnowledge?: boolean;
  disclaimer?: string;
}

export interface AgentStepTrace {
  agent_role: string;
  thought: string;
  action?: string;
  tool_call?: {
    tool_name: string;
    arguments: Record<string, unknown>;
    output_summary: string;
    duration_ms: number;
    status?: string;
  };
  observation?: string;
  reflection?: string;
  timestamp?: number;
}

export interface AgenticTrace {
  plan: string[];
  active_agents: string[];
  steps: AgentStepTrace[];
  working_principles: string[];
  total_latency_ms: number;
  reflection_verdict: string;
  grounding_score: number;
}

export interface InnovationPrinciple {
  id: string;
  title: string;
  badge: string;
  summary: string;
  icon: string;
  mechanisms: string[];
}

export interface AskRequestBody {
  question: string;
  user_id?: string;
  use_llm?: boolean;
  agentic?: boolean;
}

export interface AskResponseBody {
  answer: string;
  sources: SourceCitation[];
  confidence: number;
  route?: string;
  offload_plan?: Record<string, unknown>[];
  reasoning_trace?: string[];
  execution_steps?: string[];
  suggested_followups?: string[];
  telemetry?: Record<string, number>;
  guardrail_status?: string;
  trace?: RoutingTrace;
  agentic_trace?: AgenticTrace;
  active_agents?: string[];
  principles_cited?: string[];
  is_database_backed?: boolean;
  is_external_knowledge?: boolean;
  disclaimer?: string;
}

export interface CompanyOpening {
  opening_id: string;
  company_name: string;
  role_title: string;
  required_skills: string[];
  preferred_skills: string[];
  min_cgpa: number;
  min_attendance: number;
  eligible_departments: string[];
  ctc: string;
  location: string;
  positions_open: number;
  deadline: string | null;
  description: string;
}

export interface MatchedCandidate {
  student_id: string;
  name: string;
  department: string;
  semester: number;
  gpa: number;
  attendance_percentage: number;
  email: string;
  match_percentage: number;
  skill_score: number;
  matched_skills: string[];
  matched_required_skills: string[];
  matched_preferred_skills: string[];
  missing_skills: string[];
  missing_required_skills: string[];
  missing_preferred_skills: string[];
  is_fully_eligible: boolean;
  eligibility_flags: string[];
  recommendation_tier: string;
  recommendation_badge: string;
  fit_rationale: string;
  projects: string[];
  certifications: string[];
}

export interface RecommendedOpening {
  opening_id: string;
  company_name: string;
  role_title: string;
  ctc: string;
  location: string;
  deadline: string;
  required_skills: string[];
  match_percentage: number;
  recommendation_tier: string;
  recommendation_badge: string;
  suggest_attend_status?: string;
  attend_guidance?: string;
  is_fully_eligible: boolean;
  eligibility_flags: string[];
  matched_skills: string[];
  missing_skills: string[];
  fit_rationale: string;
}

export interface DatabaseHealthStatus {
  status: "ok";
  database_engine: string;
  institutional_databases: string[];
  record_counts: Record<string, number>;
  read_only: boolean;
}

export interface QuizTopic {
  topic_key: string;
  title: string;
  category: string;
  course_code: string;
  description: string;
  total_questions: number;
}

export interface QuizQuestionItem {
  id: string;
  question: string;
  options: string[];
}

export interface QuizQuestionBreakdown {
  question_id: string;
  question: string;
  options: string[];
  chosen_index: number | null;
  chosen_text: string;
  correct_index: number;
  correct_text: string;
  is_correct: boolean;
  explanation: string;
}

export interface QuizEvaluationResult {
  success: boolean;
  attempt_id: string;
  student_id: string;
  topic_key: string;
  topic_title: string;
  course_code: string;
  score: number;
  total_questions: number;
  percentage: number;
  passed: boolean;
  talent_tier: string;
  talent_badge: string;
  feedback: string;
  breakdown: QuizQuestionBreakdown[];
}

export interface TalentBadge {
  topic_key: string;
  title: string;
  mastery_level: string;
  best_score_pct: number;
  last_tested: number;
}

