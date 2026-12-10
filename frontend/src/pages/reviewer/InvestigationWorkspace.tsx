import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  Bot,
  Building2,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  Eye,
  FileText,
  History,
  ImageOff,
  Lock,
  MessageSquare,
  ShieldAlert,
  UserCheck,
} from 'lucide-react'
import { AppShell } from '@/components/layout/AppShell'
import { StatusBadge } from '@/components/badges/StatusBadge'
import { PriorityBadge } from '@/components/badges/PriorityBadge'
import { Button } from '@/components/ui/Button'
import { Select } from '@/components/ui/Select'
import { Textarea } from '@/components/ui/Textarea'
import { EmptyState } from '@/components/states/EmptyState'
import { ErrorState } from '@/components/states/ErrorState'
import { Skeleton } from '@/components/states/LoadingSkeleton'
import { EscalateCaseModal } from '@/components/reviewer/EscalateCaseModal'
import { ImageViewerModal } from '@/components/reviewer/ImageViewerModal'
import {
  useCreateInvestigationReview,
  useInvestigationByComplaint,
  useInvestigationByReport,
} from '@/hooks/useInvestigation'
import { useUpdateComplaint } from '@/hooks/useComplaints'
import { useLanguage, useTranslation } from '@/i18n/LanguageContext'
import { formatDateTime } from '@/lib/format'
import { COMPLAINT_CATEGORY_LABELS, COMPLAINT_STATUS_TRANSITIONS } from '@/types/complaint'
import type { ComplaintPriority, ComplaintStatus } from '@/types/complaint'
import { toApiError } from '@/types/errors'
import type { InvestigationDecision } from '@/types/investigation'

const DECISION_OPTIONS: InvestigationDecision[] = [
  'SUBSTANTIATED',
  'REQUIRES_FOLLOW_UP',
  'INCONCLUSIVE',
  'UNSUBSTANTIATED',
]

