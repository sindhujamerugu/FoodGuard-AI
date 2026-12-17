import { Link, useParams } from 'react-router-dom'
import {
  ArrowLeft,
  Building2,
  Calendar,
  CheckCircle2,
  FileText,
  Info,
  ShieldCheck,
  Tag,
  UtensilsCrossed,
  XCircle,
} from 'lucide-react'
import { AppShell } from '@/components/layout/AppShell'
import { StatusBadge } from '@/components/badges/StatusBadge'
import { PriorityBadge } from '@/components/badges/PriorityBadge'
import { ComplaintTimeline } from '@/components/complaints/ComplaintTimeline'
import { RestaurantRatingSummary } from '@/components/restaurants/RestaurantRatingSummary'
import { RestaurantResponsesSection } from '@/components/complaints/RestaurantResponsesSection'
import { ErrorState } from '@/components/states/ErrorState'
import { Skeleton } from '@/components/states/LoadingSkeleton'
import { useComplaint } from '@/hooks/useComplaints'
import { useTranslation } from '@/i18n'
import { formatDate, formatDateTime } from '@/lib/format'
import { COMPLAINT_CATEGORY_KEYS } from '@/types/complaint'

export default function RestaurantComplaintDetail() {
  const { id } = useParams<{ id: string }>()
  const complaintId = Number(id)
  const t = useTranslation()
  const { language } = t

  const { data: complaint, isLoading, isError, refetch } = useComplaint(complaintId)

  const categoryLabel = complaint
    ? t(COMPLAINT_CATEGORY_KEYS[complaint.category] ?? 'category.other')
    : ''

  return (
    <AppShell title={complaint ? `#${complaint.id} · ${complaint.title}` : t('nav.complaints')}>
      <div className="space-y-6">
        <Link
          to="/restaurant"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-neutral-500 transition-colors hover:text-primary-700"
        >
          <ArrowLeft className="size-4" aria-hidden="true" />
          {t('restaurant.complaints.backToDashboard')}
        </Link>

        {isLoading && (
          <div className="space-y-4">
            <Skeleton className="h-40 w-full rounded-2xl" />
            <Skeleton className="h-56 w-full rounded-2xl" />
          </div>
        )}

        {isError && (
          <ErrorState message={t('restaurant.complaints.loadError')} onRetry={() => refetch()} />
        )}

        {complaint && (
          <div className="space-y-5">
            <div className="flex items-start gap-2.5 rounded-xl border border-primary-100 bg-primary-50/70 px-4 py-3 text-xs text-primary-800">
              <ShieldCheck className="mt-0.5 size-4 shrink-0 text-primary-600" aria-hidden="true" />
              <span>{t('restaurant.complaints.privacyNotice')}</span>
            </div>

            <div className="rounded-2xl border border-neutral-100 bg-white p-6 shadow-sm">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-xs text-neutral-400">#{complaint.id}</span>
                <StatusBadge status={complaint.status} />
                <PriorityBadge priority={complaint.priority} />
              </div>
              <h1 className="mt-2 text-xl font-bold text-neutral-900">{complaint.title}</h1>

              <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <div className="flex items-start gap-2.5">
                  <Building2 className="mt-0.5 size-4 text-neutral-400" aria-hidden="true" />
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-neutral-400">
                      {t('complaints.detail.restaurant')}
                    </p>
                    <p className="text-sm text-neutral-800">
                      {complaint.restaurant.name}
                      {complaint.restaurant.city ? ` · ${complaint.restaurant.city}` : ''}
                    </p>
                  </div>
                </div>
                <div className="flex items-start gap-2.5">
                  <UtensilsCrossed className="mt-0.5 size-4 text-neutral-400" aria-hidden="true" />
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-neutral-400">
                      {t('complaints.detail.foodItem')}
                    </p>
                    <p className="text-sm text-neutral-800">{complaint.food_report.title}</p>
                  </div>
                </div>
                <div className="flex items-start gap-2.5">
                  <Tag className="mt-0.5 size-4 text-neutral-400" aria-hidden="true" />
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-neutral-400">
                      {t('complaints.detail.category')}
                    </p>
                    <p className="text-sm text-neutral-800">{categoryLabel}</p>
                  </div>
                </div>
                <div className="flex items-start gap-2.5">
                  <Calendar className="mt-0.5 size-4 text-neutral-400" aria-hidden="true" />
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-neutral-400">
                      {t('complaints.detail.filedOn')}
                    </p>
                    <p className="text-sm text-neutral-800">
                      {formatDate(complaint.submitted_at, language)}
                    </p>
                  </div>
                </div>
                <div className="flex items-start gap-2.5">
                  <Calendar className="mt-0.5 size-4 text-neutral-400" aria-hidden="true" />
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wide text-neutral-400">
                      {t('complaints.detail.lastUpdated')}
                    </p>
                    <p className="text-sm text-neutral-800">
                      {formatDateTime(complaint.updated_at, language)}
                    </p>
                  </div>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-5 lg:grid-cols-[1fr_280px]">
              <div className="space-y-5">
                <RestaurantRatingSummary restaurantId={complaint.restaurant.id} />
                <div className="rounded-2xl border border-neutral-100 bg-white p-5 shadow-sm">
                  <div className="mb-3 flex items-center gap-2 border-b border-neutral-50 pb-3">
                    <FileText className="size-4 text-primary-600" aria-hidden="true" />
                    <h3 className="text-sm font-semibold text-neutral-900">
                      {t('complaints.detail.descriptionSection')}
                    </h3>
                  </div>
                  <p className="whitespace-pre-wrap text-sm leading-relaxed text-neutral-700">
                    {complaint.description}
                  </p>
                </div>

                {complaint.resolution_notes && (
                  <div className="rounded-2xl border border-success-200 bg-success-50 p-5">
                    <div className="mb-2 flex items-center gap-2">
                      <CheckCircle2 className="size-4 text-success-600" aria-hidden="true" />
                      <h3 className="text-sm font-semibold text-success-800">
                        {t('complaints.detail.resolutionSection')}
                      </h3>
                    </div>
                    <p className="whitespace-pre-wrap text-sm leading-relaxed text-success-700">
                      {complaint.resolution_notes}
                    </p>
                  </div>
                )}

                {complaint.status === 'REJECTED' && complaint.rejection_reason && (
                  <div className="rounded-2xl border border-danger-200 bg-danger-50 p-5">
                    <div className="mb-2 flex items-center gap-2">
                      <XCircle className="size-4 text-danger-600" aria-hidden="true" />
                      <h3 className="text-sm font-semibold text-danger-800">
                        {t('status.rejected')}
                      </h3>
                    </div>
                    <p className="whitespace-pre-wrap text-sm leading-relaxed text-danger-700">
                      {complaint.rejection_reason}
                    </p>
                  </div>
                )}

                <RestaurantResponsesSection
                  complaintId={complaint.id}
                  complaintStatus={complaint.status}
                  responses={complaint.responses ?? []}
                  canRespond
                />
              </div>

              <div className="rounded-2xl border border-neutral-100 bg-white p-5 shadow-sm lg:sticky lg:top-20 lg:self-start">
                <div className="mb-4 flex items-center gap-2 border-b border-neutral-50 pb-3">
                  <Info className="size-4 text-primary-600" aria-hidden="true" />
                  <h3 className="text-sm font-semibold text-neutral-900">
                    {t('complaints.detail.timelineSection')}
                  </h3>
                </div>
                <ComplaintTimeline complaint={complaint} />
              </div>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  )
}
