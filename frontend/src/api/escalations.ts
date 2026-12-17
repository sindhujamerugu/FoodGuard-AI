import { http } from '@/lib/http'
import type {
  Escalation,
  EscalationCreatePayload,
  EscalationUpdatePayload,
  StaffUser,
} from '@/types/escalation'

export interface SlaCheckCycleResult {
  skipped_lock_held: boolean
  officers: {
    checked: number
    escalated: number
    final_level: number
    skipped: number
    errors: number
  } | null
  complaints: {
    checked: number
    overdue: number
    escalated: number
    stepped_up: number
    skipped: number
    errors: number
  } | null
}

export const escalationsApi = {
  list: () => http.get<Escalation[]>('/escalations/').then((r) => r.data),

  get: (id: number) => http.get<Escalation>(`/escalations/${id}/`).then((r) => r.data),

  create: (payload: EscalationCreatePayload) =>
    http.post<Escalation>('/escalations/', payload).then((r) => r.data),

  update: (id: number, payload: EscalationUpdatePayload) =>
    http.patch<Escalation>(`/escalations/${id}/`, payload).then((r) => r.data),

  runSlaCheck: () =>
    http.post<SlaCheckCycleResult>('/escalations/run-sla-check/').then((r) => r.data),

  staff: () => http.get<StaffUser[]>('/auth/staff/').then((r) => r.data),
}
