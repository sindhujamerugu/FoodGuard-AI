import { AlertTriangle, CheckCircle2, Clock } from 'lucide-react'
import { useTranslation } from '@/i18n/LanguageContext'
import { cn } from '@/lib/cn'
import type { SlaStatus } from '@/types/complaint'

const SLA_STYLES: Record<SlaStatus, { style: string; icon: typeof Clock; labelKey: 'sla.onTrack' | 'sla.atRisk' | 'sla.overdue' | 'sla.met' | 'sla.closed' }> = {
  ON_TRACK: { style: 'bg-info-100 text-info-700', icon: Clock, labelKey: 'sla.onTrack' },
  AT_RISK:  { style: 'bg-warning-100 text-warning-800', icon: AlertTriangle, labelKey: 'sla.atRisk' },
  OVERDUE:  { style: 'bg-danger-100 text-danger-800', icon: AlertTriangle, labelKey: 'sla.overdue' },
  MET:      { style: 'bg-success-100 text-success-700', icon: CheckCircle2, labelKey: 'sla.met' },
  CLOSED:   { style: 'bg-neutral-100 text-neutral-600', icon: CheckCircle2, labelKey: 'sla.closed' },
}

export function SlaBadge({ status }: { status?: SlaStatus | null }) {
  const t = useTranslation()
  if (!status) return null
  const cfg = SLA_STYLES[status]
  if (!cfg) return null
  const Icon = cfg.icon

  return (
    <span className={cn('inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium', cfg.style)}>
      <Icon className="size-3 shrink-0" aria-hidden="true" />
      {t(cfg.labelKey)}
    </span>
  )
}
