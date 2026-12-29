'use client'

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Header } from '@/components/header/header'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger
} from '@/components/ui/dropdown-menu'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { useAppContext } from '@/contexts/app'
import {
  getGalleryCardDetails,
  initializeArchive,
  listGalleryCards,
  uploadGalleryCard,
  uploadGalleryText,
  type ArchiveInitializationMode,
  type GalleryCardDetailsResponse,
  type GalleryDocumentCard
} from '@/services/archive-gpt'
import { AlertCircle, ArrowUp, FileText, Loader2, MoreHorizontal, Paperclip, X } from 'lucide-react'
import { toast } from 'sonner'

const PAGE_LIMIT = 240
const DOCUMENT_COMPOSER_PLACEHOLDER = 'Введите содержимое документа...'
const REINITIALIZE_MODE: ArchiveInitializationMode = 'backward'
const TEXTAREA_CLASS_NAME =
  'text-foreground w-full min-w-0 resize-none !border-0 !bg-transparent text-base leading-relaxed break-words !outline-none !shadow-none focus:!outline-none focus:!border-0 focus:!ring-0 focus-visible:!outline-none focus-visible:!border-0 focus-visible:!ring-0 focus-visible:!ring-offset-0 max-h-[200px] min-h-[24px] overflow-y-auto [field-sizing:content]'

