import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { investigationsApi } from '@/api/investigations'
import { queryKeys } from '@/lib/queryKeys'
import type { InvestigationReviewCreatePayload } from '@/types/investigation'

export function useInvestigationByReport(reportId: number, enabled = true) {
  return useQuery({
    queryKey: queryKeys.investigations.byReport(reportId),
    queryFn: () => investigationsApi.getByReportId(reportId),
    enabled: enabled && Number.isFinite(reportId) && reportId > 0,
  })
}

export function useInvestigationByComplaint(complaintId: number, enabled = true) {
  return useQuery({
    queryKey: queryKeys.investigations.byComplaint(complaintId),
    queryFn: () => investigationsApi.getByComplaintId(complaintId),
    enabled: enabled && Number.isFinite(complaintId) && complaintId > 0,
  })
}

export function useCreateInvestigationReview(reportId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: InvestigationReviewCreatePayload) =>
      investigationsApi.createReview(reportId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.investigations.all })
    },
  })
}

