import type { AnalysisStatus, RiskLevel } from './aiAnalysis'
import type { ComplaintCategory, ComplaintPriority, ComplaintStatus } from './complaint'
import type { ReportPriority, ReportStatus } from './report'

export type InvestigationDecision =
  | 'SUBSTANTIATED'
  | 'REQUIRES_FOLLOW_UP'
  | 'INCONCLUSIVE'
  | 'UNSUBSTANTIATED'

export type SubmittedAtStatus =
  | 'recorded'
  | 'not_submitted_draft'
  | 'unavailable_legacy_record'

export type AccountabilitySource =
  | 'explicit_complaint_resolved_by'
  | 'audit_event'
  | 'unavailable_legacy_record'
  | 'not_resolved'
  | 'no_complaint'

export interface ActorSummary {
  id: number
  full_name: string
  role: string
}

export interface InvestigationOverview {
  case_reference: string
  food_report_id: number
  complaint_id: number | null
  related_complaint_ids: number[]
  report_status: ReportStatus
  report_priority: ReportPriority
  complaint_status: ComplaintStatus | null
  complaint_priority: ComplaintPriority | null
  restaurant: {
    id: number
    name: string
    address: string
    city: string
    state: string
    pincode: string
    is_verified: boolean
    claim_status: string
  }
  escalation_summary: {
    internal_escalation_status: string | null
    internal_escalation_level: string | null
    officer_assignment_status: string | null
    officer_current_level: number | null
  }
}

export interface InvestigationOriginalEvidence {
  report_id: number
  title: string
  description: string
  image_url: string | null
  location_lat: string | null
  location_lng: string | null
  reported_by: ActorSummary | null
  report_created_at: string
  report_submitted_at: string | null
  submitted_at_status: SubmittedAtStatus
}

export interface InvestigationAIAssessment {
  available: boolean
  id?: number
  status: AnalysisStatus | null
  risk: RiskLevel | null
  confidence: number | null
  concerns: string[]
  message: string
  model_name: string | null
  model_version: string | null
  analyzed_at: string | null
  preliminary_notice: string
}

export interface InvestigationHumanReview {
  id: number
  decision: InvestigationDecision
  decision_label: string
  remarks: string
  reviewer: ActorSummary | null
  complaint_id: number | null
  created_at: string
}

export interface InvestigationComplaintDetails {
  id: number
  title: string
  description: string
  category: ComplaintCategory
  priority: ComplaintPriority
  status: ComplaintStatus
  original_language: string
  resolution_notes: string
  submitted_at: string
  updated_at: string
  resolved_at: string | null
  customer: ActorSummary | null
}

export interface InvestigationRestaurantResponse {
  id: number
  owner: ActorSummary | null
  response_text: string
  submitted_at: string
  updated_at: string
}

export interface InvestigationInternalEscalation {
  id: number
  escalation_level: string
  status: string
  reason: string
  resolution_notes: string
  created_by: ActorSummary | null
  assigned_to: ActorSummary | null
  created_at: string
  updated_at: string
  resolved_at: string | null
}

export interface InvestigationOfficerAssignmentSummary {
  id: number
  status: string
  is_active: boolean
  level_order: number
  level_name: string
  officer_designation: string
  assigned_at: string
  deadline_at: string
  resolved_at: string | null
}

export interface InvestigationActiveOfficerAssignment {
  id: number
  status: string
  is_active: boolean
  current_level_order: number
  current_level_name: string
  officer: {
    id: number
    designation: string
    jurisdiction: string
    user: ActorSummary | null
  }
  assigned_at: string
  deadline_at: string
  hold_reason: string
  investigation_notes: string
  action_taken: string
  resolved_at: string | null
}

export interface InvestigationEscalationEvent {
  id: number
  from_level: number | null
  from_level_name: string | null
  to_level: number
  to_level_name: string
  from_officer_designation: string | null
  to_officer_designation: string | null
  trigger: string
  reason: string
  performed_by: ActorSummary | null
  deadline_exceeded_at: string | null
  created_at: string
}

export interface InvestigationTimelineEvent {
  event_id: string
  source: 'audit_event' | 'legacy_reconstructed'
  is_reconstructed: boolean
  event_type: string
  summary: string
  actor: ActorSummary | null
  actor_role: string
  metadata: Record<string, unknown>
  timestamp: string
}

export interface InvestigationFinalResolution {
  is_resolved: boolean
  final_status: ComplaintStatus | null
  resolution_notes: string
  resolved_at: string | null
  resolved_by: ActorSummary | null
  accountability_source: AccountabilitySource
}

export interface InvestigationWorkspacePayload {
  overview: InvestigationOverview
  original_evidence: InvestigationOriginalEvidence
  ai_assessment: InvestigationAIAssessment
  human_reviews: InvestigationHumanReview[]
  complaint: InvestigationComplaintDetails | null
  restaurant_responses: InvestigationRestaurantResponse[]
  escalations: {
    internal_escalations: InvestigationInternalEscalation[]
    officer_assignment: InvestigationActiveOfficerAssignment | null
    officer_assignments: InvestigationOfficerAssignmentSummary[]
    escalation_events: InvestigationEscalationEvent[]
  }
  timeline: InvestigationTimelineEvent[]
  final_resolution: InvestigationFinalResolution
}

export interface InvestigationReviewCreatePayload {
  decision: InvestigationDecision
  remarks: string
  complaint_id?: number | null
}

