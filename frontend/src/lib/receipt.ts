import type { Receipt } from '../api/types'

/** Remount editable fields when the stored values change, so drafts start fresh. */
export function receiptKey(r: Receipt) {
  return [r.id, r.merchant, r.purchase_date, r.total, r.currency].join('|')
}
