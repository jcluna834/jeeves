import { useState } from 'react'

import { api } from '../api/client'
import { useApiMutation, useReceipts, useTransactions } from '../api/hooks'
import type { Receipt, Transaction } from '../api/types'
import { formatDate, formatMoney } from '../lib/format'
import { useNotice } from '../lib/noticeContext'
import { receiptKey } from '../lib/receipt'
import { ReceiptImage } from './MatchDetail'
import { ReceiptFields } from './ReceiptFields'
import { Button, StatusBadge } from './ui'

/** Charges still waiting for a receipt, closest amount first (a hint, not a decision). */
function candidates(receipt: Receipt, transactions: Transaction[]) {
  const total = Number(receipt.total ?? 0)
  const open = transactions.filter((t) => t.status === 'missing' || t.status === 'pending')
  return open.sort((a, b) => {
    const da = a.currency === receipt.currency ? Math.abs(Number(a.amount) - total) : Infinity
    const db = b.currency === receipt.currency ? Math.abs(Number(b.amount) - total) : Infinity
    return da - db
  })
}

/** A receipt without a match: inspect it, fix its data, retry it, or assign it by hand. */
export function ReceiptPanel({ receiptId, onAssigned }: { receiptId: number; onAssigned: (matchId: number) => void }) {
  const notify = useNotice()
  const { data: receipts = [] } = useReceipts()
  const { data: transactions = [] } = useTransactions()
  const [transactionId, setTransactionId] = useState<number | null>(null)

  const assign = useApiMutation(
    ({ receipt, txn }: { receipt: number; txn: number }) => api.assign(receipt, txn),
    (match) => {
      notify('Receipt assigned to the charge', 'success')
      onAssigned(match.id)
    },
  )
  const retry = useApiMutation(api.retry, () => notify('Extraction restarted', 'info'))

  const receipt = receipts.find((r) => r.id === receiptId)
  if (!receipt) return null
  const options = candidates(receipt, transactions)
  const chosen = transactionId ?? options[0]?.id ?? null

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <ReceiptImage receipt={receipt} />
      <div className="space-y-5">
        <div>
          <StatusBadge status={receipt.status} />
          <p className="mt-2 text-xl font-semibold text-slate-900">{receipt.merchant ?? receipt.file_name}</p>
          <p className="text-sm text-slate-500">{receipt.file_name}</p>
        </div>

        {receipt.status === 'failed' && (
          <div className="rounded-lg bg-rose-50 p-3 text-sm text-rose-800 ring-1 ring-rose-200">
            <p>{receipt.error}</p>
            <Button className="mt-2" onClick={() => retry.mutate(receipt.id)} disabled={retry.isPending}>
              Retry extraction
            </Button>
          </div>
        )}

        {receipt.status !== 'failed' && receipt.status !== 'processing' && (
          <ReceiptFields key={receiptKey(receipt)} receipt={receipt} />
        )}

        {(receipt.status === 'unmatched' || receipt.status === 'incomplete') && (
          <div className="rounded-lg bg-violet-50 p-4 ring-1 ring-violet-200">
            <p className="text-sm font-semibold text-violet-900">No card charge fits this receipt</p>
            <p className="mt-1 text-xs text-violet-800">
              It may have been paid with a personal card. If you know which charge it belongs to,
              assign it manually.
            </p>
            {options.length > 0 ? (
              <div className="mt-3 flex gap-2">
                <select
                  className="min-w-0 flex-1 rounded-md border border-violet-300 bg-white px-2 py-2 text-sm"
                  value={chosen ?? ''}
                  onChange={(e) => setTransactionId(Number(e.target.value))}
                >
                  {options.map((t) => (
                    <option key={t.id} value={t.id}>
                      {formatDate(t.posted_date)} · {t.merchant} · {formatMoney(t.amount, t.currency)} · {t.cardholder}
                    </option>
                  ))}
                </select>
                <Button
                  variant="primary"
                  disabled={chosen === null || assign.isPending}
                  onClick={() => chosen !== null && assign.mutate({ receipt: receipt.id, txn: chosen })}
                >
                  Assign
                </Button>
              </div>
            ) : (
              <p className="mt-2 text-xs text-violet-800">Every charge already has a receipt.</p>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
