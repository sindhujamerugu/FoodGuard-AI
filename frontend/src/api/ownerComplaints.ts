import { http } from '@/lib/http'
import type { OwnerComplaint, OwnerComplaintResponse, ComplaintResponsePayload } from '@/types/ownerComplaint'

const BASE = '/restaurant-complaints'

export const ownerComplaintsApi = {
  list: (params?: { status?: string; search?: string }) =>
    http.get<OwnerComplaint[]>(`${BASE}/`, { params }).then((r) => r.data),

  get: (id: number) =>
    http.get<OwnerComplaint>(`${BASE}/${id}/`).then((r) => r.data),

  submitResponse: (id: number, payload: ComplaintResponsePayload) =>
    http.post<OwnerComplaintResponse>(`${BASE}/${id}/respond/`, payload).then((r) => r.data),

  updateResponse: (id: number, payload: Partial<ComplaintResponsePayload>) =>
    http.patch<OwnerComplaintResponse>(`${BASE}/${id}/respond/`, payload).then((r) => r.data),
}