export default function ArchivePage(): React.JSX.Element {
  const { archiveGptLang } = useAppContext()

  const [search, setSearch] = useState('')
  const [cards, setCards] = useState<GalleryDocumentCard[]>([])
  const [total, setTotal] = useState(0)
  const [isLoadingCards, setIsLoadingCards] = useState(false)
  const [isInitializing, setIsInitializing] = useState(false)

  const [selectedCardId, setSelectedCardId] = useState<number | null>(null)
  const [isCardDialogOpen, setIsCardDialogOpen] = useState(false)
  const [details, setDetails] = useState<GalleryCardDetailsResponse | null>(null)
  const [isLoadingDetails, setIsLoadingDetails] = useState(false)

  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [textPayload, setTextPayload] = useState('')
  const [composerError, setComposerError] = useState<string | null>(null)
  const [isComposerFocused, setIsComposerFocused] = useState(false)
  const [isComposing, setIsComposing] = useState(false)
  const [isUploadingFile, setIsUploadingFile] = useState(false)
  const [isUploadingText, setIsUploadingText] = useState(false)

  const fileInputRef = useRef<HTMLInputElement | null>(null)

  const selectedCard = useMemo(
    () => cards.find((item) => item.id === selectedCardId) ?? null,
    [cards, selectedCardId]
  )

  const isSubmitting = isUploadingFile || isUploadingText
  const hasText = textPayload.trim().length > 0
  const hasContent = hasText || !!selectedFile
  const showPlaceholder = !hasText && !selectedFile && !isComposerFocused

  const loadCards = useCallback(async (searchValue: string) => {
    setIsLoadingCards(true)
    try {
      const payload = await listGalleryCards({
        limit: PAGE_LIMIT,
        offset: 0,
        search: searchValue
      })
      setCards(payload.cards)
      setTotal(payload.total)

      setSelectedCardId((prev) => {
        if (!prev) return prev
        const stillExists = payload.cards.some((item) => item.id === prev)
        return stillExists ? prev : null
      })
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Не удалось загрузить архив.'
      toast.error(message)
    } finally {
      setIsLoadingCards(false)
    }
  }, [])

  const loadDetails = useCallback(async (cardId: number) => {
    setIsLoadingDetails(true)
    try {
      const payload = await getGalleryCardDetails(cardId)
      setDetails(payload)
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Не удалось загрузить детали карточки.'
      toast.error(message)
      setDetails(null)
    } finally {
      setIsLoadingDetails(false)
    }
  }, [])

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadCards(search)
    }, 250)
    return () => window.clearTimeout(timer)
  }, [loadCards, search])

  const openCardDetails = useCallback(
    async (cardId: number) => {
      setSelectedCardId(cardId)
      setIsCardDialogOpen(true)
      await loadDetails(cardId)
    },
    [loadDetails]
  )

  const resetComposer = useCallback(() => {
    setTextPayload('')
    setSelectedFile(null)
    setComposerError(null)
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
  }, [])

  const handleUploadFile = useCallback(async (): Promise<number | null> => {
    if (!selectedFile) {
      setComposerError('Выберите файл для загрузки.')
      return null
    }

    setIsUploadingFile(true)
    try {
      const response = await uploadGalleryCard(selectedFile, archiveGptLang)
      toast.success('Документ добавлен в архив.')
      resetComposer()
      await loadCards(search)
      return response.card.id
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Ошибка загрузки файла.'
      setComposerError(message)
      toast.error(message)
      return null
    } finally {
      setIsUploadingFile(false)
    }
  }, [archiveGptLang, loadCards, resetComposer, search, selectedFile])

  const handleUploadText = useCallback(async (): Promise<number | null> => {
    const trimmedText = textPayload.trim()
    if (!trimmedText) {
      setComposerError('Введите содержимое документа.')
      return null
    }

    setIsUploadingText(true)
    try {
      const response = await uploadGalleryText({
        text: trimmedText,
        lang: archiveGptLang
      })
      toast.success('Текст добавлен в архив.')
      resetComposer()
      await loadCards(search)
      return response.card.id
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Ошибка добавления текста.'
      setComposerError(message)
      toast.error(message)
      return null
    } finally {
      setIsUploadingText(false)
    }
  }, [archiveGptLang, loadCards, resetComposer, search, textPayload])

  const handleSubmitComposer = useCallback(async () => {
    if (isSubmitting) {
      return
    }

    setComposerError(null)
    if (!hasContent) {
      setComposerError('Введите содержимое документа или прикрепите файл.')
      return
    }

    const cardId = selectedFile ? await handleUploadFile() : await handleUploadText()
    if (cardId) {
      await openCardDetails(cardId)
    }
  }, [
    handleUploadFile,
    handleUploadText,
    hasContent,
    isSubmitting,
    openCardDetails,
    selectedFile
  ])

  const handleInitializeArchive = useCallback(async () => {
    if (isInitializing) {
      return
    }

    setIsInitializing(true)
    try {
      const result = await initializeArchive({
        mode: REINITIALIZE_MODE,
        lang: archiveGptLang
      })

      toast.success(
        `Реинициализация завершена: документов ${result.unique_documents}, карточек +${result.created_cards}, связей ${result.graph_triplets_upserted}`
      )
      await loadCards(search)
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Ошибка инициализации архива.'
      toast.error(message)
    } finally {
      setIsInitializing(false)
    }
  }, [archiveGptLang, isInitializing, loadCards, search])

  const handleReinitializeFromMenu = useCallback(() => {
    if (isInitializing) {
      return
    }

    const confirmed = window.confirm(
      'Запустить реинициализацию архива в backward-режиме?'
    )
    if (!confirmed) {
      return
    }

    void handleInitializeArchive()
  }, [handleInitializeArchive, isInitializing])

  return (
    <div className="bg-background text-foreground flex h-dvh min-h-0 flex-col overflow-hidden">
      <Header showSidebarToggle={false} />

      <div className="mx-auto flex w-full max-w-7xl min-h-0 flex-1 flex-col gap-4 px-4 py-4 md:px-6">
        <section className="shrink-0">
          <div className="bg-card border-border/60 focus-within:border-primary/30 focus-within:ring-primary/10 has-[textarea[aria-invalid=true]]:border-destructive has-[textarea[aria-invalid=true]]:ring-destructive/20 flex flex-col rounded-2xl border shadow-md transition-[border-color,box-shadow] duration-200 focus-within:shadow-lg focus-within:ring-4 has-[textarea[aria-invalid=true]]:ring-2">
            {selectedFile ? (
              <div className="flex flex-wrap gap-2.5 px-4 pt-3">
                <div className="group border-border/50 bg-muted/50 relative flex items-center gap-2.5 rounded-xl border py-2 pr-12 pl-3 shadow-sm transition-shadow duration-200 hover:shadow-md">
                  <span className="bg-primary/10 flex size-7 shrink-0 items-center justify-center rounded-lg">
                    <FileText className="text-primary/70 size-3.5" />
                  </span>
                  <span className="max-w-[220px] truncate text-sm font-medium" title={selectedFile.name}>
                    {selectedFile.name}
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedFile(null)
                      if (fileInputRef.current) fileInputRef.current.value = ''
                    }}
                    className="group/remove absolute top-1/2 right-1 flex size-8 -translate-y-1/2 items-center justify-center"
                    aria-label="Удалить документ"
                  >
                    <span className="bg-destructive/90 text-destructive-foreground flex size-6 items-center justify-center rounded-full shadow-sm transition-transform duration-200 group-hover/remove:scale-110">
                      <X className="size-3.5" />
                    </span>
                  </button>
                </div>
              </div>
            ) : null}

            <div className="relative flex min-h-[44px] min-w-0 flex-1 items-start px-4 pt-2 pb-1">
              {showPlaceholder ? (
                <span className="text-foreground/60 pointer-events-none absolute top-2 left-4 font-serif text-base leading-relaxed italic">
                  {DOCUMENT_COMPOSER_PLACEHOLDER}
                </span>
              ) : null}
              <Textarea
                className={TEXTAREA_CLASS_NAME}
                value={textPayload}
                disabled={isSubmitting}
                aria-invalid={!!composerError}
                onFocus={() => setIsComposerFocused(true)}
                onBlur={() => setIsComposerFocused(false)}
                onCompositionStart={() => setIsComposing(true)}
                onCompositionEnd={() => setIsComposing(false)}
                onChange={(event) => {
                  setTextPayload(event.target.value)
                  setComposerError(null)
                }}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' && !event.shiftKey && !isComposing) {
                    event.preventDefault()
                    if (!hasContent || isSubmitting) return
                    void handleSubmitComposer()
                  }
                }}
              />
            </div>

            <div className="flex items-center justify-between px-3 pb-3">
              <div className="flex items-center gap-2">
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".txt,.md,.markdown,.pdf,.docx"
                  className="hidden"
                  onChange={(event) => {
                    const file = event.target.files?.[0] ?? null
                    setSelectedFile(file)
                    setComposerError(null)
                  }}
                />
                <Button
                  size="icon-sm"
                  variant="ghost"
                  disabled={isSubmitting}
                  onClick={() => fileInputRef.current?.click()}
                  aria-label="Прикрепить файл"
                  title="Прикрепить файл"
                  className="text-muted-foreground hover:text-foreground hover:bg-primary/5 group/attach disabled:bg-muted/40 disabled:text-muted-foreground size-11 rounded-full transition-colors duration-200 disabled:opacity-100 md:size-8"
                >
                  <Paperclip className="size-4 transition-transform duration-200 group-hover/attach:scale-110" />
                </Button>
              </div>

              {isSubmitting ? (
                <div className="flex items-center justify-center p-2" role="status" aria-live="polite">
                  <div className="relative">
                    <Loader2 className="text-primary/60 size-5 animate-spin" />
                    <div className="bg-primary/10 absolute inset-0 -z-10 scale-150 rounded-full blur-md" />
                  </div>
                </div>
              ) : (
                <Button
                  size="icon-sm"
                  disabled={!hasContent}
                  className="bg-accent text-accent-foreground hover:bg-accent/90 disabled:bg-muted disabled:text-muted-foreground group/send relative size-11 overflow-hidden rounded-full transition-[transform,box-shadow] duration-200 hover:scale-105 hover:shadow-lg active:scale-90 disabled:cursor-not-allowed disabled:opacity-100 disabled:hover:scale-100 disabled:hover:shadow-none md:size-8"
                  onClick={() => void handleSubmitComposer()}
                  aria-label="Добавить в архив"
                  title="Добавить в архив"
                >
                  <ArrowUp className="size-4 transition-transform duration-150 group-hover/send:-translate-y-0.5" />
                </Button>
              )}
            </div>
          </div>

          {composerError ? (
            <div className="border-destructive/20 bg-destructive/5 text-foreground animate-in fade-in slide-in-from-top-2 mt-3 flex items-start gap-2.5 rounded-xl border px-3 py-2.5 text-sm shadow-sm duration-200">
              <span className="bg-destructive/10 mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full">
                <AlertCircle className="text-destructive size-3" />
              </span>
              <span className="text-foreground/90 font-serif text-xs leading-relaxed italic">
                {composerError}
              </span>
            </div>
          ) : null}
        </section>

        <section className="border-border bg-card flex min-h-0 flex-1 flex-col rounded-2xl border p-4 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <Input
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Поиск по title / description / source"
                className="max-w-md"
              />
            </div>

            <div className="flex items-center gap-3">
              <p className="text-muted-foreground text-xs">Карточек: {total}</p>
              {isLoadingCards ? <Loader2 className="text-muted-foreground size-4 animate-spin" /> : null}

              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    className="text-muted-foreground hover:text-foreground"
                    aria-label="Меню архива"
                    title="Меню архива"
                  >
                    <MoreHorizontal className="size-4" />
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end" className="w-64">
                  <DropdownMenuItem
                    onClick={handleReinitializeFromMenu}
                    disabled={isInitializing}
                  >
                    {isInitializing ? 'Реинициализация...' : 'Реинициализировать архив'}
                  </DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            </div>
          </div>

          <div className="mt-4 min-h-0 flex-1 overflow-y-auto pr-1">
            {cards.length === 0 ? (
              <div className="text-muted-foreground flex min-h-[220px] items-center justify-center text-sm">
                Карточки не найдены.
              </div>
            ) : (
              <div className="grid min-w-0 grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {cards.map((card) => (
                  <button
                    key={card.id}
                    type="button"
                    onClick={() => void openCardDetails(card.id)}
                    className="border-border hover:bg-muted/40 bg-background min-w-0 overflow-hidden rounded-2xl border p-4 text-left transition-colors"
                  >
                    <div className="flex min-w-0 items-start justify-between gap-3">
                      <h3 className="line-clamp-2 min-w-0 break-words text-sm font-semibold">
                        {card.title}
                      </h3>
                      <span className="text-muted-foreground max-w-[7rem] shrink-0 truncate rounded-full border px-2 py-0.5 text-[11px]">
                        {card.status}
                      </span>
                    </div>

                    <p className="text-muted-foreground mt-2 line-clamp-4 break-words text-xs leading-relaxed">
                      {card.short_description || 'Без описания'}
                    </p>

                    <p className="text-muted-foreground mt-3 line-clamp-1 break-all text-[11px]">
                      {card.source || 'Источник не указан'}
                    </p>
                  </button>
                ))}
              </div>
            )}
          </div>
        </section>
      </div>

      <Dialog
        open={isCardDialogOpen}
        onOpenChange={(open) => {
          setIsCardDialogOpen(open)
          if (!open) {
            setDetails(null)
          }
        }}
      >
        <DialogContent className="max-h-[86vh] overflow-hidden sm:max-w-4xl">
          <DialogHeader>
            <DialogTitle>{details?.card.title || selectedCard?.title || 'Детали карточки'}</DialogTitle>
            <DialogDescription>
              Детали карточки открываются только по нажатию на карточку в сетке.
            </DialogDescription>
          </DialogHeader>

          {isLoadingDetails ? (
            <div className="text-muted-foreground flex min-h-[260px] items-center justify-center gap-2 text-sm">
              <Loader2 className="size-4 animate-spin" />
              Загрузка деталей карточки...
            </div>
          ) : details ? (
            <div className="max-h-[64vh] overflow-y-auto pr-1">
              <div className="flex flex-col gap-2">
                <p className="text-muted-foreground text-sm">{details.card.short_description || 'Без описания'}</p>
                <p className="text-muted-foreground text-xs">Источник: {details.card.source || 'n/a'}</p>
                <p className="text-muted-foreground text-xs">Статус: {details.card.status}</p>
              </div>

              <div className="mt-5 grid grid-cols-1 gap-4 xl:grid-cols-2">
                <div className="rounded-xl border p-3">
                  <h3 className="text-sm font-semibold">Abstract relations</h3>
                  <div className="mt-2 space-y-1 text-xs">
                    {details.abstract_relations.length === 0 ? (
                      <p className="text-muted-foreground">Нет данных.</p>
                    ) : (
                      details.abstract_relations.map((item) => (
                        <p key={`${item.object}-${item.relation_type}-${item.subject}`}>
                          {item.object} {'->'} {item.relation_type} {'->'} {item.subject} ({item.support})
                        </p>
                      ))
                    )}
                  </div>
                </div>

                <div className="rounded-xl border p-3">
                  <h3 className="text-sm font-semibold">Object names</h3>
                  <p className="text-muted-foreground mt-2 text-xs">
                    {details.object_names.length > 0 ? details.object_names.join(', ') : 'Нет данных.'}
                  </p>

                  <h3 className="mt-4 text-sm font-semibold">Subject names</h3>
                  <p className="text-muted-foreground mt-2 text-xs">
                    {details.subject_names.length > 0 ? details.subject_names.join(', ') : 'Нет данных.'}
                  </p>
                </div>
              </div>

              <div className="mt-5 rounded-xl border p-3">
                <h3 className="text-sm font-semibold">Concrete relations ({details.total_relations})</h3>
                <div className="mt-2 max-h-[34vh] space-y-2 overflow-y-auto pr-1 text-xs">
                  {details.relations.length === 0 ? (
                    <p className="text-muted-foreground">Нет конкретных связей.</p>
                  ) : (
                    details.relations.map((relation, index) => (
                      <div
                        key={`${relation.object_name}-${relation.relation_type}-${relation.subject_name}-${index}`}
                        className="bg-muted/30 rounded-lg border p-2"
                      >
                        <p>
                          {relation.object_name} {'->'} {relation.relation_type} {'->'} {relation.subject_name}
                        </p>
                        {relation.evidence ? (
                          <p className="text-muted-foreground mt-1 line-clamp-2">Evidence: {relation.evidence}</p>
                        ) : null}
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div className="text-muted-foreground flex min-h-[220px] items-center justify-center text-sm">
              Не удалось загрузить детали карточки.
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}
