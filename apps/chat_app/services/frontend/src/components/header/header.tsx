'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import ThemeOptionsDropdown from '@/components/theme/options-dropdown'
import ThemeToggle from '@/components/theme/toggle'
import { Button } from '@/components/ui/button'
import { useAppContext } from '@/contexts/app'
import { PanelLeft, LogIn, UserPlus, Archive } from 'lucide-react'
import { cn } from '@/lib/utils'

const NAV_ITEMS: Array<{ href: string; label: string }> = [
  { href: '/chat', label: 'ЧАТ' },
  { href: '/archive', label: 'АРХИВ' },
  { href: '/map', label: 'КАРТА' }
]

type HeaderProps = {
  showSidebarToggle?: boolean
}

export function Header({ showSidebarToggle = true }: HeaderProps): React.JSX.Element {
  const pathname = usePathname()
  const { toggleSidebar, onToggleSidebar } = useAppContext()

  return (
    <header className="supports-[backdrop-filter]:bg-background/55 sticky top-0 z-20 w-full border-b border-border/60 pt-[env(safe-area-inset-top)] backdrop-blur-xl">
      <div className="mx-auto grid max-w-6xl grid-cols-[1fr_auto_1fr] items-center gap-2 px-3 py-2 sm:gap-3 sm:px-4 sm:py-3">
        <div className="flex min-w-0 items-center justify-self-start gap-3">
          <Link href="/" className="flex items-center gap-2 font-bold text-lg">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-sm">
              <Archive className="h-5 w-5" />
            </div>
            <span className="hidden sm:block">ArchiveGPT</span>
          </Link>
          {showSidebarToggle && !toggleSidebar && (
            <Button
              variant="ghost"
              size="icon"
              onClick={onToggleSidebar}
              className="hover:bg-primary/5 size-11 rounded-lg transition-colors duration-200 md:size-9"
              title="Open Sidebar"
              aria-label="Open Sidebar"
            >
              <PanelLeft className="size-5" />
            </Button>
          )}
        </div>

        <nav
          className="flex items-center justify-center gap-1 overflow-x-auto justify-self-center max-w-[200px] sm:max-w-none"
          aria-label="Basic navigation"
        >
          {NAV_ITEMS.map((item) => {
            const active = pathname === item.href
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  'rounded-full border px-2.5 py-1 text-[10px] font-semibold tracking-wide transition-all whitespace-nowrap sm:px-3 sm:text-xs',
                  active
                    ? 'bg-primary text-primary-foreground border-primary shadow-sm'
                    : 'bg-background/40 text-foreground hover:bg-background/65 border-border/70'
                )}
              >
                {item.label}
              </Link>
            )
          })}
        </nav>

        <nav className="flex min-w-0 items-center justify-end gap-1 justify-self-end sm:gap-2">
          <a href="http://localhost:8000/auth/" target="_blank" rel="noopener noreferrer">
            <Button
              variant="ghost"
              size="sm"
              className="flex items-center gap-1 text-xs font-semibold px-2 sm:gap-2 sm:px-3"
            >
              <LogIn className="size-3 sm:size-4" />
              <span className="hidden xs:inline sm:inline">Sign In</span>
            </Button>
          </a>
          <a href="http://localhost:8000/auth/" target="_blank" rel="noopener noreferrer">
            <Button
              size="sm"
              className="flex items-center gap-1 text-xs font-semibold bg-primary text-primary-foreground hover:bg-primary/90 px-2 sm:gap-2 sm:px-3"
            >
              <UserPlus className="size-3 sm:size-4" />
              <span className="hidden xs:inline sm:inline">Sign Up</span>
            </Button>
          </a>
          <div className="hidden md:flex items-center gap-1">
            <ThemeOptionsDropdown />
          </div>
          <ThemeToggle />
        </nav>
      </div>
    </header>
  )
}
