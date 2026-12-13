import React from 'react'
import { X } from 'lucide-react'
import { cn } from '@/lib/utils'
import type { ActivityVisualStatus } from '@/types'

export function Card({ className, children }: { className?: string; children: React.ReactNode }) {
  return (
    <div className={cn('glass-card rounded-2xl p-5', className)}>
      {children}
    </div>
  )
}

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'outline' | 'ghost' | 'danger' | 'success'
  size?: 'sm' | 'md' | 'lg'
}

export function Button({ variant = 'primary', size = 'md', className, children, ...props }: ButtonProps) {
  const variants: Record<string, string> = {
    primary:
      'bg-slate-900 hover:bg-slate-800 text-white border border-slate-900 shadow-sm [html[data-theme="noir-brass"]_&]:bg-gradient-to-b [html[data-theme="noir-brass"]_&]:from-[#f0ca7d] [html[data-theme="noir-brass"]_&]:to-[#c9923b] [html[data-theme="noir-brass"]_&]:hover:from-[#f6d692] [html[data-theme="noir-brass"]_&]:hover:to-[#d8a148] [html[data-theme="noir-brass"]_&]:text-[#0b0c10] [html[data-theme="noir-brass"]_&]:font-semibold [html[data-theme="noir-brass"]_&]:border-[#fde68a]/40 [html[data-theme="noir-brass"]_&]:shadow-[0_4px_16px_rgba(217,165,76,0.28),inset_0_1px_0_rgba(255,255,255,0.45)] [html[data-theme="cyber-jade"]_&]:bg-emerald-500 [html[data-theme="cyber-jade"]_&]:hover:bg-emerald-400 [html[data-theme="cyber-jade"]_&]:text-[#04100d] [html[data-theme="cyber-jade"]_&]:font-semibold [html[data-theme="cyber-jade"]_&]:border-emerald-300/40',
    secondary:
      'bg-slate-100 hover:bg-slate-200 text-slate-900 border border-slate-200 dark:bg-[#171922] dark:hover:bg-[#1f222d] dark:text-zinc-100 dark:border-amber-200/[0.12]',
    outline:
      'bg-white hover:bg-slate-50 text-slate-700 border border-slate-200 shadow-xs dark:bg-white/[0.02] dark:hover:bg-white/[0.06] dark:text-zinc-200 dark:border-white/[0.12]',
    ghost:
      'bg-transparent hover:bg-slate-100 text-slate-600 dark:hover:bg-white/[0.06] dark:text-zinc-300',
    danger: 'bg-rose-600 hover:bg-rose-500 text-white border border-rose-500/20',
    success: 'bg-emerald-600 hover:bg-emerald-500 text-white border border-emerald-500/20',
  }
  const sizes: Record<string, string> = {
    sm: 'px-3 py-1.5 text-xs rounded-lg',
    md: 'px-4 py-2 text-sm rounded-xl',
    lg: 'px-5 py-3 text-base rounded-xl',
  }
  return (
    <button
      className={cn(
        'inline-flex items-center justify-center gap-2 font-medium transition-all disabled:opacity-50 disabled:cursor-not-allowed active:scale-[0.99]',
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    >
      {children}
    </button>
  )
}

export function Input({ className, ...props }: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={cn(
        'w-full rounded-xl bg-white border border-slate-200 px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-teal-600/20 focus:border-teal-600 dark:bg-[#0e1017] dark:border-white/[0.09] dark:text-zinc-100 dark:placeholder:text-zinc-500 dark:focus:ring-indigo-500/40 dark:focus:border-indigo-400/60 transition-colors',
        className
      )}
      {...props}
    />
  )
}

export function Textarea({ className, ...props }: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return (
    <textarea
      className={cn(
        'w-full rounded-xl bg-white border border-slate-200 px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-teal-600/20 focus:border-teal-600 dark:bg-[#0e1017] dark:border-white/[0.09] dark:text-zinc-100 dark:placeholder:text-zinc-500 dark:focus:ring-indigo-500/40 dark:focus:border-indigo-400/60 transition-colors',
        className
      )}
      {...props}
    />
  )
}

export function Select({ className, children, ...props }: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={cn(
        'w-full rounded-xl bg-white border border-slate-200 px-3.5 py-2.5 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-600/20 focus:border-teal-600 dark:bg-[#0e1017] dark:border-white/[0.09] dark:text-zinc-100 dark:focus:ring-indigo-500/40 dark:focus:border-indigo-400/60 transition-colors',
        className
      )}
      {...props}
    >
      {children}
    </select>
  )
}

