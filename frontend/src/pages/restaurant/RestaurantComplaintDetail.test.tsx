import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import RestaurantComplaintDetail from './RestaurantComplaintDetail'
import { LanguageProvider } from '@/i18n/LanguageContext'
import { createTestQueryClient } from '@/test/testUtils'

const mockUseComplaint = vi.fn()
const mockMutateAsync = vi.fn()

vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({
    user: {
      id: 20,
      email: 'owner@foodguard.ai',
      first_name: 'Owner',
      last_name: 'User',
      phone: '',
      role: 'RESTAURANT_USER',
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
  }),
}))

vi.mock('@/hooks/useComplaints', () => ({
  useComplaint: (...args: unknown[]) => mockUseComplaint(...args),
  useSubmitComplaintResponse: () => ({
    mutateAsync: mockMutateAsync,
    isPending: false,
  }),
}))

function renderDetail() {
  return render(
    <QueryClientProvider client={createTestQueryClient()}>
      <LanguageProvider>
        <MemoryRouter initialEntries={['/restaurant/complaints/11']}>
          <Routes>
            <Route path="/restaurant/complaints/:id" element={<RestaurantComplaintDetail />} />
          </Routes>
        </MemoryRouter>
      </LanguageProvider>
    </QueryClientProvider>,
  )
}

describe('RestaurantComplaintDetail', () => {
  it('displays permitted complaint details, response history, and submits corrective action', async () => {
    mockMutateAsync.mockResolvedValue({
      id: 2,
      complaint: 11,
      responder: { id: 20, first_name: 'Owner', last_name: 'User', role: 'RESTAURANT_USER' },
      response_text: 'Batch discarded immediately.',
      corrective_action: 'Sanitized storage',
      created_at: '2026-02-02T12:00:00Z',
      updated_at: '2026-02-02T12:00:00Z',
    })

    mockUseComplaint.mockReturnValue({
      data: {
        id: 11,
        food_report: { id: 101, title: 'Paneer Dish', status: 'SUBMITTED' },
        restaurant: { id: 1, name: 'Spice Garden', city: 'Chennai', state: 'Tamil Nadu' },
        title: 'Sour Paneer Dish',
        description: 'Paneer smelled sour.',
        category: 'SPOILAGE',
        original_language: 'en',
        status: 'UNDER_REVIEW',
        priority: 'HIGH',
        resolution_notes: '',
        submitted_at: '2026-02-01T10:00:00Z',
        updated_at: '2026-02-01T10:00:00Z',
        resolved_at: null,
        responses: [
          {
            id: 1,
            complaint: 11,
            responder: { id: 20, first_name: 'Owner', last_name: 'User', role: 'RESTAURANT_USER' },
            response_text: 'Initial inspection started.',
            corrective_action: 'Checked refrigerator temperature.',
            created_at: '2026-02-01T12:00:00Z',
            updated_at: '2026-02-01T12:00:00Z',
          },
        ],
      },
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
    })

    renderDetail()

    expect(screen.getByText('Sour Paneer Dish')).toBeInTheDocument()
    expect(screen.getByText('Initial inspection started.')).toBeInTheDocument()
    expect(screen.getByText('Checked refrigerator temperature.')).toBeInTheDocument()
    expect(screen.getByText(/customer contact details, gps location/i)).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText(/official response/i), {
      target: { value: 'Batch discarded immediately.' },
    })
    fireEvent.change(screen.getByLabelText(/corrective action taken/i), {
      target: { value: 'Sanitized storage' },
    })
    fireEvent.click(screen.getByRole('button', { name: /submit response/i }))

    await waitFor(() => {
      expect(mockMutateAsync).toHaveBeenCalledWith({
        response_text: 'Batch discarded immediately.',
        corrective_action: 'Sanitized storage',
      })
    })
    expect(screen.getByText('Response and corrective action recorded.')).toBeInTheDocument()
  })
})
