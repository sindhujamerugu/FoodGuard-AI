import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { AlertTriangle, Clock3, RefreshCw, ShieldAlert } from 'lucide-react'
import { AppShell } from '@/components/layout/AppShell'
import { EmptyState } from '@/components/states/EmptyState'
import { ErrorState } from '@/components/states/ErrorState'
import { ListSkeleton } from '@/components/states/LoadingSkeleton'
import { useEscalations, useRunSlaCheck, useStaffUsers, useUpdateEscalation } from '@/hooks/useEscalations'
import { useTranslation, type TranslationKey, type UiLanguage } from '@/i18n'
import { formatDateTime } from '@/lib/format'
import { cn } from '@/lib/cn'
import { toApiError } from '@/types/errors'
import type {
  Escalation,
  EscalationLevel,
  EscalationStatus,
  EscalationUpdatePayload,
  StaffUser,
} from '@/types/escalation'

const STATUS_LABELS: Record<EscalationStatus, TranslationKey> = {
  PENDING: 'escalations.status.pending',
  IN_REVIEW: 'escalations.status.inReview',
  RESOLVED: 'escalations.status.resolved',
  CLOSED: 'escalations.status.closed',
}

const LEVEL_LABELS: Record<EscalationLevel, TranslationKey> = {
  LEVEL_1: 'escalations.level1',
  LEVEL_2: 'escalations.level2',
  LEVEL_3: 'escalations.level3',
}

const ALLOWED_NEXT_STATUS: Record<EscalationStatus, EscalationStatus[]> = {
  PENDING: ['PENDING', 'IN_REVIEW'],
  IN_REVIEW: ['IN_REVIEW', 'RESOLVED'],
  RESOLVED: ['RESOLVED', 'CLOSED'],
  CLOSED: ['CLOSED'],
}

function isEscalationStatus(value: string): value is EscalationStatus {
  return value === 'PENDING' || value === 'IN_REVIEW' || value === 'RESOLVED' || value === 'CLOSED'
}

function isEscalationLevel(value: string): value is EscalationLevel {
  return value === 'LEVEL_1' || value === 'LEVEL_2' || value === 'LEVEL_3'
}

