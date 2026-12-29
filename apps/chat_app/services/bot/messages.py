"""
Bot messages and text constants.

This module contains all text messages used in the bot
in multiple languages with optimized lookup using frozendict-like structure.
"""
from functools import lru_cache
from typing import Dict, Final

# Reply keyboard button texts for detection
SETTINGS_BUTTON_RU: Final[str] = "⚙️ Настройки"
SETTINGS_BUTTON_KG: Final[str] = "⚙️ Жөндөөлөр"

# Default language
DEFAULT_LANG: Final[str] = 'ru'

# Message templates for different languages
MESSAGES: Final[Dict[str, Dict[str, str]]] = {
    'ru': {
        'welcome': (
            "👋 Добро пожаловать в ArchiveGPT Bot!\n\n"
            "Я помогу вам находить факты в архивных документах "
            "и исторических источниках Кыргызстана.\n\n"
            "🌐 Пожалуйста, выберите язык:"
            "\n\n\n\n"
            "👋 ArchiveGPT Botко кош келиңиз!\n\n"
            "Мен сизге Кыргызстандын архивдик документтери жана "
            "тарыхый булактары боюнча маалымат табууга жардам берем.\n\n"
            "🌐 Тилди тандаңыз:"
        ),
        'select_type': (
            "✅ Язык выбран: Русский\n\n"
            "📋 Выберите тип ответа:\n\n"
            "• **LLM** — расширенный анализ с генерацией ответа (2 запроса)\n"
            "• **Поиск** — графовый поиск архивных связей (1 запрос)\n\n"
            "📄 Документ/изображение: поиск — 3, LLM — 9"
        ),
        'ready': (
            "🎉 Отлично! Теперь вы можете:\n\n"
            "📝 Отправить текстовый вопрос\n"
            "📄 Отправить документ (PDF) или изображение\n\n"
            "Режим: **{mode}**\n"
            "💰 Баланс: **{balance}** запросов\n\n"
            "💡 Текст: поиск — 1, LLM — 2\n"
            "📄 Док/изобр.: поиск — 3, LLM — 9"
        ),
        'processing': "⏳ Обрабатываю ваш запрос...",
        'processing_doc': "📄 Обрабатываю документ...",
        'error': "❌ Произошла ошибка. Попробуйте позже.",
        'no_response': "😕 Не удалось получить ответ. Попробуйте переформулировать вопрос.",
        'doc_too_large': "❌ Документ слишком большой. Максимальный размер: 20 МБ.",
        'unsupported_format': "❌ Неподдерживаемый формат. Отправьте PDF документ.",
        'processing_image': "🖼 Обрабатываю изображение...",
        'image_too_large': "❌ Изображение слишком большое. Максимальный размер: 10 МБ.",
        'settings_menu': (
            "⚙️ **Настройки**\n\n"
            "🌐 Язык: Русский\n"
            "📋 Режим: **{mode}**\n"
            "💰 Баланс: **{balance}** запросов\n\n"
            "Выберите что изменить:"
        ),
        'mode_llm': "LLM",
        'mode_search': "Графовый поиск",
        'insufficient_balance': (
            "❌ Недостаточно баланса!\n\n"
            "💰 Ваш баланс: **{balance}** запросов\n\n"
            "Пополните баланс для продолжения работы."
        ),
        'lang_changed': "✅ Язык изменён на Русский",
        'type_changed': "✅ Режим изменён на **{mode}**",
        'select_new_lang': "🌐 Выберите новый язык:",
        'select_new_type': "📋 Выберите новый режим:"
    },
    'kg': {
        'welcome': (
            "👋 Добро пожаловать в ArchiveGPT Bot!\n\n"
            "Я помогу вам находить факты в архивных документах "
            "и исторических источниках Кыргызстана.\n\n"
            "🌐 Пожалуйста, выберите язык:"
            "\n\n\n\n"
            "👋 ArchiveGPT Botко кош келиңиз!\n\n"
            "Мен сизге Кыргызстандын архивдик документтери жана "
            "тарыхый булактары боюнча маалымат табууга жардам берем.\n\n"
            "🌐 Тилди тандаңыз:"
        ),
        'select_type': (
            "✅ Тил тандалды: Кыргызча\n\n"
            "📋 Жооп түрүн тандаңыз:\n\n"
            "• **LLM** — кеңейтилген талдоо жана жооп генерациясы (2 суроо)\n"
            "• **Издөө** — архивдик байланыштарды графтык издөө (1 суроо)\n\n"
            "📄 Документ/сүрөт: издөө — 3, LLM — 9"
        ),
        'ready': (
            "🎉 Эң сонун! Эми сиз:\n\n"
            "📝 Тексттик суроо жөнөтө аласыз\n"
            "📄 Документ (PDF) же сүрөт жөнөтө аласыз\n\n"
            "Режим: **{mode}**\n"
            "💰 Баланс: **{balance}** суроо\n\n"
            "💡 Текст: издөө — 1, LLM — 2\n"
            "📄 Док/сүрөт: издөө — 3, LLM — 9"
        ),
        'processing': "⏳ Сурооңузду иштетүүдө...",
        'processing_doc': "📄 Документти иштетүүдө...",
        'error': "❌ Ката кетти. Кийинчерээк аракет кылыңыз.",
        'no_response': "😕 Жооп алуу мүмкүн болгон жок. Суроону кайра түзүңүз.",
        'doc_too_large': "❌ Документ өтө чоң. Максималдуу өлчөм: 20 МБ.",
        'unsupported_format': "❌ Колдоого алынбаган формат. PDF документ жөнөтүңүз.",
        'processing_image': "🖼 Сүрөттү иштетүүдө...",
        'image_too_large': "❌ Сүрөт өтө чоң. Максималдуу өлчөм: 10 МБ.",
        'settings_menu': (
            "⚙️ **Жөндөөлөр**\n\n"
            "🌐 Тил: Кыргызча\n"
            "📋 Режим: **{mode}**\n"
            "💰 Баланс: **{balance}** суроо\n\n"
            "Эмнени өзгөртүүнү тандаңыз:"
        ),
        'mode_llm': "LLM",
        'mode_search': "Графтык издөө",
        'insufficient_balance': (
            "❌ Баланс жетишсиз!\n\n"
            "💰 Сиздин балансыңыз: **{balance}** суроо\n\n"
            "Иштөөнү улантуу үчүн балансты толуктаңыз."
        ),
        'lang_changed': "✅ Тил Кыргызчага өзгөртүлдү",
        'type_changed': "✅ Режим **{mode}** өзгөртүлдү",
        'select_new_lang': "🌐 Жаңы тилди тандаңыз:",
        'select_new_type': "📋 Жаңы режимди тандаңыз:"
    }
}


@lru_cache(maxsize=128)
def get_message(key: str, lang: str = DEFAULT_LANG, **kwargs) -> str:
    """
    Get a message by key for the specified language.
    
    Uses LRU cache for messages without format arguments.

    Parameters:
        key (str): Message key.
        lang (str): Language code ('ru' or 'kg').
        **kwargs: Format arguments for the message.

    Returns:
        str: Formatted message string.
    """
    lang_messages = MESSAGES.get(lang, MESSAGES[DEFAULT_LANG])
    message = lang_messages.get(key, '')
    
    if kwargs:
        # Clear cache entry for formatted messages (can't cache with kwargs)
        get_message.cache_clear()
        return message.format(**kwargs)
    return message
