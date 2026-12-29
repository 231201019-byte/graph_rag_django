import type { ArchiveGptLang } from '@/services/archive-gpt'

export const UI_STRINGS = {
  ru: {
    welcomeTitle: 'Задайте вопрос по архивным материалам',
    welcomeSubtitle: 'Поиск по архивным документам Кыргызстана',
    composerPlaceholder: 'Введите вопрос…',
    preparingWorkspace: 'Подготовка рабочего пространства…',
    composerHelperText:
      'Нажмите Enter для отправки. Shift + Enter — новая строка.',
    newChat: 'Новый чат',
    clearChat: 'Очистить чат',
    sendMessage: 'Отправить',
    attachFile: 'Прикрепить файл',
    startVoice: 'Начать голосовой ввод',
    stopVoice: 'Остановить голосовой ввод',
    removeImage: 'Удалить изображение',
    removeDocument: 'Удалить документ',
  },
  kg: {
    welcomeTitle: 'Архив боюнча суроо бериңиз',
    welcomeSubtitle: 'Кыргызстандын архивдик материалдары боюнча издөө',
    composerPlaceholder: 'Суроңузду жазыңыз…',
    preparingWorkspace: 'Жумуш аянтча даярдалууда…',
    composerHelperText:
      'Жөнөтүү үчүн Enter басыңыз. Shift + Enter — жаңы сап.',
    newChat: 'Жаңы чат',
    clearChat: 'Чатты тазалоо',
    sendMessage: 'Жөнөтүү',
    attachFile: 'Файл тиркөө',
    startVoice: 'Үн киргизүүнү баштоо',
    stopVoice: 'Үн киргизүүнү токтотуу',
    removeImage: 'Сүрөттү жок кылуу',
    removeDocument: 'Документти жок кылуу',
  },
} as const satisfies Record<ArchiveGptLang, Record<string, string>>

export type UIStrings = (typeof UI_STRINGS)[ArchiveGptLang]

export function useUIStrings(lang: ArchiveGptLang): UIStrings {
  return UI_STRINGS[lang]
}
