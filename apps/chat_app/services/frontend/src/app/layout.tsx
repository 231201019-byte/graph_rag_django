import type { Metadata } from 'next'
import { TooltipProvider } from '@/components/ui/tooltip'
import { AppContextProvider } from '@/contexts/app'
import { ThemeProvider } from '@/providers/themes-provider'
import { Analytics } from '@vercel/analytics/react'

import './globals.css'

export const metadata: Metadata = {
  title: {
    default: 'ArchiveGPT',
    template: `%s - ArchiveGPT`
  },
  description: 'Архивный ассистент для работы с документами и фактами Кыргызстана',
  icons: {
    icon: '/favicon.ico',
    shortcut: '/favicon-16x16.png',
    apple: '/apple-touch-icon.png'
  }
}

type RootLayoutProps = {
  children: React.ReactNode
}

export default function RootLayout({ children }: RootLayoutProps): React.JSX.Element {
  return (
    <html lang="en" suppressHydrationWarning className="h-full">
      <body className="h-dvh overflow-hidden text-sm antialiased">
        <AppContextProvider>
          <ThemeProvider>
            <TooltipProvider>
              <main className="bg-background text-foreground relative flex h-full flex-1 flex-col overflow-hidden">
                {/* App background */}
                <div
                  aria-hidden="true"
                  className="pointer-events-none absolute inset-0 -z-10 bg-[radial-gradient(1200px_circle_at_15%_10%,hsl(var(--primary)/0.08),transparent_60%),radial-gradient(900px_circle_at_85%_20%,hsl(var(--chart-1)/0.10),transparent_55%),radial-gradient(900px_circle_at_20%_85%,hsl(var(--chart-3)/0.10),transparent_55%)]"
                />
                <div
                  aria-hidden="true"
                  className="pointer-events-none absolute inset-0 -z-10 opacity-70 [background-image:linear-gradient(to_right,hsl(var(--border)/0.25)_1px,transparent_1px),linear-gradient(to_bottom,hsl(var(--border)/0.25)_1px,transparent_1px)] [background-size:40px_40px] [mask-image:radial-gradient(ellipse_at_center,black_45%,transparent_72%)]"
                />
                {children}
              </main>
            </TooltipProvider>
          </ThemeProvider>
        </AppContextProvider>
        <Analytics />
      </body>
    </html>
  )
}
