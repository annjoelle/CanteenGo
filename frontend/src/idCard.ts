/**
 * Reads sign-up details from the QR code on a USTP ID card.
 *
 * Confirmed format (sample from the team, Dec 2026), fields separated by runs of spaces:
 *   "FIRST NAME M. SURNAME    2026300001    BSCS"
 *   name                      10-digit ID   course code
 *
 * Returns null when the text doesn't match, so the student types their details instead.
 * Every value stays editable before the account is created.
 */
export interface IdCardDetails {
  name: string
  studentNumber: string
  course: string | null
}

const USTP_QR = /^\s*(.+?)\s{2,}(\d{10})(?:\s{2,}(.+?))?\s*$/
// Fallback for scanners that collapse whitespace: the 10-digit ID is the only long digit run.
const LOOSE = /^\s*([^\d]+?)\s+(\d{10})(?:\s+(.+?))?\s*$/

/** "FIRST NAME M. SURNAME" -> "First Name M. Surname" */
function titleCase(name: string): string {
  return name
    .toLowerCase()
    .replace(/\s+/g, ' ')
    .replace(/(^|[\s'-])(\p{L})/gu, (_m, sep: string, ch: string) => sep + ch.toUpperCase())
}

export function parseIdCardQr(text: string): IdCardDetails | null {
  const m = text.replace(/\t/g, '    ').match(USTP_QR) ?? text.match(LOOSE)
  if (!m) return null
  return { name: titleCase(m[1].trim()), studentNumber: m[2], course: m[3]?.trim() || null }
}
