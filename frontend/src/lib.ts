const peso = new Intl.NumberFormat('en-PH', { style: 'currency', currency: 'PHP', minimumFractionDigits: 2 })

export function formatPeso(value: string | number): string {
  return peso.format(typeof value === 'string' ? Number(value) : value)
}

/** "07:00" -> "7:00 AM" */
export function formatClock(hhmm: string): string {
  const [h, m] = hhmm.split(':').map(Number)
  return `${h % 12 || 12}:${String(m).padStart(2, '0')} ${h < 12 ? 'AM' : 'PM'}`
}

const CATEGORY_GLYPH: Record<string, string> = { meals: '🍛', snacks: '🥟', drinks: '🥤', desserts: '🍧' }

export function categoryGlyph(slug: string): string {
  return CATEGORY_GLYPH[slug] ?? '🍽️'
}
