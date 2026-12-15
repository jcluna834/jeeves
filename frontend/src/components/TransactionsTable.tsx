import { useState } from 'react'

import type { Transaction, TransactionStatus } from '../api/types'
import { formatDate, formatMoney } from '../lib/format'
import { statusLabel } from '../lib/status'
import { Card, SectionTitle, StatusBadge } from './ui'

const FILTERS: TransactionStatus[] = ['needs_review', 'missing', 'pending', 'matched']

interface Props {
  transactions: Transaction[]
  onOpenMatch: (matchId: number) => void
}

export function TransactionsTable({ transactions, onOpenMatch }: Props) {
  const [filter, setFilter] = useState<TransactionStatus | null>(null)
  const counts = Object.fromEntries(
    FILTERS.map((s) => [s, transactions.filter((t) => t.status === s).length]),
  )
  const rows = filter ? transactions.filter((t) => t.status === filter) : transactions

  const chip = (value: TransactionStatus | null, label: string, count: number) => (
    <button
      key={label}
      type="button"
      onClick={() => setFilter(value)}
      className={`rounded-full px-3 py-1 text-xs font-medium transition-colors ${
        filter === value ? 'bg-slate-900 text-white' : 'bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-100'
      }`}
    >
      {label} <span className="tabular-nums opacity-70">{count}</span>
    </button>
  )

  return (
    <section>
      <SectionTitle
        action={
          <div className="flex flex-wrap gap-2">
            {chip(null, 'All', transactions.length)}
            {FILTERS.map((s) => chip(s, statusLabel(s), counts[s]))}
          </div>
        }
      >
        Card transactions
      </SectionTitle>
      <Card className="overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-left text-xs text-slate-500">
            <tr>
              <th className="px-4 py-2.5 font-medium">Posted</th>
              <th className="px-4 py-2.5 font-medium">Statement description</th>
              <th className="px-4 py-2.5 font-medium">Cardholder</th>
              <th className="px-4 py-2.5 text-right font-medium">Amount</th>
              <th className="px-4 py-2.5 font-medium">Status</th>
              <th className="px-4 py-2.5" />
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.map((t) => (
              <tr
                key={t.id}
                onClick={() => t.match_id && onOpenMatch(t.match_id)}
                className={t.match_id ? 'cursor-pointer hover:bg-slate-50' : ''}
              >
                <td className="px-4 py-2.5 whitespace-nowrap text-slate-500">{formatDate(t.posted_date)}</td>
                <td className="px-4 py-2.5 font-mono text-xs text-slate-800">{t.merchant}</td>
                <td className="px-4 py-2.5 text-slate-600">{t.cardholder}</td>
                <td className="px-4 py-2.5 text-right whitespace-nowrap tabular-nums">
                  {formatMoney(t.amount, t.currency)}
                </td>
                <td className="px-4 py-2.5">
                  <StatusBadge status={t.status} />
                </td>
                <td className="px-4 py-2.5 text-right text-xs font-medium text-indigo-600">
                  {t.match_id ? 'View match →' : ''}
                </td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                  No transactions here.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </Card>
    </section>
  )
}
