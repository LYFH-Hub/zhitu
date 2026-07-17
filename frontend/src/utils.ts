import type { InterviewStatus } from './types'

export function formatDate(value: string): string {
  return new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(new Date(value))
}

export function statusText(status: InterviewStatus): string {
  return { CREATED: '待开始', RUNNING: '进行中', FINISHED: '已完成' }[status]
}

export function showError(error: unknown): string {
  return error instanceof Error ? error.message : '操作失败，请稍后重试'
}

export function cleanQuestionText(value: string): string {
  return value
    .replace(/\*\*|__|`/g, '')
    .replace(/^\s{0,3}(?:#{1,6}\s+|[-*]\s+|\d+[.)]\s+)/gm, '')
    .trim()
}
