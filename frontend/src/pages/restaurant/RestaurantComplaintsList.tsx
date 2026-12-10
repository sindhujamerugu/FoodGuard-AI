/**
 * RestaurantComplaintsList
 * Restaurant Owner's view of all complaints filed against their restaurants.
 * Route: /restaurant/complaints
 */
import { useState, useMemo } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  MessageSquare,
  Search,
  Tag,
  XCircle,
} from 'lucide-react'
import { AppShell } from '@/components/layout/AppShell'
import { StatusBadge } from '@/components/badges/StatusBadge'
import { Reveal } from '@/components/motion/Reveal'
import { EmptyState } from '@/components/states/EmptyState'
import { ErrorState } from '@/components/states/ErrorState'
import { ListSkeleton } from '@/components/states/LoadingSkeleton'
import { useOwnerComplaints } from '@/hooks/useOwnerComplaints'
import { useTranslation } from '@/i18n/LanguageContext'
import { cn } from '@/lib/cn'
import { formatDate } from '@/lib/format'
import type { ComplaintStatus } from '@/types/complaint'
import type { OwnerComplaint } from '@/types/ownerComplaint'
import { COMPLAINT_CATEGORY_LABELS } from '@/types/complaint'

// ── Stat card ─────────────────────────────────────────────────────────────────

function StatCard({
  label, value, icon: Icon, iconCls, valueCls,
}: {
  label: string; value: number; icon: React.ElementType
  iconCls: string; valueCls?: string
}) {
  return (
    <div className="flex items-center gap-4 rounded-2xl border border-neutral-100 bg-white p-5 shadow-card">
      <div className={cn('flex size-11 shrink-0 items-center justify-center rounded-xl', iconCls)}>
        <Icon className="size-5" aria-hidden="true" />
      </div>
      <div>
        <p className="text-xs font-medium uppercase tracking-wider text-neutral-500">{label}</p>
        <p className={cn('mt-0.5 text-2xl font-bold leading-none', valueCls ?? 'text-neutral-900')}>
          {value}
        </p>
      </div>
    </div>
  )
}

// ── Complaint row card ─────────────────────────────────────────────────────────

function ComplaintCard({ complaint }: { complaint: OwnerComplaint }) {
  const t = useTranslation()
  const catLabel = COMPLAINT_CATEGORY_LABELS[complaint.category as keyof typeof COMPLAINT_CATEGORY_LABELS] ?? complaint.category

  return (
    <article className="group flex flex-col gap-3 rounded-2xl border border-neutral-100 bg-white p-5 shadow-card transition-all duration-200 hover:-translate-y-0.5 hover:shadow-card-hover sm:flex-row sm:items-start sm:justify-between">
      <div className="min-w-0 flex-1">
        {/* Ref + badges */}
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <span className="font-mono text-xs font-semibold text-neutral-400">
            #{complaint.id}
          </span>
          <StatusBadge status={complaint.status} />
          <span className="inline-flex items-center gap-1 rounded-full bg-neutral-100 px-2 py-0.5 text-[11px] font-medium text-neutral-600">
            <Tag className="size-3" aria-hidden="true" />
            {catLabel}
          </span>
          {complaint.owner_response && (
            <span className="inline-flex items-center gap-1 rounded-full bg-success-100 px-2 py-0.5 text-[11px] font-medium text-success-700">
              <CheckCircle2 className="size-3" aria-hidden="true" />
              Responded
            </span>
          )}
        </div>

        {/* Title */}
        <h3 className="text-sm font-semibold text-neutral-900 group-hover:text-primary-700 transition-colors">
          {complaint.title}
        </h3>

        {/* Description excerpt */}
        <p className="mt-1 line-clamp-2 text-xs text-neutral-500">{complaint.description}</p>

        {/* Meta row */}
        <div className="mt-2.5 flex flex-wrap items-center gap-3 text-xs text-neutral-400">
          <span className="flex items-center gap-1">
            <Clock className="size-3" aria-hidden="true" />
            {formatDate(complaint.submitted_at)}
          </span>
          <span className="flex items-center gap-1">
            <MessageSquare className="size-3" aria-hidden="true" />
            {complaint.food_report.title}
          </span>
        </div>
      </div>

      {/* Action */}
      <Link
        to={`/restaurant/complaints/${complaint.id}`}
        className="mt-3 inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-neutral-200 bg-white px-3 py-1.5 text-xs font-medium text-neutral-700 transition-all duration-150 hover:border-primary-300 hover:bg-primary-50 hover:text-primary-700 sm:mt-0"
      >
        {t('ownerComplaints.viewDetails')}
      </Link>
    </article>
  )
}

