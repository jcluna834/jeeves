import { useRef, useState, type DragEvent } from 'react'

import { api } from '../api/client'
import { useApiMutation } from '../api/hooks'
import type { AppConfig, UploadResult } from '../api/types'
import { useNotice } from '../lib/noticeContext'
import { Button, Card, Spinner } from './ui'

const ACCEPT = 'image/png,image/jpeg,image/webp,application/pdf'

function describe(result: UploadResult) {
  const parts = [`${result.receipts.length} receipt(s) uploaded`]
  if (result.duplicates) parts.push(`${result.duplicates} already uploaded`)
  if (result.rejected.length) parts.push(`${result.rejected.length} rejected`)
  return parts.join(' · ')
}

export function UploadPanel({ config }: { config: AppConfig }) {
  const notify = useNotice()
  const input = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)

  const onUploaded = (result: UploadResult) => {
    notify(describe(result), result.rejected.length ? 'error' : 'success')
    result.rejected.forEach((reason) => notify(reason, 'error'))
  }
  const upload = useApiMutation(api.upload, onUploaded)
  const loadSamples = useApiMutation(api.loadSamples, onUploaded)
  const reset = useApiMutation(api.resetDemo, () => notify('Demo data reset', 'info'))

  const onDrop = (event: DragEvent) => {
    event.preventDefault()
    setDragging(false)
    const files = Array.from(event.dataTransfer.files)
    if (files.length) upload.mutate(files)
  }

  return (
    <Card className="p-4">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-stretch">
        <button
          type="button"
          onClick={() => input.current?.click()}
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={`flex flex-1 flex-col items-center justify-center rounded-lg border-2 border-dashed px-6 py-6 text-center transition-colors ${
            dragging ? 'border-indigo-500 bg-indigo-50' : 'border-slate-300 hover:border-indigo-400'
          }`}
        >
          {upload.isPending ? (
            <Spinner className="size-6 text-indigo-600" />
          ) : (
            <>
              <p className="text-sm font-medium text-slate-700">
                Drop receipts here, or click to choose files
              </p>
              <p className="mt-1 text-xs text-slate-500">JPG, PNG or PDF · up to 10 MB each</p>
            </>
          )}
        </button>
        <input
          ref={input}
          type="file"
          multiple
          accept={ACCEPT}
          className="hidden"
          onChange={(e) => {
            const files = Array.from(e.target.files ?? [])
            if (files.length) upload.mutate(files)
            e.target.value = ''
          }}
        />

        <div className="flex flex-col justify-between gap-3 lg:w-80">
          <p className="text-xs leading-relaxed text-slate-500">
            {config.demo_mode ? (
              <>
                <span className="font-semibold text-slate-700">Demo mode.</span> Extractions are
                replayed for the bundled sample receipts; set <code>ANTHROPIC_API_KEY</code> to extract
                your own with Claude.
              </>
            ) : (
              <>
                <span className="font-semibold text-slate-700">Live extraction</span> with{' '}
                <code>{config.extractor.replace('claude:', '')}</code>.
              </>
            )}
          </p>
          <div className="flex gap-2">
            <Button
              variant="primary"
              className="flex-1"
              disabled={loadSamples.isPending}
              onClick={() => loadSamples.mutate(undefined)}
            >
              {loadSamples.isPending && <Spinner className="size-3" />}
              Load sample receipts
            </Button>
            <Button
              variant="ghost"
              disabled={reset.isPending}
              onClick={() => {
                if (window.confirm('Delete all receipts and decisions, and reload the demo charges?')) {
                  reset.mutate(undefined)
                }
              }}
            >
              Reset
            </Button>
          </div>
        </div>
      </div>
    </Card>
  )
}
