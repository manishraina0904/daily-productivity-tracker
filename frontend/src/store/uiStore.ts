import { create } from 'zustand'

export interface ToastMessage {
  id: string
  title: string
  description?: string
  variant?: 'info' | 'success' | 'warning' | 'error'
}

interface UiState {
  toasts: ToastMessage[]
  isOnline: boolean
  setOnline: (online: boolean) => void
  pushToast: (toast: Omit<ToastMessage, 'id'>) => void
  dismissToast: (id: string) => void
}

export const useUiStore = create<UiState>((set) => ({
  toasts: [],
  isOnline: typeof navigator !== 'undefined' ? navigator.onLine : true,

  setOnline: (online) => set({ isOnline: online }),

  pushToast: (toast) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`
    set((s) => ({ toasts: [...s.toasts.slice(-4), { ...toast, id }] }))
    setTimeout(() => {
      set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) }))
    }, 5500)
  },

  dismissToast: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
}))
