import type { Summary } from '../api/types'
import { formatMoney, formatPct } from '../lib/format'
import { Card } from './ui'

interface Props {
  summary: Summary
  missingAfterDays: number
  onOpenReview: () => void
  onOpenReceipts: () => void
}

function Stat({
  label,
  value,
  detail,
  accent,
  onClick,
}: {
  label: string
  value: string | number
  detail: string
  accent: string
  onClick?: () => void
}) {
  const body = (
    <>
      <p className="text-sm text-slate-500">{label}</p>
      <p className={`mt-1 text-3xl font-semibold tabular-nums ${accent}`}>{value}</p>
      <p className="mt-1 text-xs text-slate-500">{detail}</p>
    </>
  )
  return (
    <Card className="p-4">
      {onClick ? (
        <button type="button" onClick={onClick} className="w-full text-left">
          {body}
        </button>
      ) : (
        body
      )}
    </Card>
  )
}

export function StatCards({ summary, missingAfterDays, onOpenReview, onOpenReceipts }: Props) {
  const txn = summary.transactions.by_status
  const receipts = summary.receipts.by_status
  const { spend } = summary

  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-5">
      <Card className="p-4 xl:col-span-2">
        <p className="text-sm text-slate-500">Spend reconciled</p>
        <p className="mt-1 text-3xl font-semibold text-slate-900 tabular-nums">
          {formatPct(spend.reconciled_pct)}
        </p>
        <div className="mt-3 h-2 overflow-hidden rounded-full bg-slate-100">
          <div
            className="h-full rounded-full bg-emerald-500 transition-all duration-700"
            style={{ width: formatPct(spend.reconciled_pct) }}
          />
        </div>
        <p className="mt-2 text-xs text-slate-500">
          {formatMoney(spend.reconciled, spend.currency)} of {formatMoney(spend.total, spend.currency)}{' '}
          backed by a receipt · {txn.matched ?? 0} of {summary.transactions.total} charges
        </p>
      </Card>
      <Stat
        label="Needs review"
        value={txn.needs_review ?? 0}
        detail="Proposed matches a person should check"
        accent="text-amber-600"
        onClick={onOpenReview}
      />
      <Stat
        label="Missing receipts"
        value={txn.missing ?? 0}
        detail={`Over ${missingAfterDays} days old · ${txn.pending ?? 0} more still in time`}
        accent="text-rose-600"
      />
      <Stat
        label="Receipts without a charge"
        value={(receipts.unmatched ?? 0) + (receipts.incomplete ?? 0) + (receipts.failed ?? 0)}
        detail="Paid personally, or need a manual match"
        accent="text-violet-600"
        onClick={onOpenReceipts}
      />
    </div>
  )
}
