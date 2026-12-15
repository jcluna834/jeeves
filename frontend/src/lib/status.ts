import type { ReceiptStatus, TransactionStatus } from '../api/types'

export type AnyStatus = TransactionStatus | ReceiptStatus

export const statusStyle: Record<AnyStatus, { label: string; className: string }> = {
  matched: { label: 'Matched', className: 'bg-emerald-50 text-emerald-700 ring-emerald-600/20' },
  needs_review: { label: 'Needs review', className: 'bg-amber-50 text-amber-800 ring-amber-600/30' },
  missing: { label: 'Missing receipt', className: 'bg-rose-50 text-rose-700 ring-rose-600/20' },
  pending: { label: 'Awaiting receipt', className: 'bg-slate-50 text-slate-600 ring-slate-500/20' },
  processing: { label: 'Extracting…', className: 'bg-sky-50 text-sky-700 ring-sky-600/20' },
  failed: { label: 'Extraction failed', className: 'bg-rose-50 text-rose-700 ring-rose-600/20' },
  incomplete: { label: 'Incomplete data', className: 'bg-orange-50 text-orange-700 ring-orange-600/20' },
  unmatched: { label: 'No matching charge', className: 'bg-violet-50 text-violet-700 ring-violet-600/20' },
}

export function statusLabel(status: AnyStatus) {
  return statusStyle[status].label
}
