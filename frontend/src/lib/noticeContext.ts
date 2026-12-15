import { createContext, useContext } from 'react'

export type Tone = 'info' | 'success' | 'error'

export const NoticeContext = createContext<(text: string, tone?: Tone) => void>(() => {})

export function useNotice() {
  return useContext(NoticeContext)
}
