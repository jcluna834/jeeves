import { useState } from 'react'

import { useReviewQueue } from '../api/hooks'
import { formatMoney } from '../lib/format'
import { MatchDetail } from './MatchDetail'
import { Card, SectionTitle, Spinner } from './ui'

export function ReviewQueue({ autoMatchThreshold }: { autoMatchThreshold: number }) {
  const { data: queue = [], isLoading } = useReviewQueue()
  const [selectedId, setSelectedId] = useState<number | null>(null)

  // Keep the selection valid as items leave the queue: default to the first one.
  const selected = queue.find((m) => m.id === selectedId) ?? queue[0]

  if (isLoading) {
    return (
      <div className="flex h-64 items-center justify-center text-slate-400">
        <Spinner className="size-6" />
      </div>
    )
  }

  if (queue.length === 0) {
    return (
      <Card className="px-6 py-16 text-center">
        <p className="text-lg font-semibold text-slate-800">All caught up</p>
        <p className="mt-1 text-sm text-slate-500">
          No proposed matches need a human decision right now.
        </p>
      </Card>
    )
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[18rem_minmax(0,1fr)]">
      <aside>
        <SectionTitle>{queue.length} to review</SectionTitle>
        <div className="space-y-2">
          {queue.map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => setSelectedId(m.id)}
              className={`w-full rounded-lg p-3 text-left ring-1 transition-colors ${
                m.id === selected?.id
                  ? 'bg-indigo-50 ring-indigo-300'
                  : 'bg-white ring-slate-200 hover:bg-slate-50'
              }`}
            >
              <div className="flex items-baseline justify-between gap-2">
                <span className="truncate text-sm font-medium text-slate-800">
                  {m.receipt.merchant ?? m.receipt.file_name}
                </span>
                <span className="text-xs text-slate-500 tabular-nums">{m.score.toFixed(2)}</span>
              </div>
              <p className="mt-0.5 text-xs text-slate-500 tabular-nums">
                {formatMoney(m.transaction.amount, m.transaction.currency)} · {m.transaction.cardholder}
              </p>
              <p className="mt-1 line-clamp-2 text-xs text-amber-700">
                {m.blockers[m.blockers.length - 1]}
              </p>
            </button>
          ))}
        </div>
      </aside>

      <Card className="p-5">
        {selected && (
          <MatchDetail key={selected.id} matchId={selected.id} autoMatchThreshold={autoMatchThreshold} />
        )}
      </Card>
    </div>
  )
}
