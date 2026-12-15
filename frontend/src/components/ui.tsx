import type { ButtonHTMLAttributes, ReactNode } from 'react'

import { LOW_CONFIDENCE } from '../lib/format'
import { statusStyle, type AnyStatus } from '../lib/status'

type Variant = 'primary' | 'secondary' | 'danger' | 'ghost'

const variants: Record<Variant, string> = {
  primary: 'bg-indigo-600 text-white hover:bg-indigo-500 disabled:bg-indigo-300',
  secondary:
    'bg-white text-slate-700 ring-1 ring-slate-300 ring-inset hover:bg-slate-50 disabled:text-slate-400',
  danger: 'bg-white text-rose-700 ring-1 ring-rose-300 ring-inset hover:bg-rose-50 disabled:text-rose-300',
  ghost: 'text-slate-600 hover:bg-slate-100 disabled:text-slate-300',
}

export function Button({
  variant = 'secondary',
  className = '',
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  return (
    <button
      type="button"
      className={`inline-flex items-center justify-center gap-2 rounded-md px-3 py-2 text-sm font-medium transition-colors disabled:cursor-not-allowed ${variants[variant]} ${className}`}
      {...props}
    />
  )
}

export function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return (
    <div className={`rounded-xl bg-white shadow-sm ring-1 ring-slate-200 ${className}`}>{children}</div>
  )
}

export function Spinner({ className = 'size-4' }: { className?: string }) {
  return (
    <span
      className={`inline-block animate-spin rounded-full border-2 border-current border-r-transparent ${className}`}
      aria-label="Loading"
    />
  )
}

export function StatusBadge({ status }: { status: AnyStatus }) {
  const { label, className } = statusStyle[status]
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium whitespace-nowrap ring-1 ring-inset ${className}`}
    >
      {status === 'processing' && <Spinner className="size-3" />}
      {label}
    </span>
  )
}

/** Small dot showing how sure the extractor was about a field. */
export function ConfidenceDot({ value }: { value: number | undefined }) {
  if (value === undefined) return null
  const low = value < LOW_CONFIDENCE
  return (
    <span
      title={`Extraction confidence: ${Math.round(value * 100)}%`}
      className={`inline-block size-2 shrink-0 rounded-full ${low ? 'bg-rose-500' : value < 0.9 ? 'bg-amber-400' : 'bg-emerald-500'}`}
    />
  )
}

export function SectionTitle({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <div className="mb-3 flex items-center justify-between gap-4">
      <h2 className="text-sm font-semibold tracking-wide text-slate-500 uppercase">{children}</h2>
      {action}
    </div>
  )
}
