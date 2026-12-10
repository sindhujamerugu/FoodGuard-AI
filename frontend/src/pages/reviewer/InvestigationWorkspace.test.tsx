import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import InvestigationWorkspace from './InvestigationWorkspace'
import { RoleGuard } from '@/components/auth/RoleGuard'
import { LanguageProvider } from '@/i18n/LanguageContext'
import { createTestQueryClient } from '@/test/testUtils'
import type { InvestigationWorkspacePayload } from '@/types/investigation'
import type { UserRole } from '@/types/user'

const mockGetByReport = vi.fn()
const mockGetByComplaint = vi.fn()
const mockCreateReview = vi.fn()
const mockUpdateComplaintMutateAsync = vi.fn()

let currentRole: UserRole = 'REVIEWER'

vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({
    user: {
      id: 2,
      email: 'reviewer@example.com',
      first_name: 'Asha',
      last_name: 'Rao',
      phone: '',
      role: currentRole,
      preferred_language: 'en' as const,
      is_active: true,
      date_joined: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    },
    isLoading: false,
    isAuthenticated: true,
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
    updateUser: vi.fn(),
  }),
}))

vi.mock('@/hooks/useInvestigation', () => ({
  useInvestigationByReport: (id: number, enabled: boolean) =>
    enabled ? mockGetByReport(id) : { data: undefined, isLoading: false, isError: false, refetch: vi.fn() },
  useInvestigationByComplaint: (id: number, enabled: boolean) =>
    enabled ? mockGetByComplaint(id) : { data: undefined, isLoading: false, isError: false, refetch: vi.fn() },
  useCreateInvestigationReview: () => ({
    mutateAsync: mockCreateReview,
    isPending: false,
  }),
}))

vi.mock('@/hooks/useComplaints', () => ({
  useUpdateComplaint: () => ({
    mutateAsync: mockUpdateComplaintMutateAsync,
    isPending: false,
  }),
}))

vi.mock('@/hooks/useNotifications', () => ({
  useNotifications: () => ({ data: [], isLoading: false }),
}))

