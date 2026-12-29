'use client'

import { Suspense } from 'react'
import Chat from '@/components/chat/chat'
import { SideBar } from '@/components/chat/sidebar'
import useChatHook from '@/components/chat/useChatHook'
import ChatContext from '@/components/chat/chatContext'
import { Header } from '@/components/header/header'
import { ErrorBoundary } from '@/components/ui/error-boundary'
import { PageLoadingSpinner } from '@/components/ui/loading-spinner'

function ChatProvider(): React.JSX.Element {
  const provider = useChatHook()

  return (
    <ErrorBoundary>
      <ChatContext.Provider value={provider}>
        <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
          <Header />
          <div className="relative flex min-h-0 flex-1 overflow-hidden">
            <SideBar />
            <div className="relative flex min-h-0 flex-1">
              <div
                aria-hidden="true"
                className="pointer-events-none absolute inset-0 bg-[radial-gradient(800px_circle_at_50%_0%,hsl(var(--primary)/0.06),transparent_55%)]"
              />
              <Chat ref={provider.chatRef} />
            </div>
          </div>
        </div>
      </ChatContext.Provider>
    </ErrorBoundary>
  )
}

export default function ChatPage(): React.JSX.Element {
  return (
    <Suspense fallback={<PageLoadingSpinner />}>
      <ChatProvider />
    </Suspense>
  )
}
