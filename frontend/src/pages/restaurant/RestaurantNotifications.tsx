/**
 * Restaurant Owner Notification Center
 * ─────────────────────────────────────
 * Premium notification experience for RESTAURANT_USER role.
 * Reuses the existing notification backend, React-Query hooks,
 * and Axios client — no mock data, no duplicate APIs.
 *
 * Features:
 * • Summary stat cards (Total / Unread / Read)
 * • 5-tab filter (All / Unread / Read / Restaurant Claims / Other)
 * • Enhanced notification cards with tone-matched icons and colors
 * • Mark individual or all as read with optimistic UI feedback
 * • Staggered entrance animations using existing Reveal / CSS keyframes
 * • Full loading, error and empty states
 * • Respects prefers-reduced-motion
 */

import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  BadgeCheck,
  Bell,
  BellOff,
  Building2,
  CheckCheck,
  CheckCircle2,
  FileText,
  Loader2,
  MessageSquare,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  ShieldX,
  Sparkles,
  TrendingUp,
  X,
} from 'lucide-react'
import { AppShell } from '@/components/layout/AppShell'
import { Button } from '@/components/ui/Button'
import { Reveal } from '@/components/motion/Reveal'
import { Skeleton } from '@/components/states/LoadingSkeleton'
import {
  useMarkAllRead,
  useMarkNotificationRead,
  useNotifications,
} from '@/hooks/useNotifications'
import { useTranslation } from '@/i18n/LanguageContext'
import { cn } from '@/lib/cn'
import type { Notification, NotificationEventType } from '@/types/notification'

// ── Constants ─────────────────────────────────────────────────────────────────

const CLAIM_EVENT_TYPES: NotificationEventType[] = [
  'RESTAURANT_CLAIM_APPROVED',
  'RESTAURANT_CLAIM_REJECTED',
]

// ── Icon + tone helpers ───────────────────────────────────────────────────────

function getEventIcon(type: NotificationEventType) {
  switch (type) {
    case 'RESTAURANT_CLAIM_APPROVED':  return ShieldCheck
    case 'RESTAURANT_CLAIM_REJECTED':  return ShieldX
    case 'REPORT_SUBMITTED':
    case 'REPORT_STATUS_CHANGED':      return FileText
    case 'AI_ANALYSIS_COMPLETED':      return Sparkles
    case 'COMPLAINT_SUBMITTED':
    case 'COMPLAINT_STATUS_CHANGED':   return MessageSquare
    case 'ESCALATION_CREATED':
    case 'ESCALATION_UPDATED':         return TrendingUp
    default:                           return Bell
  }
}

type Tone = 'success' | 'danger' | 'primary' | 'warning' | 'info' | 'neutral'

function getEventTone(type: NotificationEventType): Tone {
  switch (type) {
    case 'RESTAURANT_CLAIM_APPROVED':  return 'success'
    case 'RESTAURANT_CLAIM_REJECTED':  return 'danger'
    case 'AI_ANALYSIS_COMPLETED':      return 'primary'
    case 'ESCALATION_CREATED':
    case 'ESCALATION_UPDATED':         return 'warning'
    case 'REPORT_STATUS_CHANGED':
    case 'COMPLAINT_STATUS_CHANGED':   return 'info'
    default:                           return 'neutral'
  }
}

const TONE_STYLES: Record<Tone, { icon: string; badge: string; stripe: string; unreadBg: string }> = {
  success: {
    icon: 'bg-success-100 text-success-600',
    badge: 'bg-success-100 text-success-700 border-success-200',
    stripe: 'bg-success-500',
    unreadBg: 'bg-success-50/50 border-success-200',
  },
  danger: {
    icon: 'bg-danger-100 text-danger-600',
    badge: 'bg-danger-50 text-danger-700 border-danger-200',
    stripe: 'bg-danger-500',
    unreadBg: 'bg-danger-50/40 border-danger-200',
  },
  primary: {
    icon: 'bg-primary-100 text-primary-700',
    badge: 'bg-primary-50 text-primary-700 border-primary-200',
    stripe: 'bg-primary-500',
    unreadBg: 'bg-primary-50/60 border-primary-200',
  },
  warning: {
    icon: 'bg-warning-100 text-warning-700',
    badge: 'bg-warning-50 text-warning-700 border-warning-200',
    stripe: 'bg-warning-500',
    unreadBg: 'bg-warning-50/40 border-warning-200',
  },
  info: {
    icon: 'bg-info-100 text-info-600',
    badge: 'bg-info-50 text-info-700 border-info-200',
    stripe: 'bg-info-500',
    unreadBg: 'bg-info-50/40 border-info-200',
  },
  neutral: {
    icon: 'bg-neutral-100 text-neutral-600',
    badge: 'bg-neutral-50 text-neutral-700 border-neutral-200',
    stripe: 'bg-neutral-400',
    unreadBg: 'bg-neutral-50/80 border-neutral-200',
  },
}

