import type {
  HealthStatus,
  AuthResult,
  InterviewDetail,
  InterviewAnalytics,
  InterviewOptions,
  InterviewReport,
  InterviewStats,
  InterviewSummary,
  ResumeDetail,
  ResumeSummary,
  ResumeUploadResult,
  ResumeJob,
  RoleRecommendation,
  TargetRole,
  FeedbackBundle,
  InterviewFeedback,
  QuestionFeedback,
  QuestionFeedbackIssue,
} from '../types'
import { accessToken, clearAuth } from '../auth'

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api').replace(/\/$/, '')

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message)
  }
}

async function errorMessage(response: Response): Promise<string> {
  let message = `请求失败 (${response.status})`
  try {
    const body = (await response.json()) as { message?: string; detail?: string }
    message = body.message || body.detail || message
  } catch {
    // Keep the HTTP fallback when the response is not JSON.
  }
  return message
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers)
  const token = accessToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers })
  if (response.status === 401 && !path.startsWith('/auth/')) {
    clearAuth()
    window.location.assign('/login')
  }
  if (!response.ok) throw new ApiError(await errorMessage(response), response.status)
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

function queryString(values: Record<string, string | undefined>): string {
  const params = new URLSearchParams()
  Object.entries(values).forEach(([key, value]) => {
    if (value) params.set(key, value)
  })
  const text = params.toString()
  return text ? `?${text}` : ''
}

export const api = {
  register: (payload: { email: string; display_name: string; password: string }) =>
    request<AuthResult>('/auth/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  login: (payload: { email: string; password: string }) =>
    request<AuthResult>('/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  logout: () => request<void>('/auth/logout', { method: 'POST' }),
  deleteAccount: (payload: { password: string; confirmation: string }) =>
    request<void>('/auth/account', {
      method: 'DELETE',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  health: () => request<HealthStatus>('/health'),
  options: () => request<InterviewOptions>('/interviews/options'),
  listRoles: () => request<TargetRole[]>('/roles'),
  recommendRoles: (resumeId: string) =>
    request<RoleRecommendation[]>(`/roles/recommendations${queryString({ resume_id: resumeId })}`),
  createRole: (payload: {
    title: string
    skill_id: string
    summary: string
    responsibilities: string
    skills: string[]
  }) =>
    request<TargetRole>('/roles', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  deleteRole: (id: string) => request<void>(`/roles/${id}`, { method: 'DELETE' }),
  listResumes: (query = '') => request<ResumeSummary[]>(`/resumes${queryString({ query })}`),
  getResume: (id: string) => request<ResumeDetail>(`/resumes/${id}`),
  deleteResume: (id: string) => request<void>(`/resumes/${id}`, { method: 'DELETE' }),
  getInterview: (id: string) => request<InterviewDetail>(`/interviews/${id}`),
  listInterviews: (filters: { query?: string; status?: string; skill_id?: string } = {}) =>
    request<InterviewSummary[]>(`/interviews${queryString(filters)}`),
  interviewStats: () => request<InterviewStats>('/interviews/stats'),
  interviewAnalytics: () => request<InterviewAnalytics>('/interviews/analytics'),
  getReport: (id: string) => request<InterviewReport>(`/reports/${id}`),
  getFeedback: (id: string) => request<FeedbackBundle>(`/interviews/${id}/feedback`),
  saveQuestionFeedback: (
    sessionId: string,
    messageId: string,
    payload: { issue_type: QuestionFeedbackIssue; comment?: string },
  ) =>
    request<QuestionFeedback>(`/interviews/${sessionId}/questions/${messageId}/feedback`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  saveInterviewFeedback: (sessionId: string, payload: { rating: number; comment?: string }) =>
    request<InterviewFeedback>(`/interviews/${sessionId}/feedback`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  createInterview: (payload: {
    resume_id: string | null
    target_role_id: string | null
    skill_id: string
    difficulty: string
    question_count: number
    interview_round: string
    pressure_mode: boolean
  }) =>
    request<InterviewSummary>('/interviews', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  restartInterview: (id: string) =>
    request<InterviewSummary>(`/interviews/${id}/restart`, { method: 'POST' }),
  createFocusedPractice: (id: string) =>
    request<InterviewSummary>(`/interviews/${id}/practice`, { method: 'POST' }),
  deleteInterview: (id: string) => request<void>(`/interviews/${id}`, { method: 'DELETE' }),
  downloadReportPdf: async (sessionId: string, filename: string) => {
    const response = await fetch(`${API_BASE_URL}/reports/${sessionId}/pdf`, {
      headers: { Authorization: `Bearer ${accessToken()}` },
    })
    if (!response.ok) throw new ApiError(await errorMessage(response), response.status)
    const url = URL.createObjectURL(await response.blob())
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    link.click()
    URL.revokeObjectURL(url)
  },
  getResumeJob: (id: string) => request<ResumeJob>(`/resumes/jobs/${id}`),
  retryResumeJob: (id: string) =>
    request<ResumeJob>(`/resumes/jobs/${id}/retry`, { method: 'POST' }),
  uploadResume: (file: File, onProgress?: (percent: number) => void) =>
    new Promise<ResumeUploadResult>((resolve, reject) => {
      const xhr = new XMLHttpRequest()
      xhr.open('POST', `${API_BASE_URL}/resumes`)
      const token = accessToken()
      if (token) xhr.setRequestHeader('Authorization', `Bearer ${token}`)
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable) onProgress?.(Math.min(10, Math.round((event.loaded / event.total) * 10)))
      }
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          onProgress?.(10)
          resolve(JSON.parse(xhr.responseText) as ResumeUploadResult)
          return
        }
        try {
          const body = JSON.parse(xhr.responseText) as { message?: string; detail?: string }
          reject(new ApiError(body.message || body.detail || `上传失败 (${xhr.status})`, xhr.status))
        } catch {
          reject(new ApiError(`上传失败 (${xhr.status})`, xhr.status))
        }
      }
      xhr.onerror = () => reject(new ApiError('无法连接后端服务', 0))
      const form = new FormData()
      form.append('file', file)
      xhr.send(form)
    }),
}
