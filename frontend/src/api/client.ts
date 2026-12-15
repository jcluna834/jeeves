import type {
  AppConfig,
  Match,
  MatchStatus,
  Receipt,
  ReceiptPatch,
  Summary,
  Transaction,
  UploadResult,
} from './types'

export class ApiError extends Error {}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init)
  if (!response.ok) {
    let detail = response.statusText
    try {
      const body = await response.json()
      detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
    } catch {
      // not JSON: keep the status text
    }
    throw new ApiError(detail)
  }
  return response.json() as Promise<T>
}

function send(method: string, body?: unknown): RequestInit {
  return body === undefined
    ? { method }
    : { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
}

export const api = {
  config: () => request<AppConfig>('/api/config'),
  summary: () => request<Summary>('/api/summary'),
  transactions: () => request<Transaction[]>('/api/transactions'),
  receipts: () => request<Receipt[]>('/api/receipts'),
  matches: (status?: MatchStatus) =>
    request<Match[]>(`/api/matches${status ? `?status=${status}` : ''}`),
  match: (id: number) => request<Match>(`/api/matches/${id}`),
  receipt: (id: number) => request<Receipt>(`/api/receipts/${id}`),

  upload: (files: File[]) => {
    const form = new FormData()
    files.forEach((file) => form.append('files', file))
    return request<UploadResult>('/api/receipts', { method: 'POST', body: form })
  },
  loadSamples: () => request<UploadResult>('/api/demo/load-samples', send('POST')),
  resetDemo: () => request<Summary>('/api/demo/reset', send('POST')),

  confirm: (matchId: number) => request<Match>(`/api/matches/${matchId}/confirm`, send('POST')),
  reject: (matchId: number) => request<Match>(`/api/matches/${matchId}/reject`, send('POST')),
  assign: (receiptId: number, transactionId: number) =>
    request<Match>('/api/matches', send('POST', { receipt_id: receiptId, transaction_id: transactionId })),

  correctReceipt: (receiptId: number, patch: ReceiptPatch) =>
    request<Receipt>(`/api/receipts/${receiptId}`, send('PATCH', patch)),
  retry: (receiptId: number) => request<Receipt>(`/api/receipts/${receiptId}/retry`, send('POST')),
}
