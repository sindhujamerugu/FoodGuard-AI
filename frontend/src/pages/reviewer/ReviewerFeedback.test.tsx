import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import ReviewerFeedback from './ReviewerFeedback'
import { LanguageProvider } from '@/i18n/LanguageContext'
import { createTestQueryClient } from '@/test/testUtils'
import type { Feedback } from '@/types/feedback'

const mockUseFeedback = vi.fn()
const mockMutateAsync = vi.fn()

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

vi.mock('@/hooks/useFeedback', () => ({
  useFeedback: () => mockUseFeedback(),
  useModerateFeedback: () => ({ mutateAsync: mockMutateAsync }),
}))

const pendingFeedback: Feedback = {
  id: 31,
  complaint: { id: 12, title: 'Food contamination', status: 'RESOLVED', category: 'HYGIENE' },
  customer: { id: 4, email: 'customer@example.com', first_name: 'Asha', last_name: 'Rao' },
  rating: 4,
  comments: 'The issue was addressed.',
  original_language: 'en',
  moderation_status: 'PENDING',
  created_at: '2026-02-01T00:00:00Z',
  updated_at: '2026-02-01T00:00:00Z',
}

function renderPage() {
  return render(
    <QueryClientProvider client={createTestQueryClient()}>
      <MemoryRouter>
        <LanguageProvider>
          <ReviewerFeedback />
        </LanguageProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('ReviewerFeedback', () => {
  it('submits the moderation decision and internal note', async () => {
    mockUseFeedback.mockReturnValue({
      data: [pendingFeedback],
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
    })
    mockMutateAsync.mockResolvedValue(pendingFeedback)

    renderPage()
    fireEvent.change(screen.getByLabelText('Moderation note (internal)'), {
      target: { value: 'Verified during review.' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Approve and publish' }))

    await waitFor(() => {
      expect(mockMutateAsync).toHaveBeenCalledWith({
        id: 31,
        payload: {
          moderation_status: 'APPROVED',
          moderation_note: 'Verified during review.',
        },
      })
    })
    expect(await screen.findByRole('status')).toHaveTextContent('Feedback moderation saved.')
  })

  it('keeps already moderated feedback read-only', () => {
    mockUseFeedback.mockReturnValue({
      data: [{ ...pendingFeedback, moderation_status: 'APPROVED' }],
      isLoading: false,
      isError: false,
      refetch: vi.fn(),
    })

    renderPage()

    expect(screen.queryByRole('button', { name: 'Approve and publish' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Reject' })).not.toBeInTheDocument()
  })
})
