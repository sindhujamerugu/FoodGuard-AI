import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Star } from 'lucide-react'
import { AppShell } from '@/components/layout/AppShell'
import { EmptyState } from '@/components/states/EmptyState'
import { ErrorState } from '@/components/states/ErrorState'
import { ListSkeleton } from '@/components/states/LoadingSkeleton'
import { Button } from '@/components/ui/Button'
import { useFeedback, useModerateFeedback } from '@/hooks/useFeedback'
import { useTranslation, type TranslationKey } from '@/i18n'
import { cn } from '@/lib/cn'
import { toApiError } from '@/types/errors'
import type { Feedback, ModerationStatus } from '@/types/feedback'

type FeedbackFilter = 'ALL' | ModerationStatus

const FILTER_KEYS: Record<FeedbackFilter, TranslationKey> = {
  ALL: 'reviewer.feedback.filterAll',
  PENDING: 'reviewer.feedback.filterPending',
  APPROVED: 'reviewer.feedback.filterApproved',
  REJECTED: 'reviewer.feedback.filterRejected',
}

function FeedbackCard({
  item,
  note,
  busy,
  onNoteChange,
  onModerate,
}: {
  item: Feedback
  note: string
  busy: boolean
  onNoteChange: (value: string) => void
  onModerate: (status: 'APPROVED' | 'REJECTED') => void
}) {
  const { t } = useTranslation()
  const customerName = [item.customer.first_name, item.customer.last_name].filter(Boolean).join(' ')

  return (
    <article className="rounded-2xl border border-neutral-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <Link
            to={`/reviewer/complaints/${item.complaint.id}`}
            className="text-sm font-semibold text-primary-700 hover:text-primary-900"
          >
            {t('reviewer.feedback.complaint')} #{item.complaint.id}: {item.complaint.title}
          </Link>
          <p className="mt-1 text-xs text-neutral-500">
            {t('reviewer.feedback.customer')}: {customerName || item.customer.email}
          </p>
        </div>
        <span className="rounded-full bg-neutral-100 px-3 py-1 text-xs font-semibold text-neutral-700">
          {t(FILTER_KEYS[item.moderation_status])}
        </span>
      </div>

      <div className="mt-4">
        <p className="text-xs font-semibold uppercase tracking-wide text-neutral-500">
          {t('reviewer.feedback.rating')}
        </p>
        <div className="mt-1 flex items-center gap-1" aria-label={`${item.rating} / 5`}>
          {[1, 2, 3, 4, 5].map((rating) => (
            <Star
              key={rating}
              className={cn(
                'size-5',
                rating <= item.rating ? 'fill-warning-400 text-warning-400' : 'text-neutral-200',
              )}
              aria-hidden="true"
            />
          ))}
          <span className="ml-1 text-sm font-medium text-neutral-700">{item.rating}/5</span>
        </div>
      </div>

      <div className="mt-4">
        <p className="text-xs font-semibold uppercase tracking-wide text-neutral-500">
          {t('reviewer.feedback.comments')}
        </p>
        <p className="mt-1 whitespace-pre-wrap text-sm text-neutral-800">
          {item.comments || t('reviewer.feedback.noComments')}
        </p>
      </div>

      {item.moderation_status === 'PENDING' && (
        <div className="mt-5 border-t border-neutral-100 pt-4">
          <label htmlFor={`moderation-note-${item.id}`} className="text-xs font-semibold text-neutral-700">
            {t('reviewer.feedback.noteLabel')}
          </label>
          <textarea
            id={`moderation-note-${item.id}`}
            value={note}
            onChange={(event) => onNoteChange(event.target.value)}
            placeholder={t('reviewer.feedback.notePlaceholder')}
            rows={2}
            className="mt-1.5 w-full rounded-lg border border-neutral-300 px-3 py-2 text-sm text-neutral-900 outline-none focus:border-primary-500 focus:ring-2 focus:ring-primary-100"
          />
          <div className="mt-3 flex flex-wrap gap-2">
            <Button type="button" size="sm" disabled={busy} onClick={() => onModerate('APPROVED')}>
              <Star className="size-4" aria-hidden="true" />
              {busy ? t('reviewer.feedback.saving') : t('reviewer.feedback.approve')}
            </Button>
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={busy}
              onClick={() => onModerate('REJECTED')}
            >
              {t('reviewer.feedback.reject')}
            </Button>
          </div>
        </div>
      )}
    </article>
  )
}

export default function ReviewerFeedback() {
  const { t } = useTranslation()
  const { data = [], isLoading, isError, refetch } = useFeedback()
  const moderateFeedback = useModerateFeedback()
  const [filter, setFilter] = useState<FeedbackFilter>('PENDING')
  const [notes, setNotes] = useState<Record<number, string>>({})
  const [busyId, setBusyId] = useState<number | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [success, setSuccess] = useState(false)

  const visibleFeedback = filter === 'ALL'
    ? data
    : data.filter((item) => item.moderation_status === filter)

  async function moderate(item: Feedback, moderation_status: 'APPROVED' | 'REJECTED') {
    setActionError(null)
    setSuccess(false)
    setBusyId(item.id)
    try {
      await moderateFeedback.mutateAsync({
        id: item.id,
        payload: { moderation_status, moderation_note: notes[item.id]?.trim() ?? '' },
      })
      setSuccess(true)
    } catch (error) {
      setActionError(toApiError(error).message || t('reviewer.feedback.actionError'))
    } finally {
      setBusyId(null)
    }
  }

  return (
    <AppShell title={t('reviewer.feedback.title')}>
      <div className="space-y-5">
        <header>
          <h1 className="text-2xl font-bold text-neutral-900">{t('reviewer.feedback.title')}</h1>
          <p className="mt-1 text-sm text-neutral-600">{t('reviewer.feedback.subtitle')}</p>
        </header>

        <div className="flex flex-wrap gap-2" role="tablist" aria-label={t('reviewer.feedback.title')}>
          {(Object.keys(FILTER_KEYS) as FeedbackFilter[]).map((key) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={filter === key}
              onClick={() => setFilter(key)}
              className={cn(
                'rounded-lg px-3 py-2 text-sm font-medium',
                filter === key
                  ? 'bg-primary-700 text-white'
                  : 'border border-neutral-200 bg-white text-neutral-700 hover:bg-neutral-50',
              )}
            >
              {t(FILTER_KEYS[key])}
            </button>
          ))}
        </div>

        {actionError && <p role="alert" className="rounded-lg bg-danger-50 p-3 text-sm text-danger-700">{actionError}</p>}
        {success && <p role="status" className="rounded-lg bg-success-50 p-3 text-sm text-success-700">{t('reviewer.feedback.updated')}</p>}
        {isLoading && <ListSkeleton items={3} />}
        {isError && <ErrorState message={t('reviewer.feedback.loadError')} onRetry={() => void refetch()} />}
        {!isLoading && !isError && visibleFeedback.length === 0 && (
          <EmptyState
            icon={<Star className="size-6" aria-hidden="true" />}
            title={t('reviewer.feedback.emptyTitle')}
            description={t('reviewer.feedback.emptyDesc')}
          />
        )}
        {!isLoading && !isError && visibleFeedback.length > 0 && (
          <div className="space-y-4">
            {visibleFeedback.map((item) => (
              <FeedbackCard
                key={item.id}
                item={item}
                note={notes[item.id] ?? ''}
                busy={busyId === item.id}
                onNoteChange={(value) => setNotes((current) => ({ ...current, [item.id]: value }))}
                onModerate={(status) => void moderate(item, status)}
              />
            ))}
          </div>
        )}
      </div>
    </AppShell>
  )
}
