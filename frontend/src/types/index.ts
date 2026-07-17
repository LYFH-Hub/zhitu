export type InterviewStatus = 'CREATED' | 'RUNNING' | 'FINISHED'

export interface UserAccount {
  id: string
  email: string
  display_name: string
  created_at: string
}

export interface AuthResult {
  access_token: string
  token_type: 'bearer'
  user: UserAccount
}

export interface SkillOption {
  id: string
  name: string
  description: string
  focus_areas: string[]
}

export interface InterviewOptions {
  skills: SkillOption[]
  difficulties: string[]
  question_counts: number[]
  interview_rounds: string[]
}

export interface TargetRole {
  id: string
  title: string
  skill_id: string
  summary: string
  responsibilities: string
  skills: string[]
  is_custom: boolean
  created_at: string
  updated_at: string
}

export interface RoleRecommendation {
  role: TargetRole
  evidence: string[]
}

export interface ResumeUploadResult {
  job_id: string
  filename: string
  status: ResumeJobStatus
  progress: number
  message: string
  created_at: string
}

export type ResumeJobStatus = 'PENDING' | 'PROCESSING' | 'RETRYING' | 'SUCCEEDED' | 'FAILED'

export interface ResumeJob {
  id: string
  filename: string
  status: ResumeJobStatus
  progress: number
  message: string
  error: string | null
  attempts: number
  resume_id: string | null
  created_at: string
  updated_at: string
}

export interface ResumeSummary {
  id: string
  filename: string
  parser: 'text' | 'ocr'
  chunk_count: number
  interview_count: number
  preview: string
  created_at: string
}

export interface ResumeInterviewLink {
  id: string
  skill_name: string
  difficulty: string
  status: InterviewStatus
  overall_score: number | null
  created_at: string
}

export interface ResumeDetail {
  id: string
  filename: string
  parser: 'text' | 'ocr'
  content: string
  chunk_count: number
  created_at: string
  interviews: ResumeInterviewLink[]
}

export interface InterviewSummary {
  id: string
  source_session_id: string | null
  resume_id: string | null
  resume_filename: string | null
  target_role_id: string | null
  target_role_snapshot: TargetRole | null
  skill_id: string
  skill_name: string
  position: string
  difficulty: string
  interview_round: string
  pressure_mode: boolean
  status: InterviewStatus
  question_count: number
  target_question_count: number
  mode: 'STANDARD' | 'FOCUSED'
  overall_score: number | null
  created_at: string
  updated_at: string
  started_at: string | null
  completed_at: string | null
  duration_minutes: number | null
}

export interface InterviewMessage {
  id: string
  role: 'assistant' | 'user'
  content: string
  kind: string
  score: number | null
  question_index: number | null
  evaluation: {
    evaluation?: string
    strengths?: string[]
    improvements?: string[]
  } | null
  reference_answer: string | null
  created_at: string
}

export interface QuestionReview {
  question_index: number
  question: string
  answer: string
  kind: string
  score: number | null
  evaluation: string | null
  strengths: string[]
  improvements: string[]
  reference_answer: string | null
}

export interface InterviewDetail {
  id: string
  source_session_id: string | null
  resume_id: string | null
  resume_filename: string | null
  target_role_id: string | null
  target_role_snapshot: TargetRole | null
  skill_id: string
  skill_name: string
  position: string
  difficulty: string
  interview_round: string
  pressure_mode: boolean
  status: InterviewStatus
  current_question: string | null
  question_count: number
  target_question_count: number
  mode: 'STANDARD' | 'FOCUSED'
  practice_focus: string[]
  follow_up_count: number
  created_at: string
  updated_at: string
  started_at: string | null
  completed_at: string | null
  duration_minutes: number | null
  messages: InterviewMessage[]
  question_reviews: QuestionReview[]
}

export interface InterviewReport {
  id: string
  session_id: string
  overall_score: number
  summary: string
  strengths: string[]
  weaknesses: string[]
  suggestions: string[]
  dimensions: Record<string, number>
  markdown: string
  created_at: string
  question_reviews: QuestionReview[]
}

export interface InterviewStats {
  total: number
  completed: number
  in_progress: number
  average_score: number
  started: number
  completion_rate: number
  average_duration_minutes: number
  p95_first_token_ms: number
  average_feedback_rating: number
  question_feedback_count: number
  interview_feedback_count: number
}

export type QuestionFeedbackIssue = '相关' | '太难' | '太简单' | '题目重复' | '捏造经历'

export interface QuestionFeedback {
  id: string
  message_id: string
  issue_type: QuestionFeedbackIssue
  comment: string | null
  created_at: string
  updated_at: string
}

export interface InterviewFeedback {
  id: string
  rating: number
  comment: string | null
  created_at: string
  updated_at: string
}

export interface FeedbackBundle {
  interview: InterviewFeedback | null
  questions: QuestionFeedback[]
}

export interface InterviewAnalytics {
  skill_stats: Array<{
    skill_id: string
    skill_name: string
    sessions: number
    average_score: number
    latest_score: number
  }>
  score_trend: Array<{
    session_id: string
    skill_name: string
    mode: 'STANDARD' | 'FOCUSED'
    score: number
    created_at: string
  }>
  weak_points: Array<{ text: string; count: number }>
  focused_sessions: number
  average_improvement: number | null
  dimension_averages: Array<{ name: string; average_score: number }>
}

export interface HealthStatus {
  status: string
  database: string
  redis: string
  model_configured: boolean
  llm_model: string
  embedding_model: string
}

export interface StreamEvent {
  event: 'phase' | 'token' | 'complete' | 'error'
  data: Record<string, unknown>
}
