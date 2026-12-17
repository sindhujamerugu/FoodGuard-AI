import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { RestaurantRatingSummary } from './RestaurantRatingSummary'
import { LanguageProvider } from '@/i18n/LanguageContext'
import type { RestaurantRating } from '@/types/feedback'

const mockUseRestaurantRating = vi.fn()

vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({
    user: null,
    isLoading: false,
    isAuthenticated: false,
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
    updateUser: vi.fn(),
  }),
}))

vi.mock('@/hooks/useFeedback', () => ({
  useRestaurantRating: (restaurantId: number) => mockUseRestaurantRating(restaurantId),
}))

function renderSummary() {
  return render(
    <LanguageProvider>
      <RestaurantRatingSummary restaurantId={22} />
    </LanguageProvider>,
  )
}

describe('RestaurantRatingSummary', () => {
  it('renders only the aggregate supplied by the approved-rating API', () => {
    const rating: RestaurantRating = {
      restaurant_id: 22,
      restaurant_name: 'Sample Restaurant',
      average_rating: 4.5,
      total_ratings: 2,
      distribution: { '1': 0, '2': 0, '3': 0, '4': 1, '5': 1 },
      has_ratings: true,
    }
    mockUseRestaurantRating.mockReturnValue({
      data: rating,
      isLoading: false,
      isError: false,
    })

    renderSummary()

    expect(screen.getByText('4.5')).toBeInTheDocument()
    expect(screen.getByText('2 approved ratings')).toBeInTheDocument()
    expect(mockUseRestaurantRating).toHaveBeenCalledWith(22)
  })

  it('shows an explicit empty state when there are no approved ratings', () => {
    mockUseRestaurantRating.mockReturnValue({
      data: {
        restaurant_id: 22,
        restaurant_name: 'Sample Restaurant',
        average_rating: null,
        total_ratings: 0,
        distribution: { '1': 0, '2': 0, '3': 0, '4': 0, '5': 0 },
        has_ratings: false,
      },
      isLoading: false,
      isError: false,
    })

    renderSummary()

    expect(screen.getByText('No approved ratings yet.')).toBeInTheDocument()
  })
})
