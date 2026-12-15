import { api } from '../api/client'
import { useApiMutation, useMatch } from '../api/hooks'
import type { Match, MatchStatus, Receipt } from '../api/types'
import { formatDate, formatMoney } from '../lib/format'
import { useNotice } from '../lib/noticeContext'
import { receiptKey } from '../lib/receipt'
import { ReceiptFields } from './ReceiptFields'
import { Button, Spinner } from './ui'

const SIGNALS = [
  { key: 'amount', label: 'Amount', weight: 0.5 },
  { key: 'merchant', label: 'Merchant', weight: 0.3 },
  { key: 'date', label: 'Date', weight: 0.2 },
] as const

const matchStatus: Record<MatchStatus, { label: string; className: string }> = {
  auto_matched: { label: 'Auto-matched', className: 'bg-emerald-50 text-emerald-700' },
  needs_review: { label: 'Needs review', className: 'bg-amber-50 text-amber-800' },
  confirmed: { label: 'Confirmed by a reviewer', className: 'bg-emerald-50 text-emerald-700' },
  rejected: { label: 'Rejected', className: 'bg-rose-50 text-rose-700' },
}

function barColor(score: number) {
  if (score >= 0.9) return 'bg-emerald-500'
  if (score >= 0.6) return 'bg-amber-400'
  return 'bg-rose-500'
}

export function ReceiptImage({ receipt }: { receipt: Receipt }) {
  return (
    <a
      href={receipt.file_url}
      target="_blank"
      rel="noreferrer"
      className="block overflow-auto rounded-lg bg-slate-100 p-3 ring-1 ring-slate-200"
      title="Open full size"
    >
      {receipt.file_name.toLowerCase().endsWith('.pdf') ? (
        <p className="py-12 text-center text-sm text-slate-600">PDF receipt · open ↗</p>
      ) : (
        <img src={receipt.file_url} alt={receipt.file_name} className="mx-auto max-h-[480px] w-auto" />
      )}
    </a>
  )
}

function ScoreBreakdown({ match }: { match: Match }) {
  return (
    <div className="space-y-3">
      {SIGNALS.map(({ key, label, weight }) => {
        const score = match.breakdown[key] ?? 0
        const reason = match.reasons.find((r) => r.startsWith(`${label}:`))?.slice(label.length + 2)
        return (
          <div key={key}>
            <div className="flex items-baseline justify-between text-sm">
              <span className="font-medium text-slate-700">
                {label} <span className="text-xs font-normal text-slate-400">weight {weight * 100}%</span>
              </span>
              <span className="tabular-nums text-slate-600">{Math.round(score * 100)}%</span>
            </div>
            <div className="mt-1 h-1.5 rounded-full bg-slate-100">
              <div className={`h-full rounded-full ${barColor(score)}`} style={{ width: `${score * 100}%` }} />
            </div>
            {reason && <p className="mt-1 text-xs text-slate-500">{reason}</p>}
          </div>
        )
      })}
    </div>
  )
}

function Comparison({ match }: { match: Match }) {
  const { receipt, transaction: txn } = match
  const rows = [
    ['Merchant', receipt.merchant ?? '—', txn.merchant],
    ['Date', formatDate(receipt.purchase_date), formatDate(txn.posted_date)],
    ['Amount', formatMoney(receipt.total, receipt.currency), formatMoney(txn.amount, txn.currency)],
  ]
  return (
    <table className="w-full text-sm">
      <thead className="text-left text-xs text-slate-500">
        <tr>
          <th className="pb-1 font-medium" />
          <th className="pb-1 font-medium">Receipt</th>
          <th className="pb-1 font-medium">Card charge · {txn.cardholder}</th>
        </tr>
      </thead>
      <tbody>
        {rows.map(([label, a, b]) => (
          <tr key={label} className="border-t border-slate-100">
            <td className="py-1.5 pr-3 text-slate-500">{label}</td>
            <td className="py-1.5 pr-3 font-medium text-slate-800">{a}</td>
            <td className="py-1.5 font-mono text-xs text-slate-800">{b}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

interface Props {
  matchId: number
  autoMatchThreshold: number
  /** Called after confirm/reject, e.g. to move to the next item in the queue. */
  onDecided?: () => void
}

export function MatchDetail({ matchId, autoMatchThreshold, onDecided }: Props) {
  const notify = useNotice()
  const { data: match, isLoading } = useMatch(matchId)
  const confirm = useApiMutation(api.confirm, () => {
    notify('Match confirmed', 'success')
    onDecided?.()
  })
  const reject = useApiMutation(api.reject, () => {
    notify('Match rejected: this pair will not be proposed again', 'info')
    onDecided?.()
  })

  if (isLoading || !match) {
    return (
      <div className="flex h-64 items-center justify-center text-slate-400">
        <Spinner className="size-6" />
      </div>
    )
  }

  const status = matchStatus[match.status]
  const busy = confirm.isPending || reject.isPending
  const open = match.status === 'needs_review' || match.status === 'auto_matched'

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <div className="space-y-4">
        <ReceiptImage receipt={match.receipt} />
        <ReceiptFields key={receiptKey(match.receipt)} receipt={match.receipt} />
      </div>

      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${status.className}`}>
              {status.label}
            </span>
            <p className="mt-2 text-2xl font-semibold text-slate-900 tabular-nums">
              Match score {match.score.toFixed(2)}
              <span className="ml-2 text-sm font-normal text-slate-500">
                auto-match at {autoMatchThreshold.toFixed(2)}
              </span>
            </p>
          </div>
          {open && (
            <div className="flex gap-2">
              <Button variant="danger" disabled={busy} onClick={() => reject.mutate(match.id)}>
                Not a match
              </Button>
              <Button variant="primary" disabled={busy} onClick={() => confirm.mutate(match.id)}>
                Confirm match
              </Button>
            </div>
          )}
          {match.status === 'confirmed' && (
            <Button variant="ghost" disabled={busy} onClick={() => reject.mutate(match.id)}>
              Undo: reject
            </Button>
          )}
        </div>

        {match.status === 'needs_review' && match.blockers.length > 0 && (
          <div className="rounded-lg bg-amber-50 p-3 ring-1 ring-amber-200">
            <p className="text-sm font-semibold text-amber-900">Why this was not matched automatically</p>
            <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-amber-900">
              {match.blockers.map((b) => (
                <li key={b}>{b.charAt(0).toUpperCase() + b.slice(1)}</li>
              ))}
            </ul>
          </div>
        )}

        <Comparison match={match} />
        <ScoreBreakdown match={match} />
        {match.reasons[0] === 'Assigned manually by a reviewer' && (
          <p className="text-xs text-slate-500">Assigned manually by a reviewer.</p>
        )}
      </div>
    </div>
  )
}
