import { create } from 'zustand'
import { apiRequest, getAuthToken, setAuthToken } from '@/lib/api'
import type { User } from '@/types'

const CACHED_USER_KEY = 'pos_cached_user'

function loadCachedUser(): User | null {
  try {
    const raw = localStorage.getItem(CACHED_USER_KEY)
    return raw ? (JSON.parse(raw) as User) : null
  } catch {
    return null
  }
}

function saveCachedUser(user: User): void {
  try {
    localStorage.setItem(CACHED_USER_KEY, JSON.stringify(user))
  } catch {
    // ignore storage errors
  }
}

function fallbackOwnerUser(): User {
  let tz = 'Asia/Kolkata'
  try {
    tz = Intl.DateTimeFormat().resolvedOptions().timeZone || 'Asia/Kolkata'
  } catch {
    tz = 'Asia/Kolkata'
  }
  return {
    id: 1,
    name: 'Manish',
    email: 'manish@personal.os',
    timezone: tz,
    notification_preferences: {},
    created_at: new Date().toISOString(),
  }
}

interface AuthState {
  user: User | null
  isLoading: boolean
  isAuthenticated: boolean
  initialize: () => Promise<void>
  updateProfile: (patch: Partial<Pick<User, 'name' | 'timezone' | 'notification_preferences'>>) => Promise<void>
}

export const useAuthStore = create<AuthState>((set) => ({
  user: loadCachedUser(),
  isLoading: true,
  isAuthenticated: true,

  initialize: async () => {
    const token = getAuthToken()
    if (token) {
      try {
        const user = await apiRequest<User>('/auth/me')
        saveCachedUser(user)
        set({ user, isAuthenticated: true, isLoading: false })
        return
      } catch {
        setAuthToken(null)
      }
    }

    try {
      const res = await apiRequest<{ access_token: string; user: User }>('/auth/direct', {
        method: 'POST',
      })
      setAuthToken(res.access_token)
      saveCachedUser(res.user)
      set({ user: res.user, isAuthenticated: true, isLoading: false })
    } catch {
      const cached = loadCachedUser() || fallbackOwnerUser()
      set({ user: cached, isAuthenticated: true, isLoading: false })
    }
  },

  updateProfile: async (patch) => {
    const user = await apiRequest<User>('/auth/profile', {
      method: 'PATCH',
      body: JSON.stringify(patch),
    })
    saveCachedUser(user)
    set({ user })
  },
}))
