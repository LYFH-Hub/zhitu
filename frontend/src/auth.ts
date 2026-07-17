import { reactive } from 'vue'

import type { AuthResult, UserAccount } from './types'

const TOKEN_KEY = 'career-interviewer-token'
const USER_KEY = 'career-interviewer-user'

function savedUser(): UserAccount | null {
  try {
    const value = localStorage.getItem(USER_KEY)
    return value ? (JSON.parse(value) as UserAccount) : null
  } catch {
    return null
  }
}

export const authState = reactive({
  token: localStorage.getItem(TOKEN_KEY) || '',
  user: savedUser(),
})

export function setAuth(result: AuthResult): void {
  authState.token = result.access_token
  authState.user = result.user
  localStorage.setItem(TOKEN_KEY, result.access_token)
  localStorage.setItem(USER_KEY, JSON.stringify(result.user))
}

export function clearAuth(): void {
  authState.token = ''
  authState.user = null
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
}

export function accessToken(): string {
  return authState.token
}
