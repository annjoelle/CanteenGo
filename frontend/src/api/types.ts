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
  error: { code: string; message: string; details?: unknown }
}

export interface MenuQuery {
  q?: string
  category?: string
  stall?: number
}

// --- Milestone 2: sign-up, ordering, staff ---

export type OrderStatus = 'placed' | 'preparing' | 'ready' | 'collected' | 'cancelled'

export interface SignupRequest {
  email: string
  password: string
  display_name: string
  student_number: string
  course?: string | null
}

export interface PickupSlot {
  id: number
  starts_at: string
  label: string
  capacity: number
  remaining: number
  available: boolean
}

export interface CheckoutRequest {
  stall_id: number
  slot_id: number
  items: { menu_item_id: number; quantity: number; unit_price: string }[]
  submission_key: string
}

export interface OrderStall {
  id: number
  slug: string
  name: string
  counter_label: string
  landmark: string
}

export interface OrderLine {
  menu_item_id: number | null
  item_name: string
  unit_price: string
  quantity: number
  line_total: string
}

export interface OrderSummary {
  id: number
  reference: string
  status: OrderStatus
  stall: OrderStall
  pickup_at: string
  pickup_label: string
  total: string
  item_count: number
  cancel_reason: string | null
  created_at: string
}

export interface StatusEvent {
  from_status: OrderStatus | null
  to_status: OrderStatus
  reason: string | null
  at: string
}

export interface OrderDetail extends OrderSummary {
  lines: OrderLine[]
  events: StatusEvent[]
  pickup_token: string | null
  pickup_code: string | null
  replayed: boolean
}

export interface StaffOrder extends OrderSummary {
  customer_name: string
  lines: OrderLine[]
}

export interface PickupScanResult {
  result: 'collected' | 'not_ready'
  message: string
  order: StaffOrder
}
