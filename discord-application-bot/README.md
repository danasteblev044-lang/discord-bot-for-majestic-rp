# Discord Application Bot

Бот для системы заявок на Discord сервере.

## Установка

```bash
pip install -r requirements.txt
```

## Настройка

Отредактируйте `config.json`:

```json
{
  "token": "YOUR_BOT_TOKEN",
  "guild_id": 123456789,
  "application_channel_id": 123456789,
  "log_channel_id": 123456789,
  "application_category_id": 123456789,
  "moderator_role_ids": [111111111, 222222222],
  "voice_channel_ids": [333333333, 444444444],
  "glory_logo_url": "https://ссылка-на-логотип.png",
  "categories": [
    {"label": "za9vk1 - Основная заявка", "value": "main"}
  ]
}
```

Или создайте `.env` файл с токеном:
```
BOT_TOKEN=your_token_here
```

## Запуск

```bash
python bot.py
```

## Структура файлов

```
discord-application-bot/
├── bot.py              # Точка входа
├── config.json         # Конфигурация
├── config_loader.py    # Загрузка конфига
├── models.py           # Модели данных
├── storage.py          # Хранилище (JSON)
├── validator.py        # Валидация данных
├── channel_manager.py  # Управление каналами
├── log_manager.py      # Логирование
├── handlers.py         # Обработка заявок
├── views.py            # UI компоненты (кнопки, модалки, селекты)
├── requirements.txt
└── data/
    └── applications.json
```

## Права бота

Боту необходимы права:
- `Manage Channels` — создание/удаление каналов заявок
- `Manage Roles` — настройка прав доступа к каналам
- `Send Messages` — отправка сообщений
- `Manage Messages` — удаление старых сообщений при перезапуске
- `Read Message History` — чтение истории для очистки
