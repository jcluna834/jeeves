/**
 * COP is written the Colombian way, without cents: "COP 185.000".
 * Other currencies keep two decimals: "USD 96.00".
 */
export function formatMoney(amount: string | null | undefined, currency: string | null | undefined) {
  if (amount === null || amount === undefined) return '—'
  const number = Number(amount)
  const wholePesos = currency === 'COP' && Number.isInteger(number)
  const value = number.toLocaleString(wholePesos ? 'es-CO' : 'en-US', {
    minimumFractionDigits: wholePesos ? 0 : 2,
    maximumFractionDigits: wholePesos ? 0 : 2,
  })
  return currency ? `${currency} ${value}` : value
}

/** "2026-12-04" -> "Dec 4, 2026", parsed as a calendar date (no timezone shifts). */
export function formatDate(isoDate: string | null | undefined) {
  if (!isoDate) return '—'
  const [year, month, day] = isoDate.slice(0, 10).split('-').map(Number)
  return new Date(year, month - 1, day).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
}

export function formatPct(value: number) {
  return `${Math.round(value * 100)}%`
}

export const LOW_CONFIDENCE = 0.6
