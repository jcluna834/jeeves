import { useEffect, useRef, useState } from 'react'

import {
  useConfig,
  useReceipts,
  useRefreshAll,
  useReviewQueue,
  useSummary,
  useTransactions,
} from './api/hooks'
import { Drawer } from './components/Drawer'
import { MatchDetail } from './components/MatchDetail'
import { ReceiptPanel } from './components/ReceiptPanel'
import { ReceiptsGrid } from './components/ReceiptsGrid'
import { ReviewQueue } from './components/ReviewQueue'
import { StatCards } from './components/StatCards'
import { TransactionsTable } from './components/TransactionsTable'
import { UploadPanel } from './components/UploadPanel'
import { Spinner } from './components/ui'
import { formatDate } from './lib/format'

type Tab = 'dashboard' | 'review' | 'receipts'
type Panel = { kind: 'match'; id: number } | { kind: 'receipt'; id: number } | null

export default function App() {
  const [tab, setTab] = useState<Tab>('dashboard')
  const [panel, setPanel] = useState<Panel>(null)

  const config = useConfig()
  const summary = useSummary()
  const transactions = useTransactions()
  const receipts = useReceipts()
  const queue = useReviewQueue()
  const refreshAll = useRefreshAll()

  // When background extraction finishes, refresh everything derived from it.
  const processing = receipts.data?.filter((r) => r.status === 'processing').length ?? 0
  const wasProcessing = useRef(false)
  useEffect(() => {
    if (wasProcessing.current && processing === 0) void refreshAll()
    wasProcessing.current = processing > 0
  }, [processing, refreshAll])

  if (config.isError || summary.isError) {
    return (
      <div className="mx-auto max-w-lg px-6 py-24 text-center">
        <p className="text-lg font-semibold">Cannot reach the API</p>
        <p className="mt-2 text-sm text-slate-500">
          Start the backend with <code>make dev</code> and reload this page.
        </p>
      </div>
    )
  }
  if (!config.data || !summary.data) {
    return (
      <div className="flex h-screen items-center justify-center text-slate-400">
        <Spinner className="size-8" />
      </div>
    )
  }

  const cfg = config.data
  const reviewCount = queue.data?.length ?? 0
  const tabs: { id: Tab; label: string; count?: number }[] = [
    { id: 'dashboard', label: 'Dashboard' },
    { id: 'review', label: 'Review queue', count: reviewCount },
    { id: 'receipts', label: 'Receipts', count: receipts.data?.length },
  ]

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-4">
          <div>
            <h1 className="text-lg font-semibold text-slate-900">Receipt Reconciler</h1>
            <p className="text-xs text-slate-500">
              Corporate-card charges matched to employee receipts · as of {formatDate(cfg.as_of_date)}
            </p>
          </div>
          <div className="flex items-center gap-3">
            {processing > 0 && (
              <span className="inline-flex items-center gap-2 text-xs text-sky-700">
                <Spinner className="size-3" /> Extracting {processing} receipt(s)…
              </span>
            )}
            <span
              className={`rounded-full px-2.5 py-1 text-xs font-medium ring-1 ring-inset ${
                cfg.demo_mode
                  ? 'bg-amber-50 text-amber-800 ring-amber-600/30'
                  : 'bg-emerald-50 text-emerald-700 ring-emerald-600/20'
              }`}
            >
              {cfg.demo_mode ? 'Demo mode · cached extractions' : `Live · ${cfg.extractor}`}
            </span>
          </div>
        </div>
        <nav className="mx-auto flex max-w-7xl gap-1 px-6">
          {tabs.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`border-b-2 px-3 py-2.5 text-sm font-medium transition-colors ${
                tab === t.id
                  ? 'border-indigo-600 text-indigo-700'
                  : 'border-transparent text-slate-500 hover:text-slate-800'
              }`}
            >
              {t.label}
              {t.count ? (
                <span
                  className={`ml-2 rounded-full px-1.5 py-0.5 text-xs ${
                    t.id === 'review' ? 'bg-amber-100 text-amber-800' : 'bg-slate-100 text-slate-600'
                  }`}
                >
                  {t.count}
                </span>
              ) : null}
            </button>
          ))}
        </nav>
      </header>

      <main className="mx-auto max-w-7xl space-y-6 px-6 py-6">
        {tab === 'dashboard' && (
          <>
            <StatCards
              summary={summary.data}
              missingAfterDays={cfg.missing_receipt_after_days}
              onOpenReview={() => setTab('review')}
              onOpenReceipts={() => setTab('receipts')}
            />
            <UploadPanel config={cfg} />
            <TransactionsTable
              transactions={transactions.data ?? []}
              onOpenMatch={(id) => setPanel({ kind: 'match', id })}
            />
          </>
        )}
        {tab === 'review' && <ReviewQueue autoMatchThreshold={cfg.auto_match_threshold} />}
        {tab === 'receipts' && (
          <ReceiptsGrid
            receipts={receipts.data ?? []}
            onOpen={(r) =>
              setPanel(r.match_id ? { kind: 'match', id: r.match_id } : { kind: 'receipt', id: r.id })
            }
          />
        )}
      </main>

      {panel && (
        <Drawer title={panel.kind === 'match' ? 'Match details' : 'Receipt'} onClose={() => setPanel(null)}>
          {panel.kind === 'match' ? (
            <MatchDetail
              matchId={panel.id}
              autoMatchThreshold={cfg.auto_match_threshold}
              onDecided={() => setPanel(null)}
            />
          ) : (
            <ReceiptPanel receiptId={panel.id} onAssigned={(id) => setPanel({ kind: 'match', id })} />
          )}
        </Drawer>
      )}
    </div>
  )
}
