import type { SlaStatus } from './complaint'
import type { UserMinimal } from './user'

export type EscalationLevel = 'LEVEL_1' | 'LEVEL_2' | 'LEVEL_3'

export const ESCALATION_LEVEL_LABELS: Record<EscalationLevel, string> = {
  LEVEL_1: 'Level 1 — Higher Review',
  LEVEL_2: 'Level 2 — Senior Review',
  LEVEL_3: 'Level 3 — Highest Application Review',
}

export type EscalationStatus = 'PENDING' | 'IN_REVIEW' | 'RESOLVED' | 'CLOSED'

export interface StaffUser {
  id: number
  email: string
  first_name: string
  last_name: string
  role: 'REVIEWER' | 'ADMIN'
}

export interface EscalationComplaintMinimal {
  id: number
  title: string
  status: string
  category: string
  priority?: string
  submitted_at?: string
  sla_deadline_at?: string | null
  is_overdue?: boolean
  sla_status?: SlaStatus
}

export interface EscalationHistoryEntry {
  id: number
  action: string
  from_level: string
  to_level: string
  previous_assignee: UserMinimal | null
  new_assignee: UserMinimal | null
  previous_status: string
  new_status: string
  reason: string
  actor: UserMinimal | null
  created_at: string
}

export interface Escalation {
  id: number
  complaint: EscalationComplaintMinimal
  created_by: UserMinimal | null
  assigned_to: UserMinimal | null
  escalation_level: EscalationLevel
  reason: string
  original_language: string
  status: EscalationStatus
  resolution_notes: string
  is_auto_escalated?: boolean
  sla_breached_at?: string | null
  last_auto_escalated_at?: string | null
  created_at: string
  updated_at: string
  resolved_at: string | null
  history?: EscalationHistoryEntry[]
}

export interface EscalationCreatePayload {
  complaint: number
  escalation_level?: EscalationLevel
  reason: string
  assigned_to?: number | null
}

export interface EscalationUpdatePayload {
  assigned_to?: number | null
  escalation_level?: EscalationLevel
  status?: EscalationStatus
  resolution_notes?: string
}
