import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, CheckCircle2, Clock, FileText, ImageOff, Lock, MessageSquare, User } from 'lucide-react'
import { AppShell } from '@/components/layout/AppShell'
import { StatusBadge } from '@/components/badges/StatusBadge'
import { Button } from '@/components/ui/Button'
import { Textarea } from '@/components/ui/Textarea'
import { ErrorState } from '@/components/states/ErrorState'
import { Skeleton } from '@/components/states/LoadingSkeleton'
import {
  useOwnerComplaint,
  useSubmitComplaintResponse,
  useUpdateComplaintResponse,
} from '@/hooks/useOwnerComplaints'
import { useLanguage, useTranslation } from '@/i18n/LanguageContext'
import { formatDateTime } from '@/lib/format'
import { COMPLAINT_CATEGORY_LABELS } from '@/types/complaint'
import { toApiError } from '@/types/errors'

export default function RestaurantComplaintDetail() {
  const { id } = useParams<{ id: string }>()
  const complaintId = Number(id)

  const t = useTranslation()
  const { language } = useLanguage()

  const { data: complaint, isLoading, isError, refetch } = useOwnerComplaint(complaintId)
  const submitResponse = useSubmitComplaintResponse(complaintId)
  const updateResponse = useUpdateComplaintResponse(complaintId)

  const [syncedId, setSyncedId] = useState<number | null>(null)
  const [responseText, setResponseText] = useState('')
  const [formError, setFormError] = useState<string | null>(null)
  const [formSuccess, setFormSuccess] = useState<string | null>(null)

  if (complaint && complaint.id !== syncedId) {
    setSyncedId(complaint.id)
    setResponseText(complaint.owner_response?.response_text ?? '')
  }

  if (isLoading) {
    return (
      <AppShell title={t('ownerComplaints.detail.title')}>
        <div className="space-y-6">
          <Skeleton className="h-28 w-full rounded-2xl" />
          <Skeleton className="h-72 w-full rounded-2xl" />
        </div>
      </AppShell>
    )
  }

  if (isError || !complaint) {
    return (
      <AppShell title={t('ownerComplaints.detail.title')}>
        <ErrorState message={t('ownerComplaints.detail.loadError')} onRetry={() => refetch()} />
      </AppShell>
    )
  }

  const isClosed = complaint.status === 'CLOSED'
  const hasResponse = complaint.owner_response !== null
  const isSubmitting = submitResponse.isPending || updateResponse.isPending

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setFormError(null)
    setFormSuccess(null)
    const trimmed = responseText.trim()
    if (!trimmed) {
      setFormError('Response text cannot be empty.')
      return
    }
    try {
      if (hasResponse) {
        await updateResponse.mutateAsync({ response_text: trimmed })
        setFormSuccess(t('ownerComplaints.detail.responseUpdateSuccess'))
      } else {
        await submitResponse.mutateAsync({ response_text: trimmed })
        setFormSuccess(t('ownerComplaints.detail.responseSubmitSuccess'))
      }
    } catch (err) {
      setFormError(toApiError(err).message)
    }
  }

  return (
    <AppShell title={`${t('ownerComplaints.detail.title')} #${complaint.id}`}>
      <div className="mb-4">
        <Link
          to="/restaurant/complaints"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-neutral-600 hover:text-primary-700 transition-colors"
        >
          <ArrowLeft className="size-3.5" aria-hidden="true" />
          {t('ownerComplaints.detail.backToList')}
        </Link>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-7">
          <section className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-card space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-neutral-100 pb-3">
              <div className="flex items-center gap-2">
                <MessageSquare className="size-4 text-primary-700" aria-hidden="true" />
                <h2 className="text-sm font-bold uppercase tracking-wider text-neutral-900">
                  {t('ownerComplaints.detail.complaintInfo')}
                </h2>
              </div>
              <StatusBadge status={complaint.status} />
            </div>

            <h1 className="text-xl font-bold text-neutral-900">{complaint.title}</h1>
            <p className="whitespace-pre-wrap rounded-xl border border-neutral-100 bg-neutral-25 p-4 text-sm text-neutral-800">
              {complaint.description}
            </p>

            <dl className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-2">
              <div className="flex items-center gap-1.5 text-neutral-600">
                <User className="size-3.5 text-neutral-400" aria-hidden="true" />
                <span>{t('ownerComplaints.detail.filedBy')}:</span>
                <strong className="text-neutral-900">{complaint.customer_first_name}</strong>
              </div>
              <div className="text-neutral-600">
                <span>{t('ownerComplaints.detail.category')}: </span>
                <strong className="text-neutral-900">
                  {COMPLAINT_CATEGORY_LABELS[complaint.category as keyof typeof COMPLAINT_CATEGORY_LABELS] ?? complaint.category}
                </strong>
              </div>
              <div className="flex items-center gap-1.5 text-neutral-600">
                <Clock className="size-3.5 text-neutral-400" aria-hidden="true" />
                <span>{t('ownerComplaints.detail.submittedOn')}:</span>
                <strong className="text-neutral-900">{formatDateTime(complaint.submitted_at, language)}</strong>
              </div>
              {complaint.resolved_at && (
                <div className="flex items-center gap-1.5 text-neutral-600">
                  <CheckCircle2 className="size-3.5 text-success-600" aria-hidden="true" />
                  <span>{t('ownerComplaints.detail.resolvedOn')}:</span>
                  <strong className="text-neutral-900">{formatDateTime(complaint.resolved_at, language)}</strong>
                </div>
              )}
            </dl>
          </section>

          <section className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-card space-y-4">
            <div className="flex items-center gap-2 border-b border-neutral-100 pb-3">
              <FileText className="size-4 text-primary-700" aria-hidden="true" />
              <h2 className="text-sm font-bold uppercase tracking-wider text-neutral-900">
                {t('ownerComplaints.detail.linkedReport')}
              </h2>
            </div>

            <div className="text-xs space-y-1">
              <p>
                <span className="text-neutral-500">{t('ownerComplaints.detail.reportTitle')}: </span>
                <strong className="text-neutral-900">{complaint.food_report.title}</strong>
              </p>
              <p>
                <span className="text-neutral-500">{t('ownerComplaints.detail.reportStatus')}: </span>
                <strong className="text-neutral-900">{complaint.food_report.status}</strong>
              </p>
            </div>

            <div className="flex aspect-video items-center justify-center overflow-hidden rounded-xl border border-neutral-200 bg-neutral-100">
              {complaint.food_report.image ? (
                <img
                  src={complaint.food_report.image}
                  alt={t('ownerComplaints.detail.evidencePhoto')}
                  className="size-full object-cover"
                />
              ) : (
                <div className="flex flex-col items-center gap-1.5 text-neutral-400">
                  <ImageOff className="size-6" aria-hidden="true" />
                  <span className="text-xs">{t('ownerComplaints.detail.noPhoto')}</span>
                </div>
              )}
            </div>
          </section>
        </div>

        <div className="lg:col-span-5">
          <section className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-card space-y-4">
            <h2 className="border-b border-neutral-100 pb-3 text-sm font-bold uppercase tracking-wider text-neutral-900">
              {t('ownerComplaints.detail.yourResponse')}
            </h2>

            {isClosed ? (
              <div className="flex items-start gap-2 rounded-xl border border-neutral-200 bg-neutral-50 p-3 text-xs text-neutral-600">
                <Lock className="mt-0.5 size-4 shrink-0 text-neutral-500" aria-hidden="true" />
                <div>
                  <p>{t('ownerComplaints.detail.closedNotice')}</p>
                  {hasResponse && (
                    <p className="mt-2 whitespace-pre-wrap text-sm text-neutral-800">
                      {complaint.owner_response?.response_text}
                    </p>
                  )}
                </div>
              </div>
            ) : (
              <form onSubmit={(e) => void handleSubmit(e)} className="space-y-3">
                <Textarea
                  label={t('ownerComplaints.detail.yourResponse')}
                  placeholder={t('ownerComplaints.detail.responsePlaceholder')}
                  hint={t('ownerComplaints.detail.responseHint')}
                  value={responseText}
                  onChange={(e) => setResponseText(e.target.value)}
                  rows={5}
                  maxLength={2000}
                />

                {formError && (
                  <p role="alert" className="rounded-lg border border-danger-200 bg-danger-50 p-2.5 text-xs text-danger-700">
                    {formError}
                  </p>
                )}
                {formSuccess && (
                  <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-2.5 text-xs text-emerald-800">
                    {formSuccess}
                  </p>
                )}

                <Button type="submit" disabled={isSubmitting}>
                  {hasResponse
                    ? t('ownerComplaints.detail.updateResponse')
                    : t('ownerComplaints.detail.submitResponse')}
                </Button>
              </form>
            )}
          </section>
        </div>
      </div>
    </AppShell>
  )
}

