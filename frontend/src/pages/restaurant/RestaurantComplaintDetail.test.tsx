import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import RestaurantComplaintDetail from './RestaurantComplaintDetail'
import { Topbar } from '@/components/layout/Topbar'
import { LanguageProvider } from '@/i18n/LanguageContext'
import { createTestQueryClient } from '@/test/testUtils'
import type { UserRole } from '@/types/user'

const mockUseOwnerComplaint = vi.fn()
let currentRole: UserRole = 'RESTAURANT_USER'

vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({
    user: {
      id: 9,
      email: 'owner@example.com',
      first_name: 'Owner',
      last_name: 'Test',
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

vi.mock('@/hooks/useOwnerComplaints', () => ({
  useOwnerComplaint: (id: number) => mockUseOwnerComplaint(id),
  useSubmitComplaintResponse: () => ({ mutateAsync: vi.fn(), isPending: false }),
  useUpdateComplaintResponse: () => ({ mutateAsync: vi.fn(), isPending: false }),
}))

vi.mock('@/hooks/useNotifications', () => ({
  useNotifications: () => ({ data: [], isLoading: false }),
}))

describe('H4 & H5 — RestaurantComplaintDetail and Role-Aware Notification Routing', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    currentRole = 'RESTAURANT_USER'
  })

  it('H4: renders restaurant complaint detail and locks response form when CLOSED', () => {
    mockUseOwnerComplaint.mockReturnValue({
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
      data: {
        id: 14,
        food_report: {
          id: 3,
          title: 'Cold soup',
          status: 'CLOSED',
          created_at: '2026-12-01T09:00:00Z',
          image: null,
        },
        restaurant: { id: 1, name: 'Test Kitchen', city: 'Hyd', state: 'TS' },
        customer_first_name: 'Anita',
        title: 'Soup served cold',
        description: 'Dish arrived lukewarm.',
        category: 'FOOD_QUALITY',
        status: 'CLOSED',
        submitted_at: '2026-12-01T10:00:00Z',
        updated_at: '2026-12-01T12:00:00Z',
        resolved_at: '2026-12-01T12:00:00Z',
        owner_response: {
          id: 5,
          response_text: 'Replaced immediately.',
          submitted_at: '2026-12-01T10:30:00Z',
          updated_at: '2026-12-01T10:30:00Z',
        },
      },
    })

    const client = createTestQueryClient()
    render(
      <QueryClientProvider client={client}>
        <LanguageProvider>
          <MemoryRouter initialEntries={['/restaurant/complaints/14']}>
            <Routes>
              <Route path="/restaurant/complaints/:id" element={<RestaurantComplaintDetail />} />
            </Routes>
          </MemoryRouter>
        </LanguageProvider>
      </QueryClientProvider>,
    )

    expect(screen.getByText('Soup served cold')).toBeInTheDocument()
    expect(screen.getByText('Replaced immediately.')).toBeInTheDocument()
    expect(
      screen.getByText('This complaint is closed. Responses are no longer accepted.'),
    ).toBeInTheDocument()
  })

  it('H5: Topbar bell navigates RESTAURANT_USER to /restaurant/notifications and REVIEWER to /notifications', async () => {
    const user = userEvent.setup()
    const client = createTestQueryClient()

    currentRole = 'RESTAURANT_USER'
    const { unmount } = render(
      <QueryClientProvider client={client}>
        <LanguageProvider>
          <MemoryRouter initialEntries={['/restaurant']}>
            <Topbar title="Dashboard" onMenuClick={vi.fn()} />
            <Routes>
              <Route path="/restaurant" element={<div>Restaurant Home</div>} />
              <Route path="/restaurant/notifications" element={<div>Owner Notifications</div>} />
            </Routes>
          </MemoryRouter>
        </LanguageProvider>
      </QueryClientProvider>,
    )
    await user.click(screen.getByRole('button', { name: /notifications/i }))
    expect(screen.getByText('Owner Notifications')).toBeInTheDocument()
    unmount()

    currentRole = 'REVIEWER'
    render(
      <QueryClientProvider client={client}>
        <LanguageProvider>
          <MemoryRouter initialEntries={['/reviewer']}>
            <Topbar title="Dashboard" onMenuClick={vi.fn()} />
            <Routes>
              <Route path="/reviewer" element={<div>Reviewer Home</div>} />
              <Route path="/notifications" element={<div>Staff Notifications</div>} />
            </Routes>
          </MemoryRouter>
        </LanguageProvider>
      </QueryClientProvider>,
    )
    await user.click(screen.getByRole('button', { name: /notifications/i }))
    expect(screen.getByText('Staff Notifications')).toBeInTheDocument()
  })
})