const FULL_PAYLOAD: InvestigationWorkspacePayload = {
  overview: {
    case_reference: 'INV-RPT-42',
    food_report_id: 42,
    complaint_id: 19,
    related_complaint_ids: [19],
    report_status: 'UNDER_REVIEW',
    report_priority: 'HIGH',
    complaint_status: 'RESOLVED',
    complaint_priority: 'HIGH',
    restaurant: {
      id: 7,
      name: 'Trace Kitchen',
      address: '101 Jubilee Rd',
      city: 'Hyderabad',
      state: 'Telangana',
      pincode: '500033',
      is_verified: true,
      claim_status: 'CLAIMED',
    },
    escalation_summary: {
      internal_escalation_status: 'IN_REVIEW',
      internal_escalation_level: 'LEVEL_1',
      officer_assignment_status: 'UNDER_INVESTIGATION',
      officer_current_level: 2,
    },
  },
  original_evidence: {
    report_id: 42,
    title: 'Suspected spoilage in paneer curry',
    description: 'Sour odor and visible greenish specks on delivery.',
    image_url: null,
    location_lat: null,
    location_lng: null,
    reported_by: { id: 5, full_name: 'Kiran Patel', role: 'CUSTOMER' },
    report_created_at: '2026-12-01T09:00:00Z',
    report_submitted_at: '2026-12-01T09:05:00Z',
    submitted_at_status: 'recorded',
  },
  ai_assessment: {
    available: true,
    id: 8,
    status: 'COMPLETED',
    risk: 'HIGH',
    confidence: 0.86,
    concerns: ['spoilage_indicator'],
    message: 'Preliminary visual signs consistent with spoilage indicators.',
    model_name: 'mobilenetv3-small-foodguard',
    model_version: '1.0.0',
    analyzed_at: '2026-12-01T09:06:00Z',
    preliminary_notice:
      'Preliminary visual assessment only; this output is not proof of contamination, a laboratory result, or a food safety certification.',
  },
  human_reviews: [
    {
      id: 3,
      decision: 'SUBSTANTIATED',
      decision_label: 'Substantiated',
      remarks: 'Verified visual signs match customer submission.',
      reviewer: { id: 2, full_name: 'Asha Rao', role: 'REVIEWER' },
      complaint_id: 19,
      created_at: '2026-12-01T10:15:00Z',
    },
  ],
  complaint: {
    id: 19,
    title: 'Paneer spoilage complaint',
    description: 'Severe sour smell upon opening.',
    category: 'SPOILAGE',
    priority: 'HIGH',
    status: 'RESOLVED',
    original_language: 'en',
    resolution_notes: 'Batch discarded and kitchen inspected.',
    submitted_at: '2026-12-01T09:10:00Z',
    updated_at: '2026-12-01T12:00:00Z',
    resolved_at: '2026-12-01T12:00:00Z',
    customer: { id: 5, full_name: 'Kiran Patel', role: 'CUSTOMER' },
  },
  restaurant_responses: [
    {
      id: 4,
      owner: { id: 9, full_name: 'Ramesh Owner', role: 'RESTAURANT_USER' },
      response_text: 'Batch discarded and refrigerator repaired.',
      submitted_at: '2026-12-01T10:30:00Z',
      updated_at: '2026-12-01T10:30:00Z',
    },
  ],
  escalations: {
    internal_escalations: [
      {
        id: 2,
        escalation_level: 'LEVEL_1',
        status: 'IN_REVIEW',
        reason: 'Follow-up kitchen audit required.',
        resolution_notes: '',
        created_by: { id: 2, full_name: 'Asha Rao', role: 'REVIEWER' },
        assigned_to: { id: 1, full_name: 'Admin Lead', role: 'ADMIN' },
        created_at: '2026-12-01T09:30:00Z',
        updated_at: '2026-12-01T09:30:00Z',
        resolved_at: null,
      },
    ],
    officer_assignment: {
      id: 6,
      status: 'UNDER_INVESTIGATION',
      is_active: true,
      current_level_order: 2,
      current_level_name: 'District Officer',
      officer: {
        id: 11,
        designation: 'District FSO',
        jurisdiction: 'Hyderabad Central',
        user: { id: 12, full_name: 'Officer Verma', role: 'REVIEWER' },
      },
      assigned_at: '2026-12-01T09:40:00Z',
      deadline_at: '2026-12-03T09:40:00Z',
      hold_reason: '',
      investigation_notes: 'On-site inspection conducted.',
      action_taken: 'Refrigerator calibrated.',
      resolved_at: null,
    },
    officer_assignments: [],
    escalation_events: [
      {
        id: 8,
        from_level: 1,
        from_level_name: 'Mandal Officer',
        to_level: 2,
        to_level_name: 'District Officer',
        from_officer_designation: 'Mandal FSO',
        to_officer_designation: 'District FSO',
        trigger: 'ADMINISTRATIVE',
        reason: 'District review requested.',
        performed_by: { id: 1, full_name: 'Admin Lead', role: 'ADMIN' },
        deadline_exceeded_at: null,
        created_at: '2026-12-01T09:40:00Z',
      },
    ],
  },
  timeline: [
    {
      event_id: 'legacy:report_created:42',
      source: 'legacy_reconstructed',
      is_reconstructed: true,
      event_type: 'REPORT_RECORD_CREATED',
      summary: 'Food report record created.',
      actor: { id: 5, full_name: 'Kiran Patel', role: 'CUSTOMER' },
      actor_role: 'CUSTOMER',
      metadata: {},
      timestamp: '2026-12-01T09:00:00Z',
    },
    {
      event_id: 'audit:15',
      source: 'audit_event',
      is_reconstructed: false,
      event_type: 'REPORT_SUBMITTED',
      summary: 'Food safety report submitted for review.',
      actor: { id: 5, full_name: 'Kiran Patel', role: 'CUSTOMER' },
      actor_role: 'CUSTOMER',
      metadata: {},
      timestamp: '2026-12-01T09:05:00Z',
    },
  ],
  final_resolution: {
    is_resolved: true,
    final_status: 'RESOLVED',
    resolution_notes: 'Batch discarded and kitchen inspected.',
    resolved_at: '2026-12-01T12:00:00Z',
    resolved_by: { id: 2, full_name: 'Asha Rao', role: 'REVIEWER' },
    accountability_source: 'explicit_complaint_resolved_by',
  },
}

function renderWorkspace(route = '/reviewer/investigations/reports/42') {
  const client = createTestQueryClient()
  return render(
    <QueryClientProvider client={client}>
      <LanguageProvider>
        <MemoryRouter initialEntries={[route]}>
          <Routes>
            <Route
              path="/reviewer/investigations/reports/:reportId"
              element={
                <RoleGuard allow={['REVIEWER', 'ADMIN']}>
                  <InvestigationWorkspace />
                </RoleGuard>
              }
            />
            <Route
              path="/reviewer/investigations/complaints/:complaintId"
              element={
                <RoleGuard allow={['REVIEWER', 'ADMIN']}>
                  <InvestigationWorkspace />
                </RoleGuard>
              }
            />
            <Route path="/dashboard" element={<div>Customer Home</div>} />
            <Route path="/restaurant" element={<div>Restaurant Home</div>} />
          </Routes>
        </MemoryRouter>
      </LanguageProvider>
    </QueryClientProvider>,
  )
}

