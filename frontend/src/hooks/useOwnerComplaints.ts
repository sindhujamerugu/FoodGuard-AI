import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ownerComplaintsApi } from '@/api/ownerComplaints'
import { queryKeys } from '@/lib/queryKeys'
import type { ComplaintResponsePayload } from '@/types/ownerComplaint'

export function useOwnerComplaints(params?: { status?: string; search?: string }) {
  return useQuery({
    queryKey: params
      ? [...queryKeys.ownerComplaints.all, params]
      : queryKeys.ownerComplaints.all,
    queryFn: () => ownerComplaintsApi.list(params),
  })
}

export function useOwnerComplaint(id: number) {
  return useQuery({
    queryKey: queryKeys.ownerComplaints.detail(id),
    queryFn: () => ownerComplaintsApi.get(id),
    enabled: Number.isFinite(id) && id > 0,
  })
}

export function useSubmitComplaintResponse(complaintId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: ComplaintResponsePayload) =>
      ownerComplaintsApi.submitResponse(complaintId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.ownerComplaints.detail(complaintId) })
      void queryClient.invalidateQueries({ queryKey: queryKeys.ownerComplaints.all })
      void queryClient.invalidateQueries({ queryKey: queryKeys.investigations.all })
    },
  })
}

export function useUpdateComplaintResponse(complaintId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: Partial<ComplaintResponsePayload>) =>
      ownerComplaintsApi.updateResponse(complaintId, payload),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.ownerComplaints.detail(complaintId) })
      void queryClient.invalidateQueries({ queryKey: queryKeys.investigations.all })
    },
  })
}
