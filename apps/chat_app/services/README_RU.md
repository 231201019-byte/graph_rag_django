# RAG System (Graph-First)

Подробная документация backend-части проекта для поиска по архивным материалам,
извлечения фактов в граф и загрузки универсальных карточек документов в галерею.

README отражает текущее состояние кода в текущем репозитории:

- retrieval построен вокруг Neo4j-графа;
- ответы генерируются через OpenAI Responses API;
- upload pipeline галереи: файл -> extraction -> SQLite (`document_cards`) -> Neo4j;
- защита от дублей при повторной загрузке одного и того же файла;
- автоматическая инициализация только неинициализированных документов из `documents/` при старте API;
- ручная реинициализация архива через `/v1/gallery/initialize` по умолчанию запускается в `backward`.

## Содержание

1. [Что делает система](#что-делает-система)
2. [Скриншоты страниц](#скриншоты-страниц)
3. [Актуальная архитектура](#актуальная-архитектура)
4. [Компоненты и структура папок](#компоненты-и-структура-папок)
5. [Требования](#требования)
6. [Быстрый старт](#быстрый-старт)
7. [Переменные окружения](#переменные-окружения)
8. [Запуск API](#запуск-api)
9. [HTTP API: полный обзор](#http-api-полный-обзор)
10. [Галерея: upload и дедупликация](#галерея-upload-и-дедупликация)
11. [Инициализация графа и архива](#инициализация-графа-и-архива)
12. [Smoke-тесты и проверка качества](#smoke-тесты-и-проверка-качества)
13. [Telegram-бот](#telegram-бот)
14. [Хранилища данных](#хранилища-данных)
15. [Траблшутинг](#траблшутинг)
16. [Важно знать о текущих ограничениях](#важно-знать-о-текущих-ограничениях)

## Что делает система

Система решает три большие задачи:

1. Поиск и ответ на вопросы по архивным/правовым данным.
2. Построение и использование графа фактов (triplets) в Neo4j.
3. Ведение галереи карточек документов через загрузку файлов и текста.

Поддерживаются сценарии:

- текстовый вопрос;
- вопрос по документу (локальный файл);
- вопрос по изображению;
- потоковая выдача ответа (SSE);
- загрузка карточки в галерею через multipart.

## Скриншоты страниц

### Чат

![Чат](./chat.png)

### Архив

![Архив](./archive.png)

### Карта

![Карта](./map.png)

### Что изменилось в UI

- страницы `Чат`, `Архив` и `Карта` используют единый header-компонент;
- навигационные кнопки в header центрируются относительно всей ширины страницы;
- в архиве действие реинициализации убрано в меню (иконка `...`) и оставлен один пункт: `Реинициализировать архив`.

## Актуальная архитектура

### High-level поток

```mermaid
flowchart LR
    U[Client] --> API[FastAPI api/app.py]
    API --> S[ArchiveGPTSearch]
    S --> LLM[LLMHelper / OpenAI Responses]
    S --> G[ArchiveGraphSearcher / Neo4j]
  S --> M[Milvus abstract template index]

    API --> GR[GalleryRepository / SQLite]
    API --> G

    D[Local docs/images] --> LLM
```

### Детализированный retrieval pipeline

```mermaid
flowchart TD
    Q[User query] --> EX1[LLM: extract abstract templates]
    Q --> EX2[LLM: extract named entities]

    EX1 --> MT[Milvus: abstract template ANN search]
    MT --> GM[ArchiveGraphSearcher: template-based match]
    EX2 --> GM

    GM --> H{Concrete triplets found?}
    H -- Yes --> CTX[Build retrieval context]
    H -- No --> FB[Fallback: graph keyword search]
    FB --> CTX

    CTX --> FINAL[LLM final response]
```

### Как работает retrieval

Для `llm/search` система делает graph-first retrieval:

1. LLM извлекает абстрактные relation templates из запроса.
2. LLM извлекает именованные сущности запроса.
3. Абстрактные шаблоны ищутся в предвекторизованном Milvus-индексе.
4. `ArchiveGraphSearcher` разворачивает найденные шаблоны в concrete relation-edges из Neo4j.
5. Если template-match пустой, используется fallback keyword-поиск по графу.
6. В режиме `llm` LLM формирует финальный ответ на основе retrieval context.

### Как формируется контекст для финального ответа

В prompt на финальный ответ передаются:

- все релевантные concrete triplets из retrieval;
- полный текст только для top-k источников (настраивается `RAG_FULL_SOURCE_DOCS_K`).

Это снижает шум и ограничивает размер контекста, сохраняя приоритет важных источников.

```mermaid
flowchart LR
  T[Concrete triplets] --> TOP[Top source docs full text]
  T --> RANK[Ranked sources]
  RANK --> WIN[Sources rank 6..10]

  Q[Search queries] --> VS[Milvus chunk search]
  WIN --> SA[Source-aware chunks]
  VS --> SA
  VS --> GL[Independent best chunks]

  T --> P[Final LLM prompt]
  TOP --> P
  SA --> P
  GL --> P
```

### Поведение при недоступном Neo4j

Если параметры Neo4j не заданы или соединение падает,
`ArchiveGraphSearcher` переключается на in-memory fallback.

Это полезно для локального smoke/разработки, но для продакшена рекомендуется
стабильный Neo4j.

## Компоненты и структура папок

Ключевые модули:

- `api/app.py` — FastAPI endpoints, включая gallery upload/list.
- `searchers/search.py` — orchestration retrieval + LLM (`llm/search`).
- `aitools/llm.py` — OpenAI helper, extraction, routing, triplet logic.
- `databases/graph_db.py` — Neo4j retrieval/upsert слой.
- `databases/graph_init.py` — preload/init графа из test_data.
- `databases/milvus_db.py` — Milvus индексы (включая abstract template ANN).
- `databases/milvus_init.py` — синхронизация abstract templates в Milvus.
- `databases/gallery_db.py` — SQLite-репозиторий карточек галереи.
- `bot/*` — Telegram bot и обработчики.
- `test_data/*` — seed, документы, тестовые запросы, smoke-утилиты.

Упрощенное дерево:

```text

├── api/
│   └── app.py
├── aitools/
│   ├── embedder.py
│   └── llm.py
├── bot/
│   ├── bot.py
│   ├── handlers.py
│   ├── keyboards.py
│   ├── messages.py
│   └── states.py
├── confs/
│   └── config.py
├── databases/
│   ├── db.py
│   ├── graph_db.py
│   ├── graph_init.py
│   ├── gallery_db.py
│   └── init.sql
├── searchers/
│   └── search.py
├── test_data/
│   ├── README.md
│   ├── queries.md
│   ├── run_queries_smoke.py
│   └── documents/
├── .env.example
├── requirements.txt
├── run_api.py
└── run_bot.py
```

## Требования

- Python 3.10+
- pip
- доступ к OpenAI API
- Neo4j 5.x (рекомендуется для полноценного retrieval)
- MySQL (только если используете Telegram-бота с user/balance)

## Быстрый старт

### 1) Установка зависимостей

Из корня репозитория:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### 2) Настройка окружения

```bash
cp .env.example .env
```

Заполните минимум:

```env
OPENAI_API_KEY=...
OPENAI_MODEL_NANO=gpt-4.1-mini

NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=...
NEO4J_DATABASE=neo4j
```

Опционально, если хотите работать без онлайн-загрузки модели с HuggingFace,
можно сохранить EmbeddingGemma в zip и подключать её локально:

```bash
python3.10 -m tools.embedding_model_zip pack \
  --model google/embeddinggemma-300m \
  --output ./artifacts/embeddinggemma-300m.zip
```

И затем добавить в `.env`:

```env
EMBEDDING_MODEL_ZIP_PATH=./artifacts/embeddinggemma-300m.zip
# optional
EMBEDDING_MODEL_EXTRACT_DIR=~/.cache/archive-gpt/embedding-models
```

### 3) (Опционально) предварительная загрузка графа

```bash
python -m databases.graph_init --smoke-check
```

Без аргументов скрипт загружает relations + seed + documents из `test_data`.

### 4) Запуск API

```bash
uvicorn api.app:app --host 127.0.0.1 --port 8000
```

Swagger: `http://127.0.0.1:8000/docs`

## Переменные окружения

Ниже перечислены ключевые переменные из `confs/config.py` и `.env.example`.

| Переменная | Обязательна | По умолчанию | Назначение |
|---|---:|---|---|
| `OPENAI_API_KEY` | Да | - | Ключ OpenAI для Responses API |
| `OPENAI_MODEL_NANO` | Нет | `gpt-4.1-mini` | Модель для routing/extraction/ответов |
| `OPENAI_BASE_URL` | Нет | пусто | Кастомный endpoint OpenAI-совместимого шлюза |
| `NEO4J_URI` | Желательно | - | Адрес Neo4j (`bolt://...`) |
| `NEO4J_USER` | Желательно | - | Пользователь Neo4j |
| `NEO4J_PASSWORD` | Желательно | - | Пароль Neo4j |
| `NEO4J_DATABASE` | Нет | `neo4j` (если задано в среде) | База/namespace Neo4j |
| `MILVUS_DB_PATH` | Нет | `milvus_archive_gpt.db` | Локальный файл Milvus для template-индекса |
| `MILVUS_ABSTRACT_COLLECTION` | Нет | `abstract_triplet_templates` | Коллекция предвекторизованных абстрактных триплетов |
| `MILVUS_CHUNK_COLLECTION` | Нет | `document_chunks` | Коллекция векторных документных чанков |
| `EMBEDDING_MODEL_NAME` | Нет | `google/embeddinggemma-300m` | Источник модели эмбеддингов (HF id или локальная папка) |
| `EMBEDDING_MODEL_ZIP_PATH` | Нет | пусто | Путь к zip-архиву модели; при наличии runtime загрузит модель из архива |
| `EMBEDDING_MODEL_EXTRACT_DIR` | Нет | `~/.cache/archive-gpt/embedding-models` | Куда распаковывать zip с моделью |
| `RAG_FULL_SOURCE_DOCS_K` | Нет | `2` | Сколько top-source документов добавлять полным текстом |
| `RAG_CONCRETE_TRIPLETS_LIMIT` | Нет | `0` | Лимит concrete triplets в контексте (`0` = без лимита) |
| `RAG_VECTOR_SEARCH_TOP_K` | Нет | `80` | Сколько chunk-кандидатов читать из Milvus на запрос |
| `RAG_VECTOR_SOURCE_RANK_START` | Нет | `6` | Начало окна рангов источников triplet retrieval для source-aware chunks |
| `RAG_VECTOR_SOURCE_RANK_END` | Нет | `10` | Конец окна рангов источников triplet retrieval для source-aware chunks |
| `RAG_VECTOR_SOURCE_CHUNKS_K` | Нет | `5` | Сколько chunks брать из окна источников 6..10 |
| `RAG_VECTOR_GLOBAL_CHUNKS_K` | Нет | `5` | Сколько независимых chunks добавлять поверх triplet-context |
| `RAG_VECTOR_CHUNK_WORDS` | Нет | `50` | Размер word-chunk при индексации документов в Milvus |
| `RAG_VECTOR_CHUNK_OVERLAP` | Нет | `10` | Overlap в словах между соседними chunks |
| `RAG_VECTOR_MAX_CHUNKS_PER_DOC` | Нет | `120` | Максимум векторных chunks на документ |
| `GALLERY_DB_PATH` | Нет | `databases/gallery.db` | SQLite-файл для карточек галереи |
| `TELEGRAM_BOT_TOKEN` | Для бота | - | Токен Telegram-бота |
| `DB_HOST/DB_PORT/DB_USER/DB_PASSWORD/DB_NAME` | Для бота | - | MySQL для пользователей бота |
| `API_HOST/API_PORT/API_WORKERS` | Нет | из `.env.example` | Параметры запуска API-скриптов |
| `FRONTEND_PORT` | Нет | `3000` | Порт фронтенда |
| `ARCHIVE_GPT_API_URL` | Нет | `http://localhost:8000` | URL backend для frontend runtime |

Примечание: в `.env.example` сохранены и legacy Azure-переменные. Текущий runtime
в этом backend ориентирован на `OPENAI_*`.

## Запуск API

### Рекомендуемый способ

Из корня репозитория:

```bash
uvicorn api.app:app --host 0.0.0.0 --port 8000
```

### Альтернатива через скрипт

```bash
python run_api.py --host 0.0.0.0 --port 8000 --reload
```

### Важно про import path

Запуск из старого рабочего каталога или со старым PYTHONPATH может приводить
к ошибке импортов:

```bash
uvicorn api.app:app ...
```

может падать с `ModuleNotFoundError: datascience`.

Используйте запуск из корня проекта с модулем `api.app:app`.

## HTTP API: полный обзор

Базовый URL в примерах: `http://127.0.0.1:8000`

### Схема обработки текстового запроса

```mermaid
sequenceDiagram
  participant C as Client
  participant API as FastAPI /v1/query
  participant S as ArchiveGPTSearch
  participant G as Neo4j Graph
  participant M as Milvus
  participant O as OpenAI Responses

  C->>API: POST /v1/query
  API->>S: route(query, type, lang)
  S->>O: extract templates/entities
  S->>M: template ANN search
  S->>G: concrete triplets retrieval
  S->>M: optional chunk retrieval
  S->>O: final answer generation
  O-->>S: answer text
  S-->>API: text + response_id
  API-->>C: JSON response
```

### 1) Health

`GET /health`

Пример:

```bash
curl -sS http://127.0.0.1:8000/health
```

### 2) Данные графа для визуализации

`GET /v1/graph/visualization?limit=500&offset=0&search=`

Назначение:

- отдать ребра в формате `object_name -> relation_type -> subject_name`;
- отдать узлы (`nodes`) для прямой подачи в graph widgets;
- поддержать пагинацию (`limit/offset`) и текстовый фильтр (`search`).

Пример:

```bash
curl -sS "http://127.0.0.1:8000/v1/graph/visualization?limit=200&offset=0&search=байтемиров"
```

Фрагмент ответа:

```json
{
  "nodes": [
    {"id": "Байтемиров Асан Жумабекович", "label": "Байтемиров Асан Жумабекович", "type": "human"},
    {"id": "1937", "label": "1937", "type": "year"}
  ],
  "edges": [
    {
      "source": "Байтемиров Асан Жумабекович",
      "target": "1937",
      "object_name": "Байтемиров Асан Жумабекович",
      "relation_type": "arrested in year",
      "subject_name": "1937",
      "object_type": "human",
      "subject_type": "year",
      "sources": ["delo_baytemirova.txt"],
      "confidence": 0.95
    }
  ],
  "total_edges": 1,
  "limit": 200,
  "offset": 0,
  "search": "байтемиров"
}
```

### 3) Текстовый запрос

`POST /v1/query`

Поля:

- `query` — текст вопроса;
- `type` — `llm` или `search`;
- `lang` — `ru` или `kg`;
- `previous_response_id` — опционально для продолжения диалога.

Пример:

```bash
curl -sS -X POST http://127.0.0.1:8000/v1/query \
  -H "Content-Type: application/json" \
  -d '{
    "query": "За что арестовали Байтемирова?",
    "type": "llm",
    "lang": "ru"
  }'
```

### 4) Текстовый стриминг (SSE)

`POST /v1/query/stream`

Пример:

```bash
curl -N -X POST http://127.0.0.1:8000/v1/query/stream \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Сделай краткое резюме по делу",
    "type": "llm",
    "lang": "ru"
  }'
```

Типы SSE-событий:

- `delta`
- `done`
- `error`

### 5) Запрос по документу

`POST /v1/query/doc`

Поля:

- `query`
- `file_url` (локальный путь к файлу)
- `type` (`llm`)
- `lang`
- `previous_response_id` (опционально)

Пример:

```bash
curl -sS -X POST http://127.0.0.1:8000/v1/query/doc \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Извлеки ключевые факты",
    "file_url": "test_data/documents/delo_baytemirova.txt",
    "type": "llm",
    "lang": "ru"
  }'
```

Поддерживаются локальные форматы: `.txt/.md/.markdown/.json/.csv/.tsv/.log/.rst/.yaml/.yml/.xml/.html/.htm/.docx/.pdf`.

### 6) Стриминг по документу (SSE)

`POST /v1/query/doc/stream`

Формат такой же, как у `/v1/query/stream`, но с `file_url`.

### 7) Запрос по изображению

`POST /v1/query/image`

Поля:

- `query`
- `image_url` (URL или локальный путь)
- `type` (`llm`)
- `lang`
- `previous_response_id` (опционально)

Пример:

```bash
curl -sS -X POST http://127.0.0.1:8000/v1/query/image \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Что написано на скане?",
    "image_url": "https://example.com/scan.jpg",
    "type": "llm",
    "lang": "ru"
  }'
```

### 8) Стриминг по изображению (SSE)

`POST /v1/query/image/stream`

### 9) Галерея: список карточек

`GET /v1/gallery/cards?limit=100&offset=0`

Параметры:

- `limit` — 1..500
- `offset` — от 0

Пример:

```bash
curl -sS "http://127.0.0.1:8000/v1/gallery/cards?limit=20&offset=0"
```

### 10) Галерея: загрузка карточки из файла

`POST /v1/gallery/cards/upload?lang=ru`

Content-Type: `multipart/form-data`

Поля:

- `file` — обязательный файл
- `lang` — `ru` или `kg` (query-параметр)

Допустимые расширения для upload endpoint:

- `.txt`
- `.md`
- `.markdown`
- `.pdf`
- `.docx`

Пример:

```bash
curl -sS -X POST "http://127.0.0.1:8000/v1/gallery/cards/upload?lang=ru" \
  -F "file=@test_data/documents/delo_baytemirova.txt;type=text/plain"
```

### 11) Галерея: ручная реинициализация из `documents/`

`POST /v1/gallery/initialize`

Поля:

- `mode` — `forward`, `backward`, `forward_backward` (по умолчанию `backward`);
- `lang` — `ru` или `kg`.

Пример:

```bash
curl -sS -X POST http://127.0.0.1:8000/v1/gallery/initialize \
  -H "Content-Type: application/json" \
  -d '{
    "mode": "backward",
    "lang": "ru"
  }'
```

Важно:

- при старте API автоматически выполняется инициализация только новых документов из `documents/`;
- ручной endpoint используется для принудительной реинициализации всего набора документов.

## Галерея: upload и дедупликация

Pipeline в `/v1/gallery/cards/upload`:

1. API принимает файл и проверяет формат.
2. Считается `sha256` от сырого содержимого.
3. Быстрая проверка дубля по `content_hash` в SQLite.
4. Если не найдено: извлечение текста (`LLMHelper.get_doc_data`).
5. Извлечение структуры карточки (`LLMHelper.extract_document_card`).
6. Проверка дубля по `title + source`.
7. Если найдена карточка без hash — `content_hash` дописывается в существующую строку.
8. Если дубля нет — новая карточка пишется в SQLite.
9. Текст документа конвертируется в triplets и upsert-ится в Neo4j.

```mermaid
flowchart TD
  U[Upload file] --> H[Compute sha256]
  H --> D1{Duplicate by content_hash?}
  D1 -- Yes --> R1[Return existing card]
  D1 -- No --> TX[Extract text]

  TX --> EC[Extract document card]
  EC --> D2{Duplicate by title + source?}
  D2 -- Yes --> R2[Return existing card]
  D2 -- No --> SQL[Insert card into SQLite]
  SQL --> NEO[Upsert deterministic triplets to Neo4j]
  NEO --> DONE[Return created card]
```

Поведение при дубле:

- API возвращает уже существующую карточку;
- `graph_triplets_upserted` будет `0`;
- повторная запись в SQLite не создается.

SQLite-таблица: `document_cards`.

Ключевые поля карточки:

- `title`
- `short_description`
- `source`
- `content_hash`
- `status` (`verified`, `pending`, `draft`)

## Инициализация графа и архива

### Автоматическая инициализация архива (при старте API)

При запуске FastAPI автоматически вызывается синхронизация `documents/`:

- режим прохода: `forward`;
- обрабатываются только неинициализированные документы;
- уже существующие карточки не пересоздаются.

Это поведение реализовано в `api/app.py` через startup-hook.

### Ручная реинициализация архива

Для принудительной пересинхронизации используйте endpoint `/v1/gallery/initialize`.
В текущем UI архива это действие доступно через меню `...` как
`Реинициализировать архив` и отправляет `mode=backward`.

Скрипт: `databases/graph_init.py`

```mermaid
flowchart LR
  DOC[documents dir] --> PARSE[Parse documents]

  PARSE --> TRIP[Triplets from docs]
  PARSE --> CH[Word chunks 50/10]

  TRIP --> GR
  GR --> N[(Neo4j)]

  CH --> EMB[EmbeddingGemma Retrieval-document]
  EMB --> MC[(Milvus document_chunks)]

  AT[Abstract templates] --> MINIT[milvus_init sync]
  MINIT --> MA[(Milvus abstract templates)]
```

### Быстрая загрузка (documents only)

```bash
python -m databases.graph_init
```

### С smoke-check

```bash
python -m databases.graph_init --smoke-check
```

### Параметризованная загрузка из documents

```bash
python -m databases.graph_init \
  --documents-dir test_data/documents \
  --max-chunks-per-doc 18

# Синхронизация предвекторизованных abstract templates в Milvus
python -m databases.milvus_init --verify-search --limit 4000
```

## Smoke-тесты и проверка качества

Скрипт: `test_data/run_queries_smoke.py`

Что делает:

1. preload графа только из `test_data/documents`;
2. чтение тест-кейсов из `test_data/queries.md`;
3. прогон вопросов через `ArchiveGPTSearch`;
4. отчёт с pass-rate.

Пример:

```bash
python test_data/run_queries_smoke.py \
  --mode llm \
  --top-k 5 \
  --n-llm-questions 3 \
  --full-source-docs-k 2 \
  --min-pass-rate 0.20
```

Для подробного вывода ответов:

```bash
python test_data/run_queries_smoke.py --show-full-responses
```

## Telegram-бот

Если нужен бот:

1. заполните `TELEGRAM_BOT_TOKEN`;
2. поднимите MySQL и примените `databases/init.sql`;
3. запустите:

```bash
python run_bot.py
```

## Хранилища данных

### Neo4j

- хранит `Entity`-узлы и `RELATED_TO`-связи;
- relation хранит `relation_type`, `evidence`, `confidence`, `sources`.

### Milvus

- хранит предвекторизованные абстрактные шаблоны `object|relation_type|subject`;
- используется в `search_by_abstract_relations` для ускоренного выбора top-k шаблонов;
- хранит document chunks (word chunking 50/10) для независимого vector retrieval;
- в query-контексте (`llm`) поддерживается гибрид:
  top-k full docs по triplet-ranked источникам + chunks из источников 6..10
  + независимые best chunks;
- пересинхронизация выполняется утилитой `databases/milvus_init.py`.

### SQLite (галерея)

- путь задается `GALLERY_DB_PATH`;
- таблица `document_cards` создается автоматически;
- включен уникальный индекс по `content_hash`.

### MySQL (бот)

- таблица `users` (баланс, язык, режим, история).

## Траблшутинг

### Ошибка: ModuleNotFoundError: datascience

Симптом:

```text
uvicorn api.app:app ...
ModuleNotFoundError: No module named 'datascience'
```

Причина: legacy import path из старых запусков/скриптов.

Решение: запускать из корня репозитория и использовать актуальные модули:

```bash
uvicorn api.app:app --host 127.0.0.1 --port 8000
```

### Ошибка: 415 Unsupported Media Type при upload карточки

Причина: расширение файла не из разрешенного списка.

Решение: используйте `.txt/.md/.markdown/.pdf/.docx`.

### Ошибка: 422 Failed to extract text from uploaded file

Проверьте:

- что файл не пустой;
- что формат действительно поддержан;
- что файл читается локально процессом API.

### Ошибка: пустые результаты retrieval

Проверьте:

- что граф инициализирован (`graph_init.py`);
- что Neo4j доступен по `NEO4J_*`;
- что запрос не слишком общий (попробуйте режим `llm`).

### Дубли в старой базе галереи

Новая логика предотвращает новые дубли на upload. Исторические дубли,
которые уже были в базе до включения дедупликации, можно удалить
отдельным cleanup-скриптом.

## Важно знать о текущих ограничениях

1. Документный endpoint работает с локальными файлами, а не с произвольными
   внешними URL-файлами.
2. Формат gallery upload ограничен фиксированным списком расширений.
3. Качество extraction зависит от качества OCR/текста и структуры документа.
4. Retrieval остается graph-first:
  - abstract template ranking идет через Milvus pre-vectorized index,
    при недоступности есть fallback на локальный cosine scoring;
  - дополнительно работает vector retrieval по document chunks в Milvus
    (source-aware chunks для источников ранга 6..10 и независимые best chunks).

---

Если нужно, следующим шагом можно вынести отдельно:

- `README_API.md` с JSON-схемами всех запросов/ответов,
- `README_DEPLOY.md` с docker/systemd/nginx сценарием,
- `README_GALLERY.md` с правилами модерации и нормализации карточек.
