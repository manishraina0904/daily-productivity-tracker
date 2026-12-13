import { create } from 'zustand'

export type AppTheme = 'noir-brass' | 'cyber-jade' | 'executive-light'

const THEME_KEY = 'pos_theme_v2'

export const THEME_OPTIONS: { id: AppTheme; label: string; shortLabel: string; isDark: boolean; themeColor: string }[] = [
  { id: 'noir-brass', label: 'Noir Brass (Signature Dark)', shortLabel: 'Noir Brass', isDark: true, themeColor: '#07080b' },
  { id: 'cyber-jade', label: 'Emerald Obsidian', shortLabel: 'Jade Dark', isDark: true, themeColor: '#060a09' },
  { id: 'executive-light', label: 'Executive Light', shortLabel: 'Light', isDark: false, themeColor: '#f4f5f8' },
]

export function applyThemeToDocument(theme: AppTheme) {
  const opt = THEME_OPTIONS.find((t) => t.id === theme) || THEME_OPTIONS[0]
  const root = document.documentElement
  root.setAttribute('data-theme', opt.id)
  if (opt.isDark) {
    root.classList.add('dark')
  } else {
    root.classList.remove('dark')
  }
  const meta = document.querySelector('meta[name="theme-color"]')
  if (meta) {
    meta.setAttribute('content', opt.themeColor)
  }
}

function getInitialTheme(): AppTheme {
  try {
    const saved = localStorage.getItem(THEME_KEY) as AppTheme | null
    if (saved && THEME_OPTIONS.some((t) => t.id === saved)) {
      return saved
    }
  } catch {
    // ignore
  }
  return 'noir-brass'
}

interface ThemeState {
  theme: AppTheme
  setTheme: (theme: AppTheme) => void
}

const initial = getInitialTheme()
if (typeof document !== 'undefined') {
  applyThemeToDocument(initial)
}

export const useThemeStore = create<ThemeState>((set) => ({
  theme: initial,
  setTheme: (theme) => {
    try {
      localStorage.setItem(THEME_KEY, theme)
    } catch {
      // ignore
    }
    applyThemeToDocument(theme)
    set({ theme })
  },
}))
