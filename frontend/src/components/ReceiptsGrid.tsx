import type { Receipt } from '../api/types'
import { formatDate, formatMoney } from '../lib/format'
import { Card, SectionTitle, StatusBadge } from './ui'

// Receipts that need a person first, then the rest.
const ORDER = ['failed', 'incomplete', 'unmatched', 'needs_review', 'processing', 'matched']

interface Props {
  receipts: Receipt[]
  onOpen: (receipt: Receipt) => void
}

export function ReceiptsGrid({ receipts, onOpen }: Props) {
  const sorted = [...receipts].sort((a, b) => ORDER.indexOf(a.status) - ORDER.indexOf(b.status))

  if (receipts.length === 0) {
    return (
      <Card className="px-6 py-16 text-center">
        <p className="text-lg font-semibold text-slate-800">No receipts yet</p>
        <p className="mt-1 text-sm text-slate-500">
          Upload receipts or load the samples from the dashboard.
        </p>
      </Card>
    )
  }

  return (
    <section>
      <SectionTitle>{receipts.length} receipts</SectionTitle>
      <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-4">
        {sorted.map((r) => (
          <button key={r.id} type="button" onClick={() => onOpen(r)} className="text-left">
            <Card className="overflow-hidden transition-shadow hover:shadow-md">
              <div className="h-40 overflow-hidden bg-slate-100">
                {r.file_name.toLowerCase().endsWith('.pdf') ? (
                  <div className="flex h-full items-center justify-center text-sm text-slate-500">PDF</div>
                ) : (
                  <img src={r.file_url} alt="" className="w-full object-cover object-top" loading="lazy" />
                )}
              </div>
              <div className="space-y-1.5 p-3">
                <StatusBadge status={r.status} />
                <p className="truncate text-sm font-medium text-slate-800">{r.merchant ?? r.file_name}</p>
                <p className="text-xs text-slate-500 tabular-nums">
                  {formatMoney(r.total, r.currency)} · {formatDate(r.purchase_date)}
                </p>
              </div>
            </Card>
          </button>
        ))}
      </div>
    </section>
  )
}