function EscalationCard({
  escalation,
  staff,
  language,
}: {
  escalation: Escalation
  staff: StaffUser[]
  language: UiLanguage
}) {
  const { t } = useTranslation()
  const updateEscalation = useUpdateEscalation(escalation.id)
  const [status, setStatus] = useState(escalation.status)
  const [level, setLevel] = useState(escalation.escalation_level)
  const [assignedTo, setAssignedTo] = useState(
    escalation.assigned_to ? String(escalation.assigned_to.id) : '',
  )
  const [notes, setNotes] = useState(escalation.resolution_notes)
  const [error, setError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)

  function levelLabel(value: string) {
    return isEscalationLevel(value) ? t(LEVEL_LABELS[value]) : value
  }

  function statusLabel(value: string) {
    return isEscalationStatus(value) ? t(STATUS_LABELS[value]) : value
  }

  useEffect(() => {
    setStatus(escalation.status)
    setLevel(escalation.escalation_level)
    setAssignedTo(escalation.assigned_to ? String(escalation.assigned_to.id) : '')
    setNotes(escalation.resolution_notes)
  }, [escalation])

  async function save() {
    setError(null)
    setSaved(false)
    const payload: EscalationUpdatePayload = {
      status,
      escalation_level: level,
      assigned_to: assignedTo ? Number(assignedTo) : null,
      resolution_notes: notes,
    }
    try {
      await updateEscalation.mutateAsync(payload)
      setSaved(true)
    } catch (saveError) {
      setError(toApiError(saveError).message || t('escalations.actionError'))
    }
  }

  const statusClass = escalation.status === 'CLOSED' || escalation.status === 'RESOLVED'
    ? 'bg-success-50 text-success-700'
    : escalation.complaint.is_overdue
      ? 'bg-danger-50 text-danger-700'
      : 'bg-warning-50 text-warning-700'

  return (
    <article className="rounded-2xl border border-neutral-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <Link
            to={`/reviewer/complaints/${escalation.complaint.id}`}
            className="font-semibold text-primary-700 hover:text-primary-900"
          >
            #{escalation.complaint.id} · {escalation.complaint.title}
          </Link>
          <p className="mt-1 text-xs text-neutral-500">
            {t('escalations.levelLabel')}: {t(LEVEL_LABELS[escalation.escalation_level])}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {escalation.is_auto_escalated && (
            <span className="rounded-full bg-primary-50 px-3 py-1 text-xs font-semibold text-primary-700">
              {t('escalations.autoBadge')}
            </span>
          )}
          <span className={cn('rounded-full px-3 py-1 text-xs font-semibold', statusClass)}>
            {t(STATUS_LABELS[escalation.status])}
          </span>
        </div>
      </div>

      <div className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-neutral-500">
            {t('escalations.reason')}
          </p>
          <p className="mt-1 whitespace-pre-wrap text-neutral-800">{escalation.reason}</p>
        </div>
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-neutral-500">
            {t('escalations.breachedAt')}
          </p>
          <p className="mt-1 text-neutral-800">
            {escalation.sla_breached_at
              ? formatDateTime(escalation.sla_breached_at, language)
              : escalation.complaint.sla_deadline_at
                ? formatDateTime(escalation.complaint.sla_deadline_at, language)
                : '—'}
          </p>
          {escalation.complaint.is_overdue && (
            <span className="mt-1 inline-flex items-center gap-1 text-xs font-semibold text-danger-700">
              <AlertTriangle className="size-3.5" aria-hidden="true" />
              {t('sla.overdue')}
            </span>
          )}
        </div>
      </div>

      <details className="mt-5 border-t border-neutral-100 pt-4">
        <summary className="cursor-pointer text-sm font-semibold text-primary-700">
          {t('escalations.manageButton')}
        </summary>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <label className="text-xs font-semibold text-neutral-700">
            {t('escalations.statusLabel')}
            <select
              value={status}
              onChange={(event) => {
                if (isEscalationStatus(event.target.value)) setStatus(event.target.value)
              }}
              className="mt-1 block w-full rounded-lg border border-neutral-300 bg-white px-3 py-2 text-sm font-normal text-neutral-900"
            >
              {ALLOWED_NEXT_STATUS[escalation.status].map((option) => (
                <option key={option} value={option}>{t(STATUS_LABELS[option])}</option>
              ))}
            </select>
          </label>
          <label className="text-xs font-semibold text-neutral-700">
            {t('escalations.levelLabel')}
            <select
              value={level}
              onChange={(event) => {
                if (isEscalationLevel(event.target.value)) setLevel(event.target.value)
              }}
              className="mt-1 block w-full rounded-lg border border-neutral-300 bg-white px-3 py-2 text-sm font-normal text-neutral-900"
            >
              {(Object.keys(LEVEL_LABELS) as EscalationLevel[]).map((option) => (
                <option key={option} value={option}>{t(LEVEL_LABELS[option])}</option>
              ))}
            </select>
          </label>
          <label className="text-xs font-semibold text-neutral-700 sm:col-span-2">
            {t('escalations.reassignTo')}
            <select
              value={assignedTo}
              onChange={(event) => setAssignedTo(event.target.value)}
              className="mt-1 block w-full rounded-lg border border-neutral-300 bg-white px-3 py-2 text-sm font-normal text-neutral-900"
            >
              <option value="">{t('escalations.unassigned')}</option>
              {staff.map((user) => (
                <option key={user.id} value={user.id}>
                  {[user.first_name, user.last_name].filter(Boolean).join(' ') || user.email} ({user.role})
                </option>
              ))}
            </select>
          </label>
          <label className="text-xs font-semibold text-neutral-700 sm:col-span-2">
            {t('escalations.notesLabel')}
            <textarea
              value={notes}
              onChange={(event) => setNotes(event.target.value)}
              rows={3}
              className="mt-1 block w-full rounded-lg border border-neutral-300 px-3 py-2 text-sm font-normal text-neutral-900"
            />
          </label>
        </div>
        {error && <p role="alert" className="mt-3 text-sm text-danger-700">{error}</p>}
        {saved && <p role="status" className="mt-3 text-sm text-success-700">{t('escalations.updateSuccess')}</p>}
        <button
          type="button"
          disabled={updateEscalation.isPending}
          onClick={() => void save()}
          className="mt-4 inline-flex items-center gap-2 rounded-lg bg-primary-700 px-4 py-2 text-sm font-semibold text-white hover:bg-primary-800 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {updateEscalation.isPending && <RefreshCw className="size-4 animate-spin" aria-hidden="true" />}
          {t('escalations.saveUpdate')}
        </button>
      </details>

      {!!escalation.history?.length && (
        <div className="mt-5 border-t border-neutral-100 pt-4">
          <h3 className="text-sm font-semibold text-neutral-900">{t('escalations.historyTitle')}</h3>
          <ol className="mt-3 space-y-3">
            {escalation.history.map((entry) => (
              <li key={entry.id} className="border-l-2 border-primary-200 pl-3 text-xs text-neutral-600">
                <p className="font-medium text-neutral-800">
                  {entry.from_level ? `${levelLabel(entry.from_level)} → ` : ''}
                  {entry.to_level ? levelLabel(entry.to_level) : ''}
                  {entry.new_status ? ` · ${statusLabel(entry.new_status)}` : ''}
                </p>
                <p className="mt-0.5">{formatDateTime(entry.created_at, language)}</p>
                {entry.reason && <p className="mt-1 whitespace-pre-wrap">{entry.reason}</p>}
              </li>
            ))}
          </ol>
        </div>
      )}
    </article>
  )
}