// ── Relative-time helper ──────────────────────────────────────────────────────

function relativeTime(dateStr: string): string {
  const diff = Date.now() - new Date(dateStr).getTime()
  const secs = Math.floor(diff / 1000)
  const mins = Math.floor(secs / 60)
  const hrs  = Math.floor(mins / 60)
  const days = Math.floor(hrs  / 24)

  if (secs < 60)  return 'Just now'
  if (mins < 60)  return `${mins}m ago`
  if (hrs  < 24)  return `${hrs}h ago`
  if (days < 7)   return `${days}d ago`
  return new Date(dateStr).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })
}

// ── Animated Bell ─────────────────────────────────────────────────────────────

function AnimatedBell({ unreadCount }: { unreadCount: number }) {
  const prevCount = useRef(unreadCount)
  const [shake, setShake] = useState(false)

  useEffect(() => {
    if (unreadCount > 0 && unreadCount !== prevCount.current) {
      setShake(true)
      const id = setTimeout(() => setShake(false), 1800)
      prevCount.current = unreadCount
      return () => clearTimeout(id)
    }
    prevCount.current = unreadCount
  }, [unreadCount])

  return (
    <div className="relative inline-flex items-center justify-center">
      <div
        className={cn(
          'flex size-12 items-center justify-center rounded-2xl bg-primary-600 text-white shadow-md',
          shake && 'animate-bell',
        )}
        aria-hidden="true"
      >
        <Bell className="size-5" />
      </div>
      {unreadCount > 0 && (
        <span
          key={unreadCount}
          className="animate-badge-pop absolute -right-1.5 -top-1.5 flex min-w-[20px] items-center justify-center rounded-full bg-danger-500 px-1.5 py-0.5 text-[10px] font-bold leading-none text-white shadow-sm"
          aria-label={`${unreadCount} unread notifications`}
        >
          {unreadCount > 99 ? '99+' : unreadCount}
        </span>
      )}
    </div>
  )
}

// ── Summary stat cards ────────────────────────────────────────────────────────

interface StatCardProps {
  label: string
  value: number
  icon: React.ElementType
  iconClass: string
  valueClass?: string
}

function StatCard({ label, value, icon: Icon, iconClass, valueClass }: StatCardProps) {
  return (
    <div className="flex items-center gap-4 rounded-2xl border border-neutral-100 bg-white p-5 shadow-card">
      <div className={cn('flex size-11 shrink-0 items-center justify-center rounded-xl', iconClass)}>
        <Icon className="size-5" aria-hidden="true" />
      </div>
      <div>
        <p className="text-xs font-medium uppercase tracking-wider text-neutral-500">{label}</p>
        <p className={cn('mt-0.5 text-2xl font-bold leading-none', valueClass ?? 'text-neutral-900')}>
          {value}
        </p>
      </div>
    </div>
  )
}

// ── Notification skeleton ─────────────────────────────────────────────────────

function NotificationSkeleton() {
  return (
    <div className="flex items-start gap-4 rounded-2xl border border-neutral-100 bg-white p-4 shadow-card">
      <Skeleton className="size-10 shrink-0 rounded-xl" />
      <div className="flex-1 space-y-2">
        <Skeleton className="h-3.5 w-3/4" />
        <Skeleton className="h-3 w-1/2" />
        <Skeleton className="h-3 w-1/4" />
      </div>
    </div>
  )
}

// ── Success toast ─────────────────────────────────────────────────────────────

interface ToastProps {
  message: string
  onClose: () => void
}

function SuccessToast({ message, onClose }: ToastProps) {
  useEffect(() => {
    const id = setTimeout(onClose, 3000)
    return () => clearTimeout(id)
  }, [onClose])

  return (
    <div
      role="status"
      aria-live="polite"
      className="animate-slide-down pointer-events-auto flex items-center gap-3 rounded-xl border border-success-200 bg-success-50 px-4 py-3 shadow-popover"
    >
      <CheckCircle2 className="size-4 shrink-0 text-success-600" aria-hidden="true" />
      <p className="text-sm font-medium text-success-800">{message}</p>
      <button
        type="button"
        onClick={onClose}
        className="ml-auto flex size-5 items-center justify-center rounded text-success-600 hover:bg-success-100 transition-colors"
        aria-label="Dismiss"
      >
        <X className="size-3.5" />
      </button>
    </div>
  )
}