export function Badge({
  children,
  className,
  style,
}: {
  children: React.ReactNode
  className?: string
  style?: React.CSSProperties
}) {
  return (
    <span
      style={style}
      className={cn('inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium border', className)}
    >
      {children}
    </span>
  )
}

export function StatusBadge({ status }: { status: ActivityVisualStatus }) {
  const map: Record<ActivityVisualStatus, { label: string; cls: string }> = {
    completed: {
      label: 'Completed',
      cls: 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/15 dark:text-emerald-300 dark:border-emerald-500/30',
    },
    partially_completed: {
      label: 'Partially Completed',
      cls: 'bg-cyan-50 text-cyan-700 border-cyan-200 dark:bg-cyan-500/15 dark:text-cyan-300 dark:border-cyan-500/30',
    },
    in_progress: {
      label: 'In Progress',
      cls: 'bg-blue-50 text-blue-700 border-blue-200 dark:bg-blue-500/15 dark:text-blue-300 dark:border-blue-500/30',
    },
    paused: {
      label: 'Paused',
      cls: 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-500/15 dark:text-amber-300 dark:border-amber-500/30',
    },
    awaiting_report: {
      label: 'Awaiting Report',
      cls: 'bg-violet-50 text-violet-700 border-violet-200 dark:bg-violet-500/15 dark:text-violet-300 dark:border-violet-500/30',
    },
    upcoming: {
      label: 'Upcoming',
      cls: 'bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-700/40 dark:text-slate-300 dark:border-slate-600/50',
    },
    overdue: {
      label: 'Overdue',
      cls: 'bg-orange-50 text-orange-700 border-orange-200 dark:bg-orange-500/15 dark:text-orange-300 dark:border-orange-500/30',
    },
    missed: {
      label: 'Missed',
      cls: 'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-500/15 dark:text-rose-300 dark:border-rose-500/30',
    },
    skipped: {
      label: 'Skipped',
      cls: 'bg-slate-100 text-slate-500 border-slate-200 dark:bg-slate-800/80 dark:text-slate-400 dark:border-slate-700/60',
    },
    leave_exempt: {
      label: 'Leave Exempt',
      cls: 'bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-500/15 dark:text-indigo-300 dark:border-indigo-500/30',
    },
    rescheduled: {
      label: 'Rescheduled',
      cls: 'bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-700/40 dark:text-slate-300 dark:border-slate-600/50',
    },
  }
  const cfg = map[status] || map.upcoming
  return <Badge className={cfg.cls}>{cfg.label}</Badge>
}

export function Modal({
  open,
  onClose,
  title,
  subtitle,
  children,
  maxWidth = 'max-w-2xl',
}: {
  open: boolean
  onClose?: () => void
  title: string
  subtitle?: string
  children: React.ReactNode
  maxWidth?: string
}) {
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-slate-950/50 dark:bg-[#06070a]/80 backdrop-blur-md p-0 sm:p-4 overflow-y-auto">
      <div
        className={cn(
          'w-full bg-white border border-slate-200 dark:bg-[#11141d] dark:border-white/[0.1] rounded-t-2xl sm:rounded-2xl shadow-2xl max-h-[92vh] flex flex-col overflow-hidden',
          maxWidth
        )}
      >
        <div className="flex items-start justify-between gap-4 px-6 py-4 border-b border-slate-100 dark:border-white/[0.07]">
          <div>
            <h2 className="text-lg font-semibold text-slate-900 dark:text-white">{title}</h2>
            {subtitle && <p className="text-xs text-slate-500 dark:text-zinc-400 mt-0.5">{subtitle}</p>}
          </div>
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg p-1.5 text-slate-400 hover:text-slate-700 hover:bg-slate-100 dark:text-zinc-400 dark:hover:text-white dark:hover:bg-white/[0.06]"
              aria-label="Close modal"
            >
              <X className="h-5 w-5" />
            </button>
          )}
        </div>
        <div className="p-6 overflow-y-auto flex-1">{children}</div>
      </div>
    </div>
  )
}
