export const queryKeys = {
  reports: {
    all: ['reports'] as const,
    detail: (id: number) => ['reports', id] as const,
  },
  complaints: {
    all: ['complaints'] as const,
    detail: (id: number) => ['complaints', id] as const,
  },
  ownerComplaints: {
    all: ['owner-complaints'] as const,
    detail: (id: number) => ['owner-complaints', id] as const,
    response: (id: number) => ['owner-complaints', id, 'response'] as const,
  },
  restaurants: {
    all: ['restaurants'] as const,
    detail: (id: number) => ['restaurants', id] as const,
  },
  aiAnalysis: {
    detail: (reportId: number) => ['ai-analysis', reportId] as const,
  },
  analytics: {
    summary: ['analytics', 'summary'] as const,
  },
  escalations: {
    all: ['escalations'] as const,
    detail: (id: number) => ['escalations', id] as const,
  },
  notifications: {
    all: ['notifications'] as const,
  },
  feedback: {
    all:    ['feedback'] as const,
    detail: (id: number) => ['feedback', id] as const,
    restaurantRating: (restaurantId: number) => ['restaurant-rating', restaurantId] as const,
  },
  auth: {
    profile: ['auth', 'profile'] as const,
  },
  investigations: {
    all: ['investigations'] as const,
    byReport: (reportId: number) => ['investigations', 'report', reportId] as const,
    byComplaint: (complaintId: number) => ['investigations', 'complaint', complaintId] as const,
  },
}
