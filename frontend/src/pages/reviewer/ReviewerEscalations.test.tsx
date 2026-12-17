import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import ReviewerEscalations from './ReviewerEscalations'
import { LanguageProvider } from '@/i18n/LanguageContext'
import { createTestQueryClient } from '@/test/testUtils'
import type { Escalation } from '@/types/escalation'

const mockUseEscalations = vi.fn()
const mockRunSlaCheck = vi.fn()
const mockUpdateEscalation = vi.fn()

vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({
    user: {
      id: 8,
      email: 'reviewer@example.com',
      first_name: 'Ravi',
      last_name: 'Reviewer',
      phone: '',
      role: 'REVIEWER',
      preferred_language: 'en',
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

vi.mock('@/hooks/useEscalations', () => ({
  useEscalations: () => mockUseEscalations(),
  useRunSlaCheck: () => ({ mutateAsync: mockRunSlaCheck, isPending: false }),
  useStaffUsers: () => ({
    data: [{ id: 9, email: 'reviewer2@example.com', first_name: 'Mina', last_name: 'Review', role: 'REVIEWER' }],
    isError: false,
  }),
  useUpdateEscalation: () => ({ mutateAsync: mockUpdateEscalation, isPending: false }),
}))

const escalation: Escalation = {
  id: 17,
  complaint: {
    id: 29,
    title: 'Food quality concern',
    status: 'UNDER_REVIEW',
    category: 'HYGIENE',
    priority: 'HIGH',
    submitted_at: '2026-02-01T00:00:00Z',
    sla_deadline_at: '2026-02-02T00:00:00Z',
    is_overdue: true,
    sla_status: 'OVERDUE',
  },
  created_by: null,
  assigned_to: { id: 8, email: 'reviewer@example.com', first_name: 'Ravi', last_name: 'Reviewer', role: 'REVIEWER' },
  escalation_level: 'LEVEL_1',
  reason: 'SLA deadline exceeded.',
  original_language: 'en',
  status: 'PENDING',
  resolution_notes: '',
  is_auto_escalated: true,
  sla_breached_at: '2026-02-02T00:00:00Z',
  last_auto_escalated_at: '2026-02-02T00:00:00Z',
  created_at: '2026-02-02T00:00:00Z',
  updated_at: '2026-02-02T00:00:00Z',
  resolved_at: null,
  history: [],
}

function renderPage() {
  return render(
    <QueryClientProvider client={createTestQueryClient()}>
      <MemoryRouter>
        <LanguageProvider>
          <ReviewerEscalations />
        </LanguageProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('ReviewerEscalations', () => {
  it('runs the SLA cycle and displays the actual scheduler result', async () => {
    mockUseEscalations.mockReturnValue({
      data: [escalation],
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
    })
    mockRunSlaCheck.mockResolvedValue({
      skipped_lock_held: false,
      officers: { checked: 1, escalated: 1, final_level: 0, skipped: 0, errors: 0 },
      complaints: { checked: 1, overdue: 1, escalated: 1, stepped_up: 1, skipped: 0, errors: 0 },
    })

    renderPage()
    fireEvent.click(screen.getByRole('button', { name: 'Run SLA Check Now' }))

    await waitFor(() => {
      expect(mockRunSlaCheck).toHaveBeenCalledOnce()
    })
    expect(await screen.findByRole('status')).toHaveTextContent(
      'SLA check complete: 2 new auto-escalations, 1 stepped up.',
    )
  })

  it('saves a valid escalation status transition and reassignment', async () => {
    mockUseEscalations.mockReturnValue({
      data: [escalation],
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
    })
    mockUpdateEscalation.mockResolvedValue({ ...escalation, status: 'IN_REVIEW' })

    renderPage()
    fireEvent.click(screen.getByText('Manage'))
    fireEvent.change(screen.getByLabelText('Status'), { target: { value: 'IN_REVIEW' } })
    fireEvent.change(screen.getByLabelText('Reassign Authority'), { target: { value: '9' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save Changes' }))

    await waitFor(() => {
      expect(mockUpdateEscalation).toHaveBeenCalledWith({
        status: 'IN_REVIEW',
        escalation_level: 'LEVEL_1',
        assigned_to: 9,
        resolution_notes: '',
      })
    })
  })
})
