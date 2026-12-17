import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import RestaurantDashboard from './RestaurantDashboard'
import { LanguageProvider } from '@/i18n/LanguageContext'
import { createTestQueryClient } from '@/test/testUtils'
import type { Complaint } from '@/types/complaint'
import type { Restaurant } from '@/types/restaurant'

const mockUseRestaurants = vi.fn()
const mockUseComplaints = vi.fn()
const mockClaimMutateAsync = vi.fn()

const FAKE_OWNER = {
  id: 20,
  email: 'owner@foodguard.ai',
  first_name: 'Owner',
  last_name: 'User',
  phone: '',
  role: 'RESTAURANT_USER' as const,
  preferred_language: 'en' as const,
  is_active: true,
  date_joined: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}

vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({
    user: FAKE_OWNER,
    isLoading: false,
    isAuthenticated: true,
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
  }),
}))

vi.mock('@/hooks/useRestaurants', () => ({
  useRestaurants: () => mockUseRestaurants(),
  useClaimRestaurant: () => ({ mutateAsync: mockClaimMutateAsync, isPending: false }),
}))

vi.mock('@/hooks/useComplaints', () => ({
  useComplaints: () => mockUseComplaints(),
}))

function fakeRestaurant(id: number, name: string, is_verified = true): Restaurant {
  return {
    id,
    name,
    description: '',
    address: '1 Main St',
    city: 'Chennai',
    state: 'Tamil Nadu',
    pincode: '600001',
    contact_phone: '',
    contact_email: '',
    owner: { id: 20, email: 'owner@foodguard.ai', first_name: 'Owner', last_name: 'User' },
    is_verified,
    claim_status: 'CLAIMED',
    claimed_by: null,
    is_active: true,
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
  }
}

function fakeComplaint(id: number, status: Complaint['status'], title: string): Complaint {
  return {
    id,
    food_report: { id: 100 + id, title: 'Paneer Dish', status: 'SUBMITTED' },
    restaurant: { id: 1, name: 'Spice Garden', city: 'Chennai', state: 'Tamil Nadu' },
    title,
    description: 'Spoiled item',
    category: 'SPOILAGE',
    original_language: 'en',
    status,
    priority: 'HIGH',
    resolution_notes: '',
    submitted_at: '2026-02-01T10:00:00Z',
    updated_at: '2026-02-01T10:00:00Z',
    resolved_at: null,
    responses: [],
  }
}

function renderDashboard() {
  return render(
    <QueryClientProvider client={createTestQueryClient()}>
      <LanguageProvider>
        <MemoryRouter>
          <RestaurantDashboard />
        </MemoryRouter>
      </LanguageProvider>
    </QueryClientProvider>,
  )
}

describe('RestaurantDashboard', () => {
  it('renders owned verified restaurants and complaints section with filters', () => {
    mockUseRestaurants.mockReturnValue({
      data: [fakeRestaurant(1, 'Spice Garden', true)],
      isLoading: false,
      isError: false,
      isSuccess: true,
      refetch: vi.fn(),
    })
    mockUseComplaints.mockReturnValue({
      data: [
        fakeComplaint(11, 'UNDER_REVIEW', 'Sour Paneer Curry'),
        fakeComplaint(12, 'RESOLVED', 'Resolved Soup Issue'),
      ],
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
    })

    renderDashboard()

    expect(screen.getByText('Verified Restaurant Complaints')).toBeInTheDocument()
    expect(screen.getByText('Sour Paneer Curry')).toBeInTheDocument()
    expect(screen.getByText('Resolved Soup Issue')).toBeInTheDocument()
    expect(screen.getAllByRole('link', { name: /view & respond/i })[0]).toHaveAttribute(
      'href',
      '/restaurant/complaints/11',
    )

    fireEvent.click(screen.getByRole('button', { name: 'Resolved' }))
    expect(screen.queryByText('Sour Paneer Curry')).not.toBeInTheDocument()
    expect(screen.getByText('Resolved Soup Issue')).toBeInTheDocument()
  })

  it('shows unverified verification notice when owner has no verified restaurant', () => {
    mockUseRestaurants.mockReturnValue({
      data: [fakeRestaurant(2, 'Pending Cafe', false)],
      isLoading: false,
      isError: false,
      isSuccess: true,
      refetch: vi.fn(),
    })
    mockUseComplaints.mockReturnValue({
      data: [],
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
    })

    renderDashboard()

    expect(
      screen.getByText(/complaints are only visible after a reviewer verifies your restaurant ownership/i),
    ).toBeInTheDocument()
  })
})