export default function ReviewerEscalations() {
  const { t, language } = useTranslation()
  const { data = [], isLoading, isError, refetch } = useEscalations()
  const { data: staff = [], isError: staffError } = useStaffUsers()
  const runSlaCheck = useRunSlaCheck()
  const [actionError, setActionError] = useState<string | null>(null)
  const [runMessage, setRunMessage] = useState<string | null>(null)

  const activeCount = data.filter((item) => item.status === 'PENDING' || item.status === 'IN_REVIEW').length
  const overdueCount = new Set(
    data.filter((item) => item.complaint.is_overdue).map((item) => item.complaint.id),
  ).size
  const automaticCount = data.filter((item) => item.is_auto_escalated).length
  const resolvedCount = data.filter((item) => item.status === 'RESOLVED' || item.status === 'CLOSED').length

  async function runCheck() {
    setActionError(null)
    setRunMessage(null)
    try {
      const result = await runSlaCheck.mutateAsync()
      if (result.skipped_lock_held) {
        setActionError(t('escalations.actionError'))
        return
      }
      const escalated = (result.officers?.escalated ?? 0) + (result.complaints?.escalated ?? 0)
      const steppedUp = result.complaints?.stepped_up ?? 0
      setRunMessage(t('escalations.slaCheckDone', { escalated, steppedUp }))
    } catch (error) {
      setActionError(toApiError(error).message || t('escalations.actionError'))
    }
  }

  return (
    <AppShell title={t('escalations.title')}>
      <div className="space-y-5">
        <header className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-neutral-900">{t('escalations.title')}</h1>
            <p className="mt-1 text-sm text-neutral-600">{t('escalations.subtitle')}</p>
          </div>
          <button
            type="button"
            disabled={runSlaCheck.isPending}
            onClick={() => void runCheck()}
            className="inline-flex items-center gap-2 rounded-lg bg-primary-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-primary-800 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {runSlaCheck.isPending
              ? <RefreshCw className="size-4 animate-spin" aria-hidden="true" />
              : <Clock3 className="size-4" aria-hidden="true" />}
            {runSlaCheck.isPending ? t('escalations.runningSlaCheck') : t('escalations.runSlaCheck')}
          </button>
        </header>

        {actionError && <p role="alert" className="rounded-lg bg-danger-50 p-3 text-sm text-danger-700">{actionError}</p>}
        {runMessage && <p role="status" className="rounded-lg bg-success-50 p-3 text-sm text-success-700">{runMessage}</p>}
        {staffError && <p role="alert" className="rounded-lg bg-danger-50 p-3 text-sm text-danger-700">{t('escalations.actionError')}</p>}

        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {[
            { label: t('escalations.activeCount'), value: activeCount, icon: ShieldAlert },
            { label: t('escalations.overdueCount'), value: overdueCount, icon: AlertTriangle },
            { label: t('escalations.autoCount'), value: automaticCount, icon: RefreshCw },
            { label: t('escalations.resolvedCount'), value: resolvedCount, icon: Clock3 },
          ].map(({ label, value, icon: Icon }) => (
            <div key={label} className="rounded-xl border border-neutral-200 bg-white p-4">
              <div className="flex items-center justify-between gap-2 text-xs font-semibold text-neutral-500">
                <span>{label}</span>
                <Icon className="size-4 text-primary-600" aria-hidden="true" />
              </div>
              <p className="mt-2 text-2xl font-bold text-neutral-900">{value}</p>
            </div>
          ))}
        </div>

        {isLoading && <ListSkeleton items={3} />}
        {isError && <ErrorState message={t('escalations.loadError')} onRetry={() => void refetch()} />}
        {!isLoading && !isError && data.length === 0 && (
          <EmptyState
            icon={<Clock3 className="size-6" aria-hidden="true" />}
            title={t('escalations.emptyTitle')}
            description={t('escalations.emptyDesc')}
          />
        )}
        {!isLoading && !isError && data.length > 0 && (
          <div className="space-y-4">
            {data.map((escalation) => (
              <EscalationCard
                key={escalation.id}
                escalation={escalation}
                staff={staff}
                language={language}
              />
            ))}
          </div>
        )}
      </div>
    </AppShell>
  )
}