export default function InvestigationWorkspace() {
  const { reportId: reportParam, complaintId: complaintParam } = useParams<{
    reportId?: string
    complaintId?: string
  }>()

  const reportId = reportParam ? Number(reportParam) : 0
  const complaintId = complaintParam ? Number(complaintParam) : 0
  const isComplaintRoute = Boolean(complaintParam)

  const t = useTranslation()
  const { language } = useLanguage()

  const reportQuery = useInvestigationByReport(reportId, !isComplaintRoute)
  const complaintQuery = useInvestigationByComplaint(complaintId, isComplaintRoute)
  const activeQuery = isComplaintRoute ? complaintQuery : reportQuery

  const data = activeQuery.data
  const resolvedReportId = data?.overview.food_report_id ?? reportId
  const linkedComplaint = data?.complaint ?? null

  const createReview = useCreateInvestigationReview(resolvedReportId)
  const updateComplaint = useUpdateComplaint(linkedComplaint?.id ?? 0)

  // Independent Human Review form state
  const [decision, setDecision] = useState<InvestigationDecision>('SUBSTANTIATED')
  const [remarks, setRemarks] = useState('')
  const [reviewError, setReviewError] = useState<string | null>(null)
  const [reviewSuccess, setReviewSuccess] = useState<string | null>(null)

  // Complaint lifecycle form state
  const [syncedComplaintId, setSyncedComplaintId] = useState<number | null>(null)
  const [targetPriority, setTargetPriority] = useState<ComplaintPriority>('LOW')
  const [resolutionNotes, setResolutionNotes] = useState('')
  const [lifecycleError, setLifecycleError] = useState<string | null>(null)
  const [lifecycleSuccess, setLifecycleSuccess] = useState<string | null>(null)

  const [isImageModalOpen, setIsImageModalOpen] = useState(false)
  const [isEscalateModalOpen, setIsEscalateModalOpen] = useState(false)

  if (linkedComplaint && linkedComplaint.id !== syncedComplaintId) {
    setSyncedComplaintId(linkedComplaint.id)
    setTargetPriority(linkedComplaint.priority)
    setResolutionNotes(linkedComplaint.resolution_notes || '')
  }

  if (activeQuery.isLoading) {
    return (
      <AppShell title={t('investigation.title')}>
        <div className="space-y-6" data-testid="investigation-loading">
          <Skeleton className="h-32 w-full rounded-2xl" />
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <Skeleton className="h-80 rounded-2xl lg:col-span-7" />
            <Skeleton className="h-80 rounded-2xl lg:col-span-5" />
          </div>
          <Skeleton className="h-64 w-full rounded-2xl" />
        </div>
      </AppShell>
    )
  }

  if (activeQuery.isError || !data) {
    return (
      <AppShell title={t('investigation.title')}>
        <ErrorState message={t('investigation.loadError')} onRetry={() => activeQuery.refetch()} />
      </AppShell>
    )
  }

  const {
    overview,
    original_evidence,
    ai_assessment,
    human_reviews,
    restaurant_responses,
    escalations,
    timeline,
    final_resolution,
  } = data

  const backTo = isComplaintRoute ? '/reviewer/complaints' : '/reviewer/reports'
  const backLabel = isComplaintRoute
    ? t('investigation.backToComplaints')
    : t('investigation.backToReports')

  const hasActiveInternalEscalation = escalations.internal_escalations.some(
    (esc) => esc.status === 'PENDING' || esc.status === 'IN_REVIEW',
  )
  const canEscalateInternally =
    linkedComplaint !== null &&
    linkedComplaint.status !== 'RESOLVED' &&
    linkedComplaint.status !== 'CLOSED' &&
    !hasActiveInternalEscalation

  const allowedTransitions = linkedComplaint
    ? COMPLAINT_STATUS_TRANSITIONS[linkedComplaint.status]
    : []

  async function handleReviewSubmit(e: React.FormEvent) {
    e.preventDefault()
    setReviewError(null)
    setReviewSuccess(null)
    if (!remarks.trim()) {
      setReviewError('Reviewer remarks are required.')
      return
    }
    try {
      await createReview.mutateAsync({
        decision,
        remarks: remarks.trim(),
        complaint_id: linkedComplaint?.id ?? null,
      })
      setRemarks('')
      setReviewSuccess('Human investigation review recorded.')
    } catch (err) {
      setReviewError(toApiError(err).message)
    }
  }

  async function handleComplaintUpdate(nextStatus?: ComplaintStatus) {
    if (!linkedComplaint) return
    setLifecycleError(null)
    setLifecycleSuccess(null)
    try {
      await updateComplaint.mutateAsync({
        ...(nextStatus ? { status: nextStatus } : {}),
        priority: targetPriority,
        resolution_notes: resolutionNotes,
      })
      setLifecycleSuccess(
        nextStatus
          ? `Complaint transitioned to ${nextStatus.replace('_', ' ')}.`
          : 'Complaint priority and notes saved.',
      )
    } catch (err) {
      setLifecycleError(toApiError(err).message)
    }
  }

  function formatSubmittedTimestamp(): string {
    if (original_evidence.submitted_at_status === 'not_submitted_draft') {
      return t('investigation.submittedAt.draft')
    }
    if (
      original_evidence.submitted_at_status === 'recorded' &&
      original_evidence.report_submitted_at
    ) {
      return formatDateTime(original_evidence.report_submitted_at, language)
    }
    return t('investigation.submittedAt.legacy')
  }

  return (
    <AppShell title={`${overview.case_reference} — ${t('investigation.title')}`}>
      {/* Back navigation */}
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <Link
          to={backTo}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-neutral-600 hover:text-primary-700 transition-colors"
        >
          <ArrowLeft className="size-3.5" aria-hidden="true" />
          {backLabel}
        </Link>

        <div className="flex flex-wrap items-center gap-2">
          <Link to={`/reviewer/reports/${overview.food_report_id}`}>
            <Button size="sm" variant="outline" className="text-xs">
              <FileText className="size-3.5" />
              Report #{overview.food_report_id}
            </Button>
          </Link>
          {linkedComplaint && (
            <Link to={`/reviewer/complaints/${linkedComplaint.id}`}>
              <Button size="sm" variant="outline" className="text-xs">
                <MessageSquare className="size-3.5" />
                Complaint #{linkedComplaint.id}
              </Button>
            </Link>
          )}
        </div>
      </div>

      {/* A. Investigation Overview */}
      <section
        aria-labelledby="inv-overview-heading"
        className="mb-6 rounded-2xl border border-neutral-200 bg-white p-6 shadow-card"
      >
        <div className="flex flex-col gap-4 border-b border-neutral-100 pb-4 md:flex-row md:items-start md:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-md bg-primary-50 px-2.5 py-0.5 font-mono text-xs font-semibold text-primary-800 border border-primary-200">
                {overview.case_reference}
              </span>
              <StatusBadge status={overview.report_status} />
              <PriorityBadge priority={overview.complaint_priority ?? overview.report_priority} />
            </div>
            <h1 id="inv-overview-heading" className="mt-2 text-xl font-bold text-neutral-900 sm:text-2xl">
              {original_evidence.title}
            </h1>
            <p className="mt-1 text-sm text-neutral-600 flex flex-wrap items-center gap-1.5">
              <Building2 className="size-4 text-primary-700" aria-hidden="true" />
              <span className="font-semibold text-neutral-800">{overview.restaurant.name}</span>
              <span>— {overview.restaurant.address}, {overview.restaurant.city}, {overview.restaurant.state}</span>
            </p>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-3">
            <div className="rounded-xl border border-neutral-100 bg-neutral-25 p-3">
              <p className="text-neutral-500">{t('investigation.field.reportId')}</p>
              <p className="mt-0.5 font-mono font-semibold text-neutral-900">
                #{overview.food_report_id}
              </p>
            </div>
            <div className="rounded-xl border border-neutral-100 bg-neutral-25 p-3">
              <p className="text-neutral-500">{t('investigation.field.complaintId')}</p>
              <p className="mt-0.5 font-mono font-semibold text-neutral-900">
                {overview.complaint_id ? `#${overview.complaint_id}` : 'None'}
              </p>
            </div>
            <div className="col-span-2 rounded-xl border border-neutral-100 bg-neutral-25 p-3 sm:col-span-1">
              <p className="text-neutral-500">Escalation Summary</p>
              <p className="mt-0.5 font-semibold text-neutral-900">
                {overview.escalation_summary.officer_assignment_status
                  ? `Officer L${overview.escalation_summary.officer_current_level ?? '?'} (${overview.escalation_summary.officer_assignment_status})`
                  : overview.escalation_summary.internal_escalation_status ?? 'None'}
              </p>
            </div>
          </div>
        </div>

        <dl className="mt-4 grid grid-cols-1 gap-4 text-xs sm:grid-cols-3">
          <div>
            <dt className="text-neutral-500">{t('investigation.field.createdAt')}</dt>
            <dd className="mt-0.5 font-medium text-neutral-900">
              {formatDateTime(original_evidence.report_created_at, language)}
            </dd>
          </div>
          <div>
            <dt className="text-neutral-500">{t('investigation.field.submittedAt')}</dt>
            <dd className="mt-0.5 font-medium text-neutral-900">{formatSubmittedTimestamp()}</dd>
          </div>
          <div>
            <dt className="text-neutral-500">Complaint Status</dt>
            <dd className="mt-1">
              {overview.complaint_status ? (
                <StatusBadge status={overview.complaint_status} />
              ) : (
                <span className="text-neutral-500">No formal complaint filed</span>
              )}
            </dd>
          </div>
        </dl>
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left Column: Evidence, AI, Complaint & Escalations */}
        <div className="space-y-6 lg:col-span-7">
          {/* B. Original Submitted Evidence */}
          <section
            aria-labelledby="inv-evidence-heading"
            className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-card space-y-4"
          >
            <div className="flex items-center justify-between border-b border-neutral-100 pb-3">
              <div className="flex items-center gap-2">
                <FileText className="size-4 text-primary-700" aria-hidden="true" />
                <h2 id="inv-evidence-heading" className="text-sm font-bold uppercase tracking-wider text-neutral-900">
                  {t('investigation.section.evidence')}
                </h2>
              </div>
              {original_evidence.reported_by && (
                <span className="text-xs text-neutral-500">
                  Submitted by <strong className="text-neutral-800">{original_evidence.reported_by.full_name}</strong>
                </span>
              )}
            </div>

            <div className="flex items-start gap-2 rounded-xl border border-emerald-200 bg-emerald-50/70 p-3 text-xs text-emerald-900">
              <Lock className="mt-0.5 size-4 shrink-0 text-emerald-700" aria-hidden="true" />
              <span>{t('investigation.evidence.immutableNote')}</span>
            </div>

            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-neutral-500">
                Customer Description
              </h3>
              <p className="mt-1.5 whitespace-pre-wrap rounded-xl border border-neutral-100 bg-neutral-25 p-4 text-sm text-neutral-800">
                {original_evidence.description || 'No description provided.'}
              </p>
            </div>

            <div>
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-neutral-500">
                  Photographic Evidence
                </h3>
                {original_evidence.image_url && (
                  <button
                    type="button"
                    onClick={() => setIsImageModalOpen(true)}
                    className="inline-flex items-center gap-1 text-xs font-medium text-primary-700 hover:underline"
                  >
                    <Eye className="size-3.5" /> Inspect Full Size
                  </button>
                )}
              </div>
              <div className="flex aspect-video items-center justify-center overflow-hidden rounded-xl border border-neutral-200 bg-neutral-100">
                {original_evidence.image_url ? (
                  <img
                    src={original_evidence.image_url}
                    alt={`Original food report evidence for ${original_evidence.title}`}
                    className="size-full cursor-pointer object-cover"
                    onClick={() => setIsImageModalOpen(true)}
                  />
                ) : (
                  <div className="flex flex-col items-center gap-1.5 text-neutral-400">
                    <ImageOff className="size-6" aria-hidden="true" />
                    <span className="text-xs">No image uploaded</span>
                  </div>
                )}
              </div>
            </div>

            {(original_evidence.location_lat || original_evidence.location_lng) && (
              <p className="text-xs text-neutral-500 font-mono">
                Recorded Coordinates: {original_evidence.location_lat}, {original_evidence.location_lng}
              </p>
            )}
          </section>

          {/* C. Preliminary AI Visual Assessment */}
          <section
            aria-labelledby="inv-ai-heading"
            className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-card space-y-4"
          >
            <div className="flex items-center gap-2 border-b border-neutral-100 pb-3">
              <Bot className="size-4 text-primary-700" aria-hidden="true" />
              <h2 id="inv-ai-heading" className="text-sm font-bold uppercase tracking-wider text-neutral-900">
                {t('investigation.section.ai')}
              </h2>
            </div>

            {!ai_assessment.available ? (
              <EmptyState
                title={t('investigation.section.ai')}
                description={t('investigation.ai.unavailable')}
              />
            ) : (
              <div className="space-y-4">
                <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
                  <div className="rounded-xl border border-neutral-100 bg-neutral-25 p-3">
                    <p className="text-neutral-500">Risk Indicator</p>
                    <p className="mt-0.5 font-semibold text-neutral-900">
                      {ai_assessment.risk ?? '—'}
                    </p>
                  </div>
                  <div className="rounded-xl border border-neutral-100 bg-neutral-25 p-3">
                    <p className="text-neutral-500">Confidence</p>
                    <p className="mt-0.5 font-mono font-semibold text-neutral-900">
                      {ai_assessment.confidence !== null
                        ? `${(ai_assessment.confidence * 100).toFixed(1)}%`
                        : '—'}
                    </p>
                  </div>
                  <div className="rounded-xl border border-neutral-100 bg-neutral-25 p-3">
                    <p className="text-neutral-500">Status</p>
                    <p className="mt-0.5 font-semibold text-neutral-900">
                      {ai_assessment.status ?? '—'}
                    </p>
                  </div>
                  <div className="rounded-xl border border-neutral-100 bg-neutral-25 p-3">
                    <p className="text-neutral-500">Analyzed At</p>
                    <p className="mt-0.5 font-medium text-neutral-900">
                      {ai_assessment.analyzed_at
                        ? formatDateTime(ai_assessment.analyzed_at, language)
                        : '—'}
                    </p>
                  </div>
                </div>

                {ai_assessment.concerns.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {ai_assessment.concerns.map((concern) => (
                      <span
                        key={concern}
                        className="rounded-full border border-neutral-200 bg-neutral-50 px-2.5 py-0.5 text-xs font-medium text-neutral-700"
                      >
                        {concern}
                      </span>
                    ))}
                  </div>
                )}

                {ai_assessment.message && (
                  <p className="rounded-xl border border-neutral-100 bg-neutral-25 p-3 text-xs text-neutral-700">
                    {ai_assessment.message}
                  </p>
                )}

                <p className="text-[11px] font-mono text-neutral-500">
                  Model: {ai_assessment.model_name ?? 'Unavailable'} (v
                  {ai_assessment.model_version ?? '—'})
                </p>

                <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                  <AlertTriangle className="mt-0.5 size-4 shrink-0 text-amber-700" aria-hidden="true" />
                  <div>
                    <p className="font-semibold">{t('investigation.ai.disclaimerTitle')}</p>
                    <p>{ai_assessment.preliminary_notice}</p>
                  </div>
                </div>
              </div>
            )}
          </section>

          {/* E. Complaint Investigation & Owner Response */}
          <section
            aria-labelledby="inv-complaint-heading"
            className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-card space-y-4"
          >
            <div className="flex items-center justify-between border-b border-neutral-100 pb-3">
              <div className="flex items-center gap-2">
                <MessageSquare className="size-4 text-primary-700" aria-hidden="true" />
                <h2 id="inv-complaint-heading" className="text-sm font-bold uppercase tracking-wider text-neutral-900">
                  {t('investigation.section.complaint')}
                </h2>
              </div>
              {linkedComplaint && (
                <span className="rounded-md bg-neutral-100 px-2 py-0.5 text-xs font-semibold text-neutral-700">
                  {COMPLAINT_CATEGORY_LABELS[linkedComplaint.category] ?? linkedComplaint.category}
                </span>
              )}
            </div>

            {!linkedComplaint ? (
              <EmptyState
                title={t('investigation.section.complaint')}
                description={t('investigation.complaint.empty')}
              />
            ) : (
              <div className="space-y-5">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={linkedComplaint.status} />
                  <PriorityBadge priority={linkedComplaint.priority} />
                  <span className="text-xs text-neutral-500">
                    Language: <strong className="uppercase">{linkedComplaint.original_language}</strong>
                  </span>
                  <span className="text-xs text-neutral-500">
                    Submitted: {formatDateTime(linkedComplaint.submitted_at, language)}
                  </span>
                </div>

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-neutral-500">
                    {linkedComplaint.title}
                  </h3>
                  <p className="mt-1.5 whitespace-pre-wrap rounded-xl border border-neutral-100 bg-neutral-25 p-4 text-sm text-neutral-800">
                    {linkedComplaint.description}
                  </p>
                </div>

                {/* Restaurant Owner Responses */}
                <div className="space-y-2 border-t border-neutral-100 pt-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-neutral-500">
                    {t('investigation.complaint.ownerResponses')}
                  </h3>
                  {restaurant_responses.length === 0 ? (
                    <p className="text-xs text-neutral-500">{t('investigation.complaint.noResponses')}</p>
                  ) : (
                    <div className="space-y-2">
                      {restaurant_responses.map((resp) => (
                        <div
                          key={resp.id}
                          className="rounded-xl border border-neutral-200 bg-neutral-25 p-3.5 text-xs space-y-1"
                        >
                          <div className="flex items-center justify-between text-neutral-500">
                            <span className="font-semibold text-neutral-800">
                              {resp.owner?.full_name ?? 'Restaurant Owner'}
                            </span>
                            <span>
                              Submitted {formatDateTime(resp.submitted_at, language)}
                            </span>
                          </div>
                          <p className="whitespace-pre-wrap text-sm text-neutral-800">
                            {resp.response_text}
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Validated Complaint Lifecycle Actions */}
                <div className="space-y-3 border-t border-neutral-100 pt-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-neutral-500">
                    {t('investigation.complaint.lifecycleActions')}
                  </h3>
                  {lifecycleError && (
                    <p role="alert" className="rounded-lg border border-danger-200 bg-danger-50 p-2.5 text-xs text-danger-700">
                      {lifecycleError}
                    </p>
                  )}
                  {lifecycleSuccess && (
                    <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-2.5 text-xs text-emerald-800">
                      {lifecycleSuccess}
                    </p>
                  )}

                  {linkedComplaint.status === 'CLOSED' ? (
                    <p className="rounded-xl border border-neutral-200 bg-neutral-50 p-3 text-xs text-neutral-600">
                      This complaint is in terminal CLOSED status; further status or note mutations are locked by lifecycle rules.
                    </p>
                  ) : (
                    <div className="space-y-3">
                      <Select
                        label="Priority"
                        value={targetPriority}
                        onChange={(e) => setTargetPriority(e.target.value as ComplaintPriority)}
                      >
                        <option value="LOW">Low</option>
                        <option value="MEDIUM">Medium</option>
                        <option value="HIGH">High</option>
                        <option value="CRITICAL">Critical</option>
                      </Select>
                      <Textarea
                        label="Reviewer Resolution / Investigation Notes"
                        value={resolutionNotes}
                        onChange={(e) => setResolutionNotes(e.target.value)}
                        rows={3}
                      />
                      <div className="flex flex-wrap gap-2">
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={updateComplaint.isPending}
                          onClick={() => void handleComplaintUpdate()}
                        >
                          Save Priority & Notes
                        </Button>
                        {allowedTransitions.map((nextStatus) => (
                          <Button
                            key={nextStatus}
                            size="sm"
                            disabled={updateComplaint.isPending}
                            onClick={() => void handleComplaintUpdate(nextStatus)}
                          >
                            Move to {nextStatus.replace('_', ' ')}
                          </Button>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}
          </section>

          {/* F. Escalation & Officer History */}
          <section
            aria-labelledby="inv-escalations-heading"
            className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-card space-y-4"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-neutral-100 pb-3">
              <div className="flex items-center gap-2">
                <ShieldAlert className="size-4 text-primary-700" aria-hidden="true" />
                <h2 id="inv-escalations-heading" className="text-sm font-bold uppercase tracking-wider text-neutral-900">
                  {t('investigation.section.escalations')}
                </h2>
              </div>
              {canEscalateInternally && (
                <Button size="sm" variant="outline" onClick={() => setIsEscalateModalOpen(true)}>
                  {t('investigation.escalations.triggerInternal')}
                </Button>
              )}
            </div>

            {escalations.internal_escalations.length === 0 &&
            escalations.officer_assignment === null &&
            escalations.escalation_events.length === 0 ? (
              <EmptyState
                title={t('investigation.section.escalations')}
                description={t('investigation.escalations.empty')}
              />
            ) : (
              <div className="space-y-4 text-xs">
                {escalations.officer_assignment && (
                  <div className="rounded-xl border border-neutral-200 bg-neutral-25 p-4 space-y-1.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-neutral-900">
                        Officer Assignment: Level {escalations.officer_assignment.current_level_order} —{' '}
                        {escalations.officer_assignment.officer.designation}
                      </span>
                      <span className="rounded-full bg-neutral-200 px-2 py-0.5 font-semibold text-neutral-800">
                        {escalations.officer_assignment.status}
                      </span>
                    </div>
                    <p className="text-neutral-600">
                      Assigned {formatDateTime(escalations.officer_assignment.assigned_at, language)} · Deadline{' '}
                      {formatDateTime(escalations.officer_assignment.deadline_at, language)}
                    </p>
                    {escalations.officer_assignment.action_taken && (
                      <p className="text-neutral-800">
                        <strong>Action Taken:</strong> {escalations.officer_assignment.action_taken}
                      </p>
                    )}
                    {escalations.officer_assignment.investigation_notes && (
                      <p className="text-neutral-800">
                        <strong>Officer Notes:</strong> {escalations.officer_assignment.investigation_notes}
                      </p>
                    )}
                  </div>
                )}

                {escalations.internal_escalations.length > 0 && (
                  <div className="space-y-2">
                    <h3 className="font-semibold uppercase tracking-wider text-neutral-500">
                      Internal Escalations
                    </h3>
                    {escalations.internal_escalations.map((esc) => (
                      <div key={esc.id} className="rounded-xl border border-neutral-200 p-3 space-y-1">
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-neutral-900">
                            {esc.escalation_level} ({esc.status})
                          </span>
                          <span className="text-neutral-500">{formatDateTime(esc.created_at, language)}</span>
                        </div>
                        <p className="text-neutral-700">{esc.reason}</p>
                        {esc.assigned_to && (
                          <p className="text-neutral-500">Assigned to: {esc.assigned_to.full_name}</p>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                {escalations.escalation_events.length > 0 && (
                  <div className="space-y-2">
                    <h3 className="font-semibold uppercase tracking-wider text-neutral-500">
                      Chronological Officer Escalation Events
                    </h3>
                    {escalations.escalation_events.map((ev) => (
                      <div key={ev.id} className="rounded-xl border border-neutral-100 bg-neutral-25 p-3 space-y-1">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-neutral-900">
                            {ev.from_level ? `Level ${ev.from_level}` : 'Initial'} → Level {ev.to_level} ({ev.trigger})
                          </span>
                          <span className="text-neutral-500">{formatDateTime(ev.created_at, language)}</span>
                        </div>
                        <p className="text-neutral-700">{ev.reason}</p>
                        <p className="text-neutral-500">
                          Actor: {ev.performed_by ? ev.performed_by.full_name : 'System Scheduler'}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </section>
        </div>

        {/* Right Column: Human Review, Unified Timeline, Final Resolution */}
        <div className="space-y-6 lg:col-span-5">
          {/* D. Human Review Findings */}
          <section
            aria-labelledby="inv-review-heading"
            className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-card space-y-4"
          >
            <div className="flex items-center gap-2 border-b border-neutral-100 pb-3">
              <ClipboardCheck className="size-4 text-primary-700" aria-hidden="true" />
              <h2 id="inv-review-heading" className="text-sm font-bold uppercase tracking-wider text-neutral-900">
                {t('investigation.section.humanReview')}
              </h2>
            </div>

            <p className="text-xs text-neutral-500">{t('investigation.review.independenceNote')}</p>

            <form onSubmit={(e) => void handleReviewSubmit(e)} className="space-y-3">
              <Select
                label={t('investigation.review.decision')}
                value={decision}
                onChange={(e) => setDecision(e.target.value as InvestigationDecision)}
              >
                {DECISION_OPTIONS.map((opt) => (
                  <option key={opt} value={opt}>
                    {t(`investigation.decision.${opt}`)}
                  </option>
                ))}
              </Select>

              <Textarea
                label={t('investigation.review.remarks')}
                value={remarks}
                onChange={(e) => setRemarks(e.target.value)}
                rows={3}
                required
              />

              {reviewError && (
                <p role="alert" className="rounded-lg border border-danger-200 bg-danger-50 p-2.5 text-xs text-danger-700">
                  {reviewError}
                </p>
              )}
              {reviewSuccess && (
                <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-2.5 text-xs text-emerald-800">
                  {reviewSuccess}
                </p>
              )}

              <Button type="submit" size="sm" disabled={createReview.isPending}>
                {t('investigation.review.submit')}
              </Button>
            </form>

            <div className="border-t border-neutral-100 pt-4 space-y-2">
              {human_reviews.length === 0 ? (
                <p className="text-xs text-neutral-500">{t('investigation.review.empty')}</p>
              ) : (
                human_reviews.map((rev) => (
                  <div key={rev.id} className="rounded-xl border border-neutral-100 bg-neutral-25 p-3.5 text-xs space-y-1">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="rounded-full bg-primary-50 px-2 py-0.5 font-semibold text-primary-800 border border-primary-200">
                        {rev.decision_label}
                      </span>
                      <span className="text-neutral-500">{formatDateTime(rev.created_at, language)}</span>
                    </div>
                    <p className="text-sm text-neutral-800 whitespace-pre-wrap">{rev.remarks}</p>
                    <p className="text-neutral-500 flex items-center gap-1">
                      <UserCheck className="size-3.5" aria-hidden="true" />
                      {rev.reviewer ? `${rev.reviewer.full_name} (${rev.reviewer.role})` : 'Reviewer unavailable'}
                    </p>
                  </div>
                ))
              )}
            </div>
          </section>

          {/* G. Unified Investigation Activity Timeline */}
          <section
            aria-labelledby="inv-timeline-heading"
            className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-card space-y-4"
          >
            <div className="flex items-center gap-2 border-b border-neutral-100 pb-3">
              <History className="size-4 text-primary-700" aria-hidden="true" />
              <h2 id="inv-timeline-heading" className="text-sm font-bold uppercase tracking-wider text-neutral-900">
                {t('investigation.section.timeline')}
              </h2>
            </div>

            {timeline.length === 0 ? (
              <p className="text-xs text-neutral-500">{t('investigation.timeline.empty')}</p>
            ) : (
              <ol className="relative space-y-4 border-l border-neutral-200 pl-4">
                {timeline.map((evt) => (
                  <li key={evt.event_id} className="relative space-y-1 text-xs">
                    <span
                      className="absolute -left-[21px] top-1 flex size-2.5 rounded-full bg-primary-600 ring-4 ring-white"
                      aria-hidden="true"
                    />
                    <div className="flex flex-wrap items-center justify-between gap-1.5">
                      <span className="font-mono text-[11px] font-semibold text-neutral-700">
                        {evt.event_type}
                      </span>
                      <span
                        className={
                          evt.is_reconstructed
                            ? 'rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-medium text-amber-800'
                            : 'rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[10px] font-medium text-emerald-800'
                        }
                      >
                        {evt.is_reconstructed
                          ? t('investigation.timeline.reconstructed')
                          : t('investigation.timeline.persisted')}
                      </span>
                    </div>
                    <p className="text-sm font-medium text-neutral-900">{evt.summary}</p>
                    <p className="text-neutral-500 flex flex-wrap items-center gap-2">
                      <span className="inline-flex items-center gap-1">
                        <Activity className="size-3" aria-hidden="true" />
                        {evt.actor
                          ? `${evt.actor.full_name} (${evt.actor.role})`
                          : evt.actor_role || 'System'}
                      </span>
                      <span>·</span>
                      <span className="inline-flex items-center gap-1">
                        <Clock className="size-3" aria-hidden="true" />
                        {formatDateTime(evt.timestamp, language)}
                      </span>
                    </p>
                  </li>
                ))}
              </ol>
            )}
          </section>

          {/* H. Final Resolution & Accountability */}
          <section
            aria-labelledby="inv-resolution-heading"
            className="rounded-2xl border border-neutral-200 bg-white p-6 shadow-card space-y-4"
          >
            <div className="flex items-center gap-2 border-b border-neutral-100 pb-3">
              <CheckCircle2 className="size-4 text-primary-700" aria-hidden="true" />
              <h2 id="inv-resolution-heading" className="text-sm font-bold uppercase tracking-wider text-neutral-900">
                {t('investigation.section.resolution')}
              </h2>
            </div>

            {!final_resolution.is_resolved ? (
              <p className="text-xs text-neutral-500">{t('investigation.resolution.pending')}</p>
            ) : (
              <div className="space-y-3 text-xs">
                <div className="flex items-center gap-2">
                  {final_resolution.final_status && (
                    <StatusBadge status={final_resolution.final_status} />
                  )}
                  {final_resolution.resolved_at && (
                    <span className="text-neutral-500">
                      {formatDateTime(final_resolution.resolved_at, language)}
                    </span>
                  )}
                </div>

                <div>
                  <p className="font-semibold text-neutral-500">{t('investigation.resolution.resolvedBy')}</p>
                  <p className="mt-0.5 text-sm font-medium text-neutral-900">
                    {final_resolution.resolved_by
                      ? `${final_resolution.resolved_by.full_name} (${final_resolution.resolved_by.role})`
                      : t('investigation.resolution.unavailableActor')}
                  </p>
                </div>

                <div>
                  <p className="font-semibold text-neutral-500">Resolution Remarks</p>
                  <p className="mt-1 whitespace-pre-wrap rounded-xl border border-neutral-100 bg-neutral-25 p-3 text-sm text-neutral-800">
                    {final_resolution.resolution_notes || 'No resolution notes recorded.'}
                  </p>
                </div>
              </div>
            )}
          </section>
        </div>
      </div>

      {original_evidence.image_url && (
        <ImageViewerModal
          isOpen={isImageModalOpen}
          src={original_evidence.image_url}
          title={original_evidence.title}
          onClose={() => setIsImageModalOpen(false)}
        />
      )}

      {linkedComplaint && (
        <EscalateCaseModal
          isOpen={isEscalateModalOpen}
          complaintId={linkedComplaint.id}
          caseTitle={linkedComplaint.title}
          onClose={() => setIsEscalateModalOpen(false)}
          onSuccess={() => void activeQuery.refetch()}
        />
      )}
    </AppShell>
  )
}

