# SMM Content Planner Bot

Личный телеграм-бот для планирования контента с AI-ассистентом на базе Claude.

## Архитектура

```
┌─────────────────────────────────────────────────────────┐
│                     Telegram Bot                         │
│  /start  /plan  /content  /today  /week  [URL message]  │
└────────────────────────┬────────────────────────────────┘
                         │
          ┌──────────────┼──────────────┐
          ▼              ▼              ▼
   ┌─────────────┐ ┌──────────┐ ┌─────────────┐
   │  Planning   │ │ Content  │ │    Links    │
   │  Handler    │ │ Handler  │ │  Handler   │
   │ (FSM state) │ │          │ │ URL detect │
   └──────┬──────┘ └────┬─────┘ └──────┬──────┘
          │              │              │
          ▼              │              ▼
   ┌─────────────┐       │       ┌─────────────┐
   │  AI Planner │       │       │  Mark as    │
   │  (Claude)   │       │       │  Published  │
   └──────┬──────┘       │       └─────────────┘
          │              │
          └──────────────┤
                         ▼
              ┌──────────────────┐
              │  SQLite Database │
              │  users           │
              │  content_items   │
              │  planning_sessions│
              └──────────────────┘
                         ▲
                         │
              ┌──────────────────┐
              │   APScheduler    │
              │  - Reminders     │
              │    every 30 min  │
              │  - Daily digest  │
              │    at 09:00 MSK  │
              └──────────────────┘
```

## Логика работы

### Планирование контента
1. `/plan` → открывается AI-сессия с Claude
2. Пользователь рассказывает о платформах, нише, частоте
3. Claude предлагает конкретные темы с дедлайнами
4. При подтверждении — создаются записи в `content_items`
5. Сессию можно продолжить в любой момент

### Напоминания
- **За 24 часа**: одно предупреждение о скором дедлайне
- **Просрочено**: напоминание каждые 3 часа до публикации
- **Ежедневный дайджест**: в 9:00 МСК — обзор на сегодня

### Публикация
- Пользователь отправляет ссылку в чат
- Бот определяет URL, показывает список незакрытых задач
- Пользователь выбирает, к какой публикации относится ссылка
- Статус меняется на `published`, напоминания прекращаются

## Структура файлов

```
├── main.py                 # Точка входа
├── config.py               # Настройки из .env
├── database/
│   ├── models.py           # SQLAlchemy модели (User, ContentItem, PlanningSession)
│   └── repository.py       # Все операции с БД (async)
├── ai/
│   └── planner.py          # Интеграция с Claude API
├── bot/
│   ├── states.py           # FSM: PlanningStates.in_session
│   ├── keyboards.py        # Inline и Reply клавиатуры
│   └── handlers/
│       ├── start.py        # /start, /help
│       ├── planning.py     # /plan + AI-сессия
│       ├── content.py      # /content, /today, /week
│       └── links.py        # Определение URL → публикация
└── services/
    └── scheduler.py        # APScheduler: reminders + digest
```

## Быстрый старт

### 1. Получи токены

- **Telegram Bot Token**: создай бота у [@BotFather](https://t.me/BotFather)
- **Anthropic API Key**: [console.anthropic.com](https://console.anthropic.com/)

### 2. Установи зависимости

```bash
pip install -r requirements.txt
```

### 3. Создай `.env`

```bash
cp .env.example .env
# Отредактируй .env — вставь BOT_TOKEN и ANTHROPIC_API_KEY
```

### 4. Запусти

```bash
python main.py
```

## Роадмап

- [ ] Выбор часового пояса через `/settings`
- [ ] Время дайджеста под пользователя
- [ ] Шаблоны контент-планов по нишам
- [ ] Экспорт плана в таблицу (Google Sheets / CSV)
- [ ] Статистика публикаций
- [ ] Интеграция с Instagram / Telegram Channels API для авто-проверки публикации
