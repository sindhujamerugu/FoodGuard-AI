import { useState, useCallback, type ReactNode } from 'react'
import { useLocation } from 'react-router-dom'
import { useAuth } from '@/context/AuthContext'
import { Sidebar } from './Sidebar'
import { MobileNav } from './MobileNav'
import { Topbar } from './Topbar'
import { cn } from '@/lib/cn'
import { useTranslation, type TranslationKey } from '@/i18n/LanguageContext'

interface AppShellProps {
  title: string
  children: ReactNode
}

const ROUTE_TITLE_KEYS: Record<string, TranslationKey> = {
  Dashboard: 'dashboard.customer.heading',
  'Reviewer Dashboard': 'dashboard.reviewer.heading',
  'Admin Dashboard': 'dashboard.admin.heading',
  'Complaint Details': 'page.title.complaintDetails',
  'Reviewer Activity': 'page.title.reviewerActivity',
  'Complaint Case Review': 'page.title.complaintReview',
  'New Restaurant': 'page.title.newRestaurant',
  'Edit Restaurant': 'page.title.editRestaurant',
  'Complaint Queue': 'page.title.complaintQueue',
  'Complaint Investigation': 'page.title.investigation',
  'Restaurant Verification': 'page.title.restaurantVerification',
  'Reports Queue': 'page.title.reportsQueue',
  'Report Details': 'page.title.reportDetails',
  'Report Case Review': 'page.title.reportReview',
  'My Feedback': 'page.title.myFeedback',
  'Submit Feedback': 'page.title.feedback',
  'Feedback Submitted': 'page.title.feedbackSubmitted',
  'My Reports': 'reports.list.title',
  'My Complaints': 'complaints.list.title',
}

export function AppShell({ title, children }: AppShellProps) {
  const { user } = useAuth()
  const { pathname } = useLocation()
  const t = useTranslation()
  const [mobileNavOpen, setMobileNavOpen] = useState(false)
  const [, setSidebarCollapsed] = useState(false)

  const handleCollapsedChange = useCallback((collapsed: boolean) => {
    setSidebarCollapsed(collapsed)
  }, [])

  if (!user) return null

  const titleKey =
    ROUTE_TITLE_KEYS[title] ??
    (title.startsWith('Complaint Investigation #') ? 'page.title.investigation' : undefined) ??
    (title.startsWith('Case #CMP-') ? 'page.title.complaintReview' : undefined) ??
    (title.startsWith('Case #REP-') ? 'page.title.reportReview' : undefined)
  const localizedTitle = titleKey ? t(titleKey) : title

  return (
    <div className="app-surface flex min-h-screen">
      <Sidebar role={user.role} onCollapsedChange={handleCollapsedChange} />
      <MobileNav role={user.role} open={mobileNavOpen} onClose={() => setMobileNavOpen(false)} />
      <div
        className={cn(
          'flex min-w-0 flex-1 flex-col transition-all duration-300 ease-in-out',
        )}
      >
        <Topbar title={localizedTitle} onMenuClick={() => setMobileNavOpen(true)} />
        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <div key={pathname} className="page-enter mx-auto max-w-6xl">{children}</div>
        </main>
      </div>
    </div>
  )
}