// ── Filter tab type ───────────────────────────────────────────────────────────

type FilterKey = 'all' | ComplaintStatus

// ── Main page ─────────────────────────────────────────────────────────────────

export default function RestaurantComplaintsList() {
  const t = useTranslation()
  const [filter, setFilter] = useState<FilterKey>('all')
  const [search, setSearch]  = useState('')

  const { data, isLoading, isError, refetch } = useOwnerComplaints()
  const complaints = data ?? []

  // Counts
  const counts = useMemo(() => ({
    total:       complaints.length,
    SUBMITTED:   complaints.filter((c) => c.status === 'SUBMITTED').length,
    UNDER_REVIEW: complaints.filter((c) => c.status === 'UNDER_REVIEW').length,
    RESOLVED:    complaints.filter((c) => c.status === 'RESOLVED').length,
    CLOSED:      complaints.filter((c) => c.status === 'CLOSED').length,
  }), [complaints])

  // Client-side filter + search on top of the full list
  const displayed = useMemo(() => {
    let list = filter === 'all' ? complaints : complaints.filter((c) => c.status === filter)
    if (search.trim()) {
      const q = search.toLowerCase()
      list = list.filter(
        (c) =>
          c.title.toLowerCase().includes(q) ||
          c.description.toLowerCase().includes(q) ||
          String(c.id).includes(q) ||
          c.category.toLowerCase().includes(q),
      )
    }
    return list
  }, [complaints, filter, search])

  const tabs: { key: FilterKey; label: string; count: number }[] = [
    { key: 'all',          label: t('ownerComplaints.filterAll'),         count: counts.total },
    { key: 'SUBMITTED',    label: t('ownerComplaints.filterSubmitted'),   count: counts.SUBMITTED },
    { key: 'UNDER_REVIEW', label: t('ownerComplaints.filterUnderReview'), count: counts.UNDER_REVIEW },
    { key: 'RESOLVED',     label: t('ownerComplaints.filterResolved'),    count: counts.RESOLVED },
    { key: 'CLOSED',       label: t('ownerComplaints.filterClosed'),      count: counts.CLOSED },
  ]

  const isFiltered = filter !== 'all' || search.trim() !== ''

  return (
    <AppShell title={t('ownerComplaints.title')}>
      {/* Header */}
      <Reveal variant="fade" className="mb-8">
        <div className="flex items-center gap-3">
          <div className="flex size-12 items-center justify-center rounded-2xl bg-warning-100">
            <AlertCircle className="size-5 text-warning-700" aria-hidden="true" />
          </div>
          <div>
            <h2 className="text-2xl font-semibold text-neutral-900">{t('ownerComplaints.heading')}</h2>
            <p className="mt-0.5 text-sm text-neutral-500">{t('ownerComplaints.subtitle')}</p>
          </div>
        </div>
      </Reveal>

      {/* Stat cards */}
      {!isLoading && !isError && (
        <Reveal variant="fade-up" className="mb-8">
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
            <StatCard label={t('ownerComplaints.statTotal')}      value={counts.total}        icon={MessageSquare}  iconCls="bg-neutral-100 text-neutral-600" />
            <StatCard label={t('ownerComplaints.statSubmitted')}  value={counts.SUBMITTED}    icon={Clock}          iconCls="bg-info-100 text-info-600"       valueCls={counts.SUBMITTED > 0 ? 'text-info-600' : undefined} />
            <StatCard label={t('ownerComplaints.statUnderReview')} value={counts.UNDER_REVIEW} icon={AlertCircle}   iconCls="bg-warning-100 text-warning-700"  valueCls={counts.UNDER_REVIEW > 0 ? 'text-warning-700' : undefined} />
            <StatCard label={t('ownerComplaints.statResolved')}   value={counts.RESOLVED}     icon={CheckCircle2}   iconCls="bg-success-100 text-success-600"  valueCls={counts.RESOLVED > 0 ? 'text-success-600' : undefined} />
            <StatCard label={t('ownerComplaints.statClosed')}     value={counts.CLOSED}       icon={XCircle}        iconCls="bg-neutral-100 text-neutral-500" />
          </div>
        </Reveal>
      )}

      {/* Loading stat skeletons */}
      {isLoading && (
        <div className="mb-8 grid grid-cols-2 gap-4 sm:grid-cols-5">
          {Array.from({ length: 5 }).map((_, i) => (
            <div key={i} className="h-20 rounded-2xl border border-neutral-100 bg-white animate-skeleton" />
          ))}
        </div>
      )}

      {/* Filter tabs + search */}
      <Reveal variant="fade" className="mb-6">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          {/* Tabs */}
          <div
            role="tablist"
            className="flex gap-1 overflow-x-auto rounded-xl border border-neutral-200 bg-white p-1 shadow-sm w-fit scrollbar-none"
          >
            {tabs.map((tab) => (
              <button
                key={tab.key}
                role="tab"
                type="button"
                aria-selected={filter === tab.key}
                onClick={() => setFilter(tab.key)}
                className={cn(
                  'flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-lg px-3 py-1.5 text-sm font-medium transition-all duration-200',
                  filter === tab.key
                    ? 'bg-primary-600 text-white shadow-sm'
                    : 'text-neutral-600 hover:bg-neutral-50',
                )}
              >
                {tab.label}
                {tab.count > 0 && (
                  <span className={cn(
                    'flex min-w-[18px] items-center justify-center rounded-full px-1.5 text-[10px] font-bold leading-5',
                    filter === tab.key ? 'bg-white/20 text-white' : 'bg-neutral-100 text-neutral-600',
                  )}>
                    {tab.count}
                  </span>
                )}
              </button>
            ))}
          </div>

          {/* Search */}
          <div className="relative max-w-xs w-full">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-neutral-400" aria-hidden="true" />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={t('ownerComplaints.search')}
              className="h-10 w-full rounded-lg border border-neutral-300 bg-white pl-9 pr-3 text-sm placeholder:text-neutral-400 focus:border-primary-500 focus:outline-none focus:ring-2 focus:ring-primary-500/20"
            />
          </div>
        </div>
      </Reveal>

      {/* States */}
      {isLoading && <ListSkeleton items={4} />}

      {isError && !isLoading && (
        <ErrorState message={t('ownerComplaints.loadError')} onRetry={() => refetch()} />
      )}

      {!isLoading && !isError && displayed.length === 0 && (
        <EmptyState
          icon={<MessageSquare className="size-6" aria-hidden="true" />}
          title={isFiltered ? t('ownerComplaints.emptyFilterTitle') : t('ownerComplaints.emptyTitle')}
          description={isFiltered ? t('ownerComplaints.emptyFilterDesc') : t('ownerComplaints.emptyDesc')}
          action={
            isFiltered ? (
              <button
                type="button"
                onClick={() => { setFilter('all'); setSearch('') }}
                className="rounded-lg border border-neutral-300 px-4 py-2 text-sm font-medium text-neutral-700 hover:bg-neutral-50 transition-colors"
              >
                Clear filters
              </button>
            ) : undefined
          }
        />
      )}

      {!isLoading && !isError && displayed.length > 0 && (
        <div className="space-y-3" role="list">
          {displayed.map((c, i) => (
            <Reveal key={c.id} delay={Math.min(i * 50, 300)}>
              <div role="listitem">
                <ComplaintCard complaint={c} />
              </div>
            </Reveal>
          ))}
        </div>
      )}
    </AppShell>
  )
}
