import { API_BASE_URL, ApiError } from './client'
import type { StreamEvent } from '../types'
import { accessToken } from '../auth'

function parseEvent(block: string): StreamEvent | null {
  let event = 'message'
  const dataLines: string[] = []
  for (const line of block.split('\n')) {
    if (line.startsWith('event:')) event = line.slice(6).trim()
    if (line.startsWith('data:')) dataLines.push(line.slice(5).trim())
  }
  if (!dataLines.length) return null
  return {
    event: event as StreamEvent['event'],
    data: JSON.parse(dataLines.join('\n')) as Record<string, unknown>,
  }
}

export async function consumeSse(
  path: string,
  body: Record<string, unknown> | undefined,
  onEvent: (event: StreamEvent) => void,
): Promise<void> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${accessToken()}`,
      ...(body ? { 'Content-Type': 'application/json' } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!response.ok || !response.body) {
    let message = `流式请求失败 (${response.status})`
    try {
      const payload = (await response.json()) as { message?: string; detail?: string }
      message = payload.message || payload.detail || message
    } catch {
      // Keep the HTTP fallback.
    }
    throw new ApiError(message, response.status)
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { done, value } = await reader.read()
    buffer += decoder.decode(value, { stream: !done }).replace(/\r\n/g, '\n')
    const blocks = buffer.split('\n\n')
    buffer = blocks.pop() || ''
    for (const block of blocks) {
      const parsed = parseEvent(block)
      if (parsed) onEvent(parsed)
    }
    if (done) break
  }
  if (buffer.trim()) {
    const parsed = parseEvent(buffer)
    if (parsed) onEvent(parsed)
  }
}
