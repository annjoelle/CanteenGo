const GLYPH: Record<string, string> = { 'sweet-tooth': '🍧', 'snack-corner': '🥟', 'brew-and-go': '☕' }

export function StallGlyph({ slug, size = 'md' }: { slug: string; size?: 'md' | 'lg' }) {
  return (
    <span className={`glyph glyph--${size}`} aria-hidden="true">
      {GLYPH[slug] ?? '🍽️'}
    </span>
  )
}
