'use client'

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type Dispatch,
  type ReactNode,
  type SetStateAction
} from 'react'
import { cacheGet, cacheGetJson, cacheSet, cacheSetJson } from '@/lib/cache'
import { getInitialPresetId } from '@/lib/themes'
import type { ArchiveGptLang, ArchiveGptMode } from '@/services/archive-gpt'
import { CacheKey } from '@/services/constant'

const SIDEBAR_STORAGE_KEY = 'sidebarToggle'

function getInitialThemePreset(): string {
  return getInitialPresetId(cacheGet(CacheKey.ThemePreset))
}

interface AppContextValue {
  themePreset: string
  setThemePreset: Dispatch<SetStateAction<string>>
  toggleSidebar: boolean
  onToggleSidebar: () => void
  /** ArchiveGPT query mode */
  archiveGptMode: ArchiveGptMode
  setArchiveGptMode: Dispatch<SetStateAction<ArchiveGptMode>>
  /** ArchiveGPT response language */
  archiveGptLang: ArchiveGptLang
  setArchiveGptLang: Dispatch<SetStateAction<ArchiveGptLang>>
}

const AppContext = createContext<AppContextValue | null>(null)

export function useAppContext(): AppContextValue {
  const context = useContext(AppContext)
  if (!context) {
    throw new Error('useAppContext must be used within AppContextProvider')
  }
  return context
}

type AppContextProviderProps = {
  children: ReactNode
}

export function AppContextProvider({ children }: AppContextProviderProps): React.JSX.Element {
  const [themePreset, setThemePreset] = useState<string>(getInitialThemePreset)
  const [toggleSidebar, setToggleSidebarState] = useState<boolean>(false)
  const [archiveGptMode, setArchiveGptMode] = useState<ArchiveGptMode>('llm')
  const [archiveGptLang, setArchiveGptLang] = useState<ArchiveGptLang>('ru')

  useEffect(() => {
    cacheSet(CacheKey.ThemePreset, themePreset)
  }, [themePreset])

  useEffect(() => {
    cacheSet(CacheKey.ArchiveGptMode, archiveGptMode)
  }, [archiveGptMode])

  useEffect(() => {
    cacheSet(CacheKey.ArchiveGptLang, archiveGptLang)
  }, [archiveGptLang])

  useEffect(() => {
    const defaultOpen = window.innerWidth >= 768
    setToggleSidebarState(cacheGetJson<boolean>(SIDEBAR_STORAGE_KEY, defaultOpen))

    const storedMode = cacheGet(CacheKey.ArchiveGptMode) as ArchiveGptMode | null
    if (storedMode === 'llm' || storedMode === 'search') {
      setArchiveGptMode(storedMode)
    }

    const storedLang = cacheGet(CacheKey.ArchiveGptLang) as ArchiveGptLang | null
    if (storedLang === 'ru' || storedLang === 'kg') {
      setArchiveGptLang(storedLang)
    }
  }, [])

  const onToggleSidebar = useCallback(() => {
    setToggleSidebarState((prev) => {
      const next = !prev
      cacheSetJson(SIDEBAR_STORAGE_KEY, next)
      return next
    })
  }, [])

  // Memoize context value to prevent unnecessary re-renders of consumers
  const contextValue = useMemo<AppContextValue>(
    () => ({
      themePreset,
      setThemePreset,
      toggleSidebar,
      onToggleSidebar,
      archiveGptMode,
      setArchiveGptMode,
      archiveGptLang,
      setArchiveGptLang
    }),
    [
      themePreset,
      toggleSidebar,
      onToggleSidebar,
      archiveGptMode,
      archiveGptLang
    ]
  )

  return <AppContext.Provider value={contextValue}>{children}</AppContext.Provider>
}
