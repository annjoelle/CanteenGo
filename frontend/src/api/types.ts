// Shapes returned by the FastAPI backend (see /api/docs).

export type StallStatus = 'open' | 'closed' | 'paused'

export interface Region {
  x: number
  y: number
  w: number
  h: number
}

export interface Stall {
  id: number
  slug: string
  name: string
  tagline: string | null
  counter_label: string
  landmark: string
  opens_at: string
  closes_at: string
  status: StallStatus
  status_label: string
  accepting_orders: boolean
  region: Region
  photo_url: string | null
  photo_alt: string | null
  item_count: number
}

export interface Category {
  id: number
  slug: string
  name: string
}

export interface StallRef {
  id: number
  slug: string
  name: string
  counter_label: string
}

export interface MenuItem {
  id: number
  name: string
  description: string | null
  price: string // decimal string, e.g. "50.00"
  is_available: boolean
  image_url: string | null
  category: Category
  stall: StallRef
}

export interface StallDetail extends Stall {
  menu: MenuItem[]
}

export interface User {
  id: number
  email: string
  display_name: string
  role: 'customer' | 'staff'
  stalls: { id: number; slug: string; name: string }[]
}

export interface SessionResponse {
  user: User
  csrf_token?: string | null
}

export interface ApiErrorBody {
  error: { code: string; message: string; details?: { field: string; message: string }[] | null }
}

export interface MenuQuery {
  q?: string
  category?: string
  stall?: number
}