// ── Notification card ─────────────────────────────────────────────────────────

interface NotificationCardProps {
  notification: Notification
  onMarkRead: (id: number) => void
  isMarking: boolean
}

function NotificationCard({ notification, onMarkRead, isMarking }: NotificationCardProps) {
  const t        = useTranslation()
  const Icon     = getEventIcon(notification.event_type)
  const tone     = getEventTone(notification.event_type)
  const styles   = TONE_STYLES[tone]
  const eventKey = `notifications.event.${notification.event_type}` as const

  return (
    <article
      className={cn(
        'group relative flex items-start gap-4 rounded-2xl border p-4 transition-all duration-200',
        'hover:-translate-y-0.5 hover:shadow-card-hover',
        notification.is_read
          ? 'border-neutral-100 bg-white shadow-card'
          : cn('shadow-card', styles.unreadBg),
      )}
      aria-label={notification.message}
    >
      {/* Left accent stripe for unread */}
      {!notification.is_read && (
        <span
          className={cn(
            'absolute left-0 top-3 bottom-3 w-1 rounded-r-full',
            styles.stripe,
          )}
          aria-hidden="true"
        />
      )}

      {/* Icon */}
      <div
        className={cn(
          'mt-0.5 flex size-10 shrink-0 items-center justify-center rounded-xl transition-transform duration-200 group-hover:scale-105',
          styles.icon,
        )}
      >
        <Icon className="size-4.5" aria-hidden="true" />
      </div>

      {/* Body */}
      <div className="min-w-0 flex-1">
        {/* Event type badge */}
        <div className="mb-1.5 flex flex-wrap items-center gap-1.5">
          <span
            className={cn(
              'inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-semibold leading-none',
              styles.badge,
            )}
          >
            {t(eventKey)}
          </span>
          {!notification.is_read && (
            <span
              className="inline-flex size-2 rounded-full bg-primary-500"
              aria-label="Unread"
            />
          )}
        </div>

        {/* Message */}
        <p
          className={cn(
            'text-sm leading-relaxed',
            notification.is_read ? 'text-neutral-600' : 'font-medium text-neutral-900',
          )}
        >
          {notification.localized_message || notification.message}
        </p>

        {/* Footer */}
        <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
          <time
            dateTime={notification.created_at}
            className="text-xs text-neutral-400"
          >
            {relativeTime(notification.created_at)}
          </time>

          <div className="flex items-center gap-2">
            {notification.related_complaint && (
              <Link
                to={`/restaurant/complaints/${notification.related_complaint}`}
                className="inline-flex items-center gap-1 rounded-lg border border-neutral-200 bg-white px-2.5 py-1 text-xs font-medium text-primary-700 hover:border-primary-300 hover:bg-primary-50"
              >
                {t('ownerComplaints.viewDetails')}
              </Link>
            )}
            {!notification.is_read && (
              <button
                type="button"
                onClick={() => onMarkRead(notification.id)}
                disabled={isMarking}
                className={cn(
                  'inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-medium transition-all duration-150',
                  'border-neutral-200 bg-white text-neutral-600 hover:border-primary-300 hover:bg-primary-50 hover:text-primary-700',
                  'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary-500',
                  'disabled:cursor-not-allowed disabled:opacity-50',
                )}
                aria-label={`Mark notification as read`}
              >
                {isMarking
                  ? <Loader2 className="size-3 animate-spin" aria-hidden="true" />
                  : <BadgeCheck className="size-3" aria-hidden="true" />
                }
                {t('restaurantNotif.markRead')}
              </button>
            )}
          </div>
        </div>
      </div>
    </article>
  )
}

// ── Filter tab type ───────────────────────────────────────────────────────────

type FilterKey = 'all' | 'unread' | 'read' | 'claims' | 'other'

// ── Main page ─────────────────────────────────────────────────────────────────

