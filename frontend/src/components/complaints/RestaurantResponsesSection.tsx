import { useState } from 'react'
import { CheckCircle2, ClipboardCheck, MessageSquare, Send } from 'lucide-react'
import { Button } from '@/components/ui/Button'
import { Textarea } from '@/components/ui/Textarea'
import { useSubmitComplaintResponse } from '@/hooks/useComplaints'
import { useTranslation } from '@/i18n'
import { formatDateTime } from '@/lib/format'
import type { ComplaintResponseItem, ComplaintStatus } from '@/types/complaint'
import { toApiError } from '@/types/errors'

interface Props {
  complaintId: number
  complaintStatus: ComplaintStatus
  responses: ComplaintResponseItem[]
  canRespond?: boolean
}

export function RestaurantResponsesSection({
  complaintId,
  complaintStatus,
  responses,
  canRespond = false,
}: Props) {
  const t = useTranslation()
  const { language } = t
  const submitMutation = useSubmitComplaintResponse(complaintId)

  const [responseText, setResponseText] = useState('')
  const [correctiveAction, setCorrectiveAction] = useState('')
  const [formError, setFormError] = useState<string | null>(null)
  const [formSuccess, setFormSuccess] = useState(false)

  const isTerminal = complaintStatus === 'CLOSED' || complaintStatus === 'REJECTED'

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setFormError(null)
    setFormSuccess(false)

    if (!responseText.trim()) {
      setFormError(t('complaint.responses.errorRequired'))
      return
    }

    try {
      await submitMutation.mutateAsync({
        response_text: responseText.trim(),
        corrective_action: correctiveAction.trim(),
      })
      setResponseText('')
      setCorrectiveAction('')
      setFormSuccess(true)
    } catch (err) {
      setFormError(toApiError(err).message)
    }
  }

  return (
    <div className="rounded-2xl border border-neutral-100 bg-white p-5 shadow-sm">
      <div className="mb-4 flex items-center gap-2 border-b border-neutral-50 pb-3">
        <div className="flex size-7 items-center justify-center rounded-lg bg-primary-50 text-primary-600">
          <MessageSquare className="size-4" aria-hidden="true" />
        </div>
        <h3 className="text-sm font-semibold text-neutral-900">
          {t('complaint.responses.title')}
        </h3>
      </div>

      {responses.length === 0 ? (
        <p className="text-sm text-neutral-500">{t('complaint.responses.empty')}</p>
      ) : (
        <div className="space-y-3">
          {responses.map((item) => (
            <div
              key={item.id}
              className="rounded-xl border border-neutral-100 bg-neutral-50/70 p-4 space-y-2.5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-neutral-500">
                <span className="font-semibold text-neutral-800">
                  {item.responder
                    ? `${item.responder.first_name} ${item.responder.last_name}`.trim()
                    : t('role.restaurant')}
                </span>
                <span>{formatDateTime(item.created_at, language)}</span>
              </div>

              <div>
                <p className="text-[11px] font-semibold uppercase tracking-wide text-neutral-400">
                  {t('complaint.responses.responseLabel')}
                </p>
                <p className="mt-1 whitespace-pre-wrap text-sm leading-relaxed text-neutral-800">
                  {item.response_text}
                </p>
              </div>

              {item.corrective_action && (
                <div className="rounded-lg border border-success-200 bg-success-50/80 p-3">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-success-800">
                    <ClipboardCheck className="size-3.5" aria-hidden="true" />
                    <span>{t('complaint.responses.correctiveActionLabel')}</span>
                  </div>
                  <p className="mt-1 whitespace-pre-wrap text-sm leading-relaxed text-success-800">
                    {item.corrective_action}
                  </p>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {canRespond && (
        <div className="mt-5 border-t border-neutral-100 pt-5">
          {isTerminal ? (
            <p className="rounded-xl bg-neutral-50 px-4 py-3 text-xs text-neutral-600">
              {t('complaint.responses.terminalNotice')}
            </p>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4">
              {formError && (
                <p role="alert" className="rounded-xl bg-danger-50 px-3.5 py-2.5 text-xs text-danger-700">
                  {formError}
                </p>
              )}
              {formSuccess && (
                <div className="flex items-center gap-2 rounded-xl bg-success-50 px-3.5 py-2.5 text-xs text-success-700">
                  <CheckCircle2 className="size-4 shrink-0" aria-hidden="true" />
                  <span>{t('complaint.responses.success')}</span>
                </div>
              )}

              <Textarea
                label={t('complaint.responses.responseLabel')}
                placeholder={t('complaint.responses.responsePlaceholder')}
                rows={3}
                value={responseText}
                onChange={(e) => setResponseText(e.target.value)}
                required
              />

              <Textarea
                label={t('complaint.responses.correctiveActionLabel')}
                placeholder={t('complaint.responses.correctiveActionPlaceholder')}
                rows={3}
                value={correctiveAction}
                onChange={(e) => setCorrectiveAction(e.target.value)}
              />

              <Button
                type="submit"
                size="sm"
                isLoading={submitMutation.isPending}
              >
                <Send className="size-3.5" aria-hidden="true" />
                {submitMutation.isPending
                  ? t('complaint.responses.submitting')
                  : t('complaint.responses.submit')}
              </Button>
            </form>
          )}
        </div>
      )}
    </div>
  )
}
