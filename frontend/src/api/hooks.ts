import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { useNotice } from '../lib/noticeContext'
import { api } from './client'

// Every query lives under ['api', ...] so a single invalidation refreshes the screen
// after any change: the data set is small and consistency beats cleverness here.
const ROOT = 'api'

export const useConfig = () =>
  useQuery({ queryKey: [ROOT, 'config'], queryFn: api.config, staleTime: Infinity })

export const useSummary = () => useQuery({ queryKey: [ROOT, 'summary'], queryFn: api.summary })

export const useTransactions = () =>
  useQuery({ queryKey: [ROOT, 'transactions'], queryFn: api.transactions })

export const useReviewQueue = () =>
  useQuery({ queryKey: [ROOT, 'matches', 'needs_review'], queryFn: () => api.matches('needs_review') })

export const useMatch = (id: number | null) =>
  useQuery({
    queryKey: [ROOT, 'match', id],
    queryFn: () => api.match(id as number),
    enabled: id !== null,
  })

/** Polls while any receipt is still being extracted in the background. */
export const useReceipts = () =>
  useQuery({
    queryKey: [ROOT, 'receipts'],
    queryFn: api.receipts,
    refetchInterval: (query) =>
      query.state.data?.some((r) => r.status === 'processing') ? 1000 : false,
  })

export function useRefreshAll() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: [ROOT] })
}

/** A mutation that refreshes everything on success and reports errors as a toast. */
export function useApiMutation<TArgs, TResult>(
  mutationFn: (args: TArgs) => Promise<TResult>,
  onSuccess?: (result: TResult, args: TArgs) => void,
) {
  const refreshAll = useRefreshAll()
  const notify = useNotice()
  return useMutation({
    mutationFn,
    onSuccess: async (result, args) => {
      await refreshAll()
      onSuccess?.(result, args)
    },
    onError: (error) => notify(error.message, 'error'),
  })
}