export default function RestaurantNotifications() {
  const t = useTranslation()

  const [filter, setFilter]         = useState<FilterKey>('all')
  const [markingId, setMarkingId]   = useState<number | null>(null)
  const [toast, setToast]           = useState<string | null>(null)

  const { data, isLoading, isError, refetch } = useNotifications()
  const markOneMutation  = useMarkNotificationRead()
  const markAllMutation  = useMarkAllRead()

  const notifications = data ?? []
  const totalCount  = notifications.length
  const unreadCount = notifications.filter((n) => !n.is_read).length
  const readCount   = totalCount - unreadCount

  // ── Filtering ───────────────────────────────────────────────────────
  const displayed = (() => {
    switch (filter) {
      case 'unread':  return notifications.filter((n) => !n.is_read)
      case 'read':    return notifications.filter((n) =>  n.is_read)
      case 'claims':  return notifications.filter((n) => CLAIM_EVENT_TYPES.includes(n.event_type))
      case 'other':   return notifications.filter((n) => !CLAIM_EVENT_TYPES.includes(n.event_type))
      default:        return notifications
    }
  })()

  // ── Handlers ────────────────────────────────────────────────────────
  async function handleMarkRead(id: number) {
    setMarkingId(id)
    try {
      await markOneMutation.mutateAsync(id)
      setToast(t('restaurantNotif.markedRead'))
    } catch {
      // silent — the card stays unread; no incorrect success feedback
    } finally {
      setMarkingId(null)
    }
  }

  async function handleMarkAllRead() {
    try {
      await markAllMutation.mutateAsync()
      setToast(t('restaurantNotif.markedAllRead'))
    } catch {
      // silent
    }
  }

  // ── Filter tab definitions ───────────────────────────────────────────
  const tabs: { key: FilterKey; label: string; count: number }[] = [
    { key: 'all',    label: t('restaurantNotif.filterAll'),     count: totalCount  },
    { key: 'unread', label: t('restaurantNotif.filterUnread'),  count: unreadCount },
    { key: 'read',   label: t('restaurantNotif.filterRead'),    count: readCount   },
    { key: 'claims', label: t('restaurantNotif.filterClaims'),  count: notifications.filter((n) => CLAIM_EVENT_TYPES.includes(n.event_type)).length },
    { key: 'other',  label: t('restaurantNotif.filterOther'),   count: notifications.filter((n) => !CLAIM_EVENT_TYPES.includes(n.event_type)).length },
  ]

  // ── Empty-state messaging ────────────────────────────────────────────
  const isFiltered  = filter !== 'all'
  const emptyTitle  = isFiltered ? t('restaurantNotif.emptyFilterTitle') : t('restaurantNotif.emptyTitle')
  const emptyDesc   = isFiltered ? t('restaurantNotif.emptyFilterDesc')  : t('restaurantNotif.emptyDesc')

  return (
    <AppShell title={t('restaurantNotif.title')}>

      {/* ── Toast ── */}
      <div
        aria-live="polite"
        className="pointer-events-none fixed bottom-6 right-6 z-50 flex flex-col items-end gap-2"
      >
        {toast && (
          <SuccessToast message={toast} onClose={() => setToast(null)} />
        )}
      </div>

      {/* ── Page header ── */}
      <Reveal variant="fade" className="mb-8">
        <div className="flex flex-col gap-5 sm:flex-row sm:items-start sm:justify-between">
          <div className="flex items-start gap-4">
            <AnimatedBell unreadCount={unreadCount} />
            <div>
              <h2 className="text-2xl font-semibold text-neutral-900">
                {t('restaurantNotif.heading')}
              </h2>
              <p className="mt-1 text-sm text-neutral-500">
                {t('restaurantNotif.subtitle')}
              </p>
            </div>
          </div>

          {unreadCount > 0 && (
            <Button
              variant="outline"
              size="sm"
              isLoading={markAllMutation.isPending}
              onClick={handleMarkAllRead}
              className="shrink-0 self-start sm:self-auto"
            >
              <CheckCheck className="size-4" aria-hidden="true" />
              {t('restaurantNotif.markAllRead')}
            </Button>
          )}
        </div>
      </Reveal>

      {/* ── Summary stat cards ── */}
      {!isLoading && !isError && (
        <Reveal variant="fade-up" className="mb-8">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <StatCard
              label={t('restaurantNotif.statTotal')}
              value={totalCount}
              icon={Bell}
              iconClass="bg-neutral-100 text-neutral-600"
            />
            <StatCard
              label={t('restaurantNotif.statUnread')}
              value={unreadCount}
              icon={Bell}
              iconClass="bg-primary-100 text-primary-700"
              valueClass={unreadCount > 0 ? 'text-primary-700' : 'text-neutral-900'}
            />
            <StatCard
              label={t('restaurantNotif.statRead')}
              value={readCount}
              icon={CheckCircle2}
              iconClass="bg-success-100 text-success-600"
            />
          </div>
        </Reveal>
      )}

      {/* Loading state for stat cards */}
      {isLoading && (
        <div className="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <div key={i} className="flex items-center gap-4 rounded-2xl border border-neutral-100 bg-white p-5 shadow-card">
              <Skeleton className="size-11 rounded-xl" />
              <div className="flex-1 space-y-2">
                <Skeleton className="h-3 w-1/2" />
                <Skeleton className="h-6 w-1/4" />
              </div>
            </div>
          ))}
        </div>
      )}

      {/* ── Filter tabs ── */}
      <Reveal variant="fade" className="mb-6">
        <div
          role="tablist"
          aria-label="Filter notifications"
          className="flex gap-1 overflow-x-auto rounded-xl border border-neutral-200 bg-white p-1 shadow-sm scrollbar-none w-fit"
        >
          {tabs.map((tab) => (
            <button
              key={tab.key}
              role="tab"
              type="button"
              aria-selected={filter === tab.key}
              onClick={() => setFilter(tab.key)}
              className={cn(
                'flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-lg px-3.5 py-2 text-sm font-medium transition-all duration-200',
                filter === tab.key
                  ? 'bg-primary-600 text-white shadow-sm'
                  : 'text-neutral-600 hover:bg-neutral-50 hover:text-neutral-900',
              )}
            >
              {tab.label}
              {tab.count > 0 && (
                <span
                  className={cn(
                    'flex min-w-[18px] items-center justify-center rounded-full px-1.5 text-[10px] font-bold leading-5',
                    filter === tab.key
                      ? 'bg-white/20 text-white'
                      : 'bg-neutral-100 text-neutral-600',
                  )}
                >
                  {tab.count}
                </span>
              )}
            </button>
          ))}
        </div>
      </Reveal>

      {/* ── Loading skeletons ── */}
      {isLoading && (
        <div className="space-y-3">
          {Array.from({ length: 5 }).map((_, i) => (
            <NotificationSkeleton key={i} />
          ))}
        </div>
      )}

      {/* ── Error state ── */}
      {isError && !isLoading && (
        <Reveal variant="fade">
          <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-danger-200 bg-danger-50/40 px-8 py-16 text-center">
            <div className="mb-4 flex size-14 items-center justify-center rounded-full bg-danger-100">
              <ShieldAlert className="size-7 text-danger-600" aria-hidden="true" />
            </div>
            <h3 className="text-lg font-semibold text-neutral-900">
              {t('restaurantNotif.loadError')}
            </h3>
            <p className="mt-2 max-w-sm text-sm text-neutral-500">
              Please check your connection and try again.
            </p>
            <Button
              variant="outline"
              size="sm"
              className="mt-6"
              onClick={() => refetch()}
            >
              <RefreshCw className="size-4" aria-hidden="true" />
              Try again
            </Button>
          </div>
        </Reveal>
      )}

      {/* ── Empty state ── */}
      {!isLoading && !isError && displayed.length === 0 && (
        <Reveal variant="fade">
          <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-neutral-300 bg-gradient-to-br from-neutral-50 to-white px-8 py-16 text-center">
            <div className="mb-5 flex size-16 items-center justify-center rounded-full bg-primary-50">
              <BellOff className="size-7 text-primary-400" aria-hidden="true" />
            </div>
            <h3 className="text-lg font-semibold text-neutral-900">{emptyTitle}</h3>
            {emptyDesc && (
              <p className="mt-2 max-w-md text-sm text-neutral-500 leading-relaxed">{emptyDesc}</p>
            )}
            {isFiltered && (
              <button
                type="button"
                onClick={() => setFilter('all')}
                className="mt-5 inline-flex items-center gap-1.5 rounded-lg border border-neutral-300 px-4 py-2 text-sm font-medium text-neutral-700 hover:bg-neutral-50 transition-colors"
              >
                Show all notifications
              </button>
            )}
            <div className="mt-8 flex items-center justify-center gap-6 text-xs text-neutral-400">
              <span className="flex items-center gap-1.5">
                <Building2 className="size-3.5" aria-hidden="true" />
                Claim a restaurant to get started
              </span>
            </div>
          </div>
        </Reveal>
      )}

      {/* ── Notification cards ── */}
      {!isLoading && !isError && displayed.length > 0 && (
        <div className="space-y-3" role="list" aria-label="Notifications">
          {displayed.map((n, i) => (
            <Reveal key={n.id} delay={Math.min(i * 50, 400)}>
              <div role="listitem">
                <NotificationCard
                  notification={n}
                  onMarkRead={handleMarkRead}
                  isMarking={markingId === n.id}
                />
              </div>
            </Reveal>
          ))}
        </div>
      )}

    </AppShell>
  )
}
