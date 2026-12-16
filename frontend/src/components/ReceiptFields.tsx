import { useState } from 'react'

import { api } from '../api/client'
import { useApiMutation } from '../api/hooks'
import type { Receipt, ReceiptPatch } from '../api/types'
import { formatDate, formatMoney } from '../lib/format'
import { useNotice } from '../lib/noticeContext'
import { Button, ConfidenceDot } from './ui'

const CURRENCIES = ['COP', 'USD', 'MXN', 'EUR']

function Row({ label, value, confidence }: { label: string; value: string; confidence?: number }) {
  return (
    <div className="flex items-center justify-between gap-4 py-1.5 text-sm">
      <dt className="text-slate-500">{label}</dt>
      <dd className="flex items-center gap-2 text-right font-medium text-slate-800">
        {value}
        <ConfidenceDot value={confidence} />
      </dd>
    </div>
  )
}

/** Extracted data with per-field confidence; reviewers can correct it in place. */
export function ReceiptFields({ receipt }: { receipt: Receipt }) {
  const notify = useNotice()
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState({
    merchant: receipt.merchant ?? '',
    purchase_date: receipt.purchase_date ?? '',
    total: receipt.total ?? '',
    currency: receipt.currency ?? 'COP',
  })
  const save = useApiMutation(
    (patch: ReceiptPatch) => api.correctReceipt(receipt.id, patch),
    (updated) => {
      setEditing(false)
      notify(
        updated.status === 'matched' ? 'Saved: the receipt now matches a charge' : 'Saved and re-checked',
        'success',
      )
    },
  )
  const conf = receipt.confidence

  if (editing) {
    const patch: ReceiptPatch = {}
    if (draft.merchant !== (receipt.merchant ?? '')) patch.merchant = draft.merchant
    if (draft.purchase_date !== (receipt.purchase_date ?? '')) patch.purchase_date = draft.purchase_date
    if (draft.total !== (receipt.total ?? '')) patch.total = draft.total
    if (draft.currency !== (receipt.currency ?? '')) patch.currency = draft.currency
    const input = 'w-full rounded-md border border-slate-300 px-2 py-1.5 text-sm focus:border-indigo-500 focus:outline-none'

    return (
      <form
        className="space-y-3"
        onSubmit={(e) => {
          e.preventDefault()
          save.mutate(patch)
        }}
      >
        <label className="block text-xs text-slate-500">
          Merchant
          <input className={input} value={draft.merchant} onChange={(e) => setDraft({ ...draft, merchant: e.target.value })} />
        </label>
        <div className="grid grid-cols-3 gap-2">
          <label className="col-span-1 block text-xs text-slate-500">
            Date
            <input type="date" className={input} value={draft.purchase_date} onChange={(e) => setDraft({ ...draft, purchase_date: e.target.value })} />
          </label>
          <label className="block text-xs text-slate-500">
            Total
            <input inputMode="decimal" className={input} value={draft.total} onChange={(e) => setDraft({ ...draft, total: e.target.value })} />
          </label>
          <label className="block text-xs text-slate-500">
            Currency
            <select className={input} value={draft.currency} onChange={(e) => setDraft({ ...draft, currency: e.target.value })}>
              {CURRENCIES.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </label>
        </div>
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setEditing(false)}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" disabled={save.isPending || Object.keys(patch).length === 0}>
            Save and re-check
          </Button>
        </div>
      </form>
    )
  }

  return (
    <div>
      <dl className="divide-y divide-slate-100">
        <Row label="Merchant" value={receipt.merchant ?? '—'} confidence={conf.merchant} />
        <Row label="Date" value={formatDate(receipt.purchase_date)} confidence={conf.purchase_date} />
        <Row label="Total" value={formatMoney(receipt.total, receipt.currency)} confidence={conf.total} />
        {receipt.subtotal && <Row label="Subtotal" value={formatMoney(receipt.subtotal, receipt.currency)} />}
        {receipt.tax && <Row label="Tax" value={formatMoney(receipt.tax, receipt.currency)} />}
        <Row label="Tip" value={receipt.tip ? formatMoney(receipt.tip, receipt.currency) : 'Not on receipt'} />
        <Row label="Category" value={receipt.category ?? '—'} />
      </dl>
      {receipt.warnings.length > 0 && (
        <ul className="mt-2 space-y-1 text-xs text-orange-700">
          {receipt.warnings.map((w) => (
            <li key={w}>⚠ {w}</li>
          ))}
        </ul>
      )}
      <div className="mt-2 flex items-center justify-between text-xs text-slate-500">
        <span>
          {receipt.edited_by_user ? 'Corrected by a reviewer' : `Extracted by ${receipt.extractor ?? '—'}`}
        </span>
        {receipt.status !== 'processing' && receipt.status !== 'failed' && (
          <button type="button" className="font-medium text-indigo-600 hover:underline" onClick={() => setEditing(true)}>
            Correct fields
          </button>
        )}
      </div>
    </div>
  )
}
