'use client'

import { cn } from '@/lib/utils'
import { Loader2 } from 'lucide-react'

interface LoadingSpinnerProps {
  size?: 'sm' | 'md' | 'lg'
  className?: string
  text?: string
}

export function LoadingSpinner({ size = 'md', className, text }: LoadingSpinnerProps) {
  const sizeClasses = {
    sm: 'h-4 w-4',
    md: 'h-6 w-6',
    lg: 'h-8 w-8'
  }

  return (
    <div className={cn('flex items-center gap-2', className)}>
      <Loader2 className={cn('animate-spin', sizeClasses[size])} />
      {text && <span className="text-sm text-muted-foreground">{text}</span>}
    </div>
  )
}

export function PageLoadingSpinner() {
  return (
    <div className="flex min-h-[400px] flex-col items-center justify-center">
      <div className="relative mb-8">
        <div className="text-primary/20 font-serif text-6xl select-none md:text-7xl">ArchiveGPT</div>
        <div className="absolute inset-0 flex items-center justify-center">
          <div className="bg-primary/10 size-16 rounded-full blur-xl" />
        </div>
      </div>
      <LoadingSpinner size="lg" text="Loading..." />
    </div>
  )
}
