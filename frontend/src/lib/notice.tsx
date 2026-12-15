import { useCallback, useState, type ReactNode } from 'react'

import { NoticeContext, type Tone } from './noticeContext'

interface Notice {
  id: number
  text: string
  tone: Tone
}

const toneClass: Record<Tone, string> = {
  info: 'bg-slate-900 text-white',
  success: 'bg-emerald-600 text-white',
  error: 'bg-rose-600 text-white',
}

/** Minimal toast notifications, bottom-right, auto-dismissed. */
export function NoticeProvider({ children }: { children: ReactNode }) {
  const [notices, setNotices] = useState<Notice[]>([])

  const notify = useCallback((text: string, tone: Tone = 'info') => {
    const id = Date.now() + Math.random()
    setNotices((current) => [...current, { id, text, tone }])
    setTimeout(() => setNotices((current) => current.filter((n) => n.id !== id)), 4500)
  }, [])

  return (
    <NoticeContext.Provider value={notify}>
      {children}
      <div className="fixed right-4 bottom-4 z-50 flex max-w-sm flex-col gap-2">
        {notices.map((n) => (
          <div key={n.id} className={`rounded-lg px-4 py-3 text-sm shadow-lg ${toneClass[n.tone]}`}>
            {n.text}
          </div>
        ))}
      </div>
    </NoticeContext.Provider>
  )
}
