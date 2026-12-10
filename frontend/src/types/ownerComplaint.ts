import type { ComplaintStatus } from './complaint'
import type { RestaurantMinimal } from './restaurant'

export interface OwnerComplaintFoodReport {
  id: number
  title: string
  status: string
  created_at: string
  image: string | null
}

export interface OwnerComplaintResponse {
  id: number
  response_text: string
  submitted_at: string
  updated_at: string
}

export interface OwnerComplaint {
  id: number
  food_report: OwnerComplaintFoodReport
  restaurant: RestaurantMinimal
  customer_first_name: string
  title: string
  description: string
  category: string
  status: ComplaintStatus
  submitted_at: string
  updated_at: string
  resolved_at: string | null
  owner_response: OwnerComplaintResponse | null
}

export interface ComplaintResponsePayload {
  response_text: string
}
