import { http } from '@/lib/http'
import type {
  InvestigationHumanReview,
  InvestigationReviewCreatePayload,
  InvestigationWorkspacePayload,
} from '@/types/investigation'

export const investigationsApi = {
  async getByReportId(reportId: number): Promise<InvestigationWorkspacePayload> {
    const { data } = await http.get<InvestigationWorkspacePayload>(
      `/api/v1/investigations/reports/${reportId}/`,
    )
    return data
  },

  async getByComplaintId(complaintId: number): Promise<InvestigationWorkspacePayload> {
    const { data } = await http.get<InvestigationWorkspacePayload>(
      `/api/v1/investigations/complaints/${complaintId}/`,
    )
    return data
  },

  async createReview(
    reportId: number,
    payload: InvestigationReviewCreatePayload,
  ): Promise<InvestigationHumanReview> {
    const { data } = await http.post<InvestigationHumanReview>(
      `/api/v1/investigations/reports/${reportId}/reviews/`,
      payload,
    )
    return data
  },
}

