import { useEffect } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AppShell } from '@/components/layout/AppShell'
import { AnalyticsPage } from '@/pages/AnalyticsPage'
import { DailyReviewsPage } from '@/pages/DailyReviewsPage'
import { DashboardPage } from '@/pages/DashboardPage'
import { LiveTrackerPage } from '@/pages/LiveTrackerPage'
import { SettingsPage } from '@/pages/SettingsPage'
import { TaskHistoryPage } from '@/pages/TaskHistoryPage'
import { TimetableManagerPage } from '@/pages/TimetableManagerPage'
import { TodaySchedulePage } from '@/pages/TodaySchedulePage'
import { useAuthStore } from '@/store/authStore'

export function App() {
  const { isLoading, initialize } = useAuthStore()

  useEffect(() => {
    initialize()
  }, [initialize])

  if (isLoading) {
    return (
      <div className="min-h-screen bg-[#090d16] flex items-center justify-center text-slate-400 text-sm">
        Opening Personal Productivity OS...
      </div>
    )
  }

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell />}>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/schedule" element={<TodaySchedulePage />} />
          <Route path="/tracker" element={<LiveTrackerPage />} />
          <Route path="/timetable" element={<TimetableManagerPage />} />
          <Route path="/history" element={<TaskHistoryPage />} />
          <Route path="/analytics" element={<AnalyticsPage />} />
          <Route path="/reviews" element={<DailyReviewsPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}

export default App