describe('InvestigationWorkspace', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    currentRole = 'REVIEWER'
  })

  it('renders loading skeleton while fetching investigation data', () => {
    mockGetByReport.mockReturnValue({ isLoading: true, isError: false, data: undefined, refetch: vi.fn() })
    renderWorkspace()
    expect(screen.getByTestId('investigation-loading')).toBeInTheDocument()
  })

  it('renders error state on API failure', () => {
    mockGetByReport.mockReturnValue({ isLoading: false, isError: true, data: undefined, refetch: vi.fn() })
    renderWorkspace()
    expect(screen.getByText('Could not load investigation workspace details.')).toBeInTheDocument()
  })

  it('renders all investigation sections, timeline tags, AI notice, and resolved_by accountability', () => {
    mockGetByReport.mockReturnValue({ isLoading: false, isError: false, data: FULL_PAYLOAD, refetch: vi.fn() })
    renderWorkspace()

    expect(screen.getByText('INV-RPT-42')).toBeInTheDocument()
    expect(screen.getByText('Suspected spoilage in paneer curry')).toBeInTheDocument()
    expect(screen.getByText(/Sour odor and visible greenish specks/i)).toBeInTheDocument()
    expect(screen.getByText(/86\.0%/)).toBeInTheDocument()
    expect(screen.getByText(/not proof of contamination/i)).toBeInTheDocument()
    expect(screen.getByText('Batch discarded and refrigerator repaired.')).toBeInTheDocument()
    expect(screen.getByText('District review requested.')).toBeInTheDocument()
    expect(screen.getByText('Legacy Reconstructed')).toBeInTheDocument()
    expect(screen.getByText('Recorded Audit Event')).toBeInTheDocument()
    expect(screen.getAllByText('Asha Rao (REVIEWER)').length).toBeGreaterThanOrEqual(2)
  })

  it('renders honest unavailable AI state and legacy submitted_at notice when absent', () => {
    const partialPayload: InvestigationWorkspacePayload = {
      ...FULL_PAYLOAD,
      original_evidence: {
        ...FULL_PAYLOAD.original_evidence,
        report_submitted_at: null,
        submitted_at_status: 'unavailable_legacy_record',
      },
      ai_assessment: {
        available: false,
        status: null,
        risk: null,
        confidence: null,
        concerns: [],
        message: '',
        model_name: null,
        model_version: null,
        analyzed_at: null,
        preliminary_notice: 'Not executed.',
      },
      final_resolution: {
        ...FULL_PAYLOAD.final_resolution,
        resolved_by: null,
        accountability_source: 'unavailable_legacy_record',
      },
    }
    mockGetByReport.mockReturnValue({ isLoading: false, isError: false, data: partialPayload, refetch: vi.fn() })
    renderWorkspace()

    expect(
      screen.getByText('Submission timestamp unavailable (legacy record before tracking)'),
    ).toBeInTheDocument()
    expect(
      screen.getByText('Preliminary AI visual assessment is pending or unavailable for this report.'),
    ).toBeInTheDocument()
    expect(
      screen.getByText('Unavailable (recorded prior to actor audit tracking)'),
    ).toBeInTheDocument()
  })

  it('submits an independent human review finding', async () => {
    const user = userEvent.setup()
    mockCreateReview.mockResolvedValue({ id: 9 })
    mockGetByReport.mockReturnValue({ isLoading: false, isError: false, data: FULL_PAYLOAD, refetch: vi.fn() })

    renderWorkspace()
    const remarksInput = screen.getByLabelText(/Reviewer Remarks/i)
    await user.type(remarksInput, 'Follow-up lab swab recommended.')
    await user.click(screen.getByRole('button', { name: 'Record Human Review' }))

    await waitFor(() => {
      expect(mockCreateReview).toHaveBeenCalledWith({
        decision: 'SUBSTANTIATED',
        remarks: 'Follow-up lab swab recommended.',
        complaint_id: 19,
      })
    })
  })

  it('redirects CUSTOMER and RESTAURANT_USER away from protected investigation route', () => {
    currentRole = 'CUSTOMER'
    renderWorkspace()
    expect(screen.getByText('Customer Home')).toBeInTheDocument()

    currentRole = 'RESTAURANT_USER'
    renderWorkspace()
    expect(screen.getByText('Restaurant Home')).toBeInTheDocument()
  })
})

