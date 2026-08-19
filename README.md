# 🚖 Telegram Taxi Service (Client-Side Bot & Backend)

Полноценная клиентская часть Telegram-бота для сервиса такси с асинхронным бэкендом на FastAPI, базой данных PostgreSQL 16+ и геопространственным движком PostGIS.

---

## 🎯 Ключевые архитектурные принципы

1. **Без Telegram Web App / Mini App**: Клиент полностью взаимодействует с сервисом внутри нативного интерфейса Telegram (Reply Keyboard, Inline Keyboard, Callback Query, Contact Request, Location Request).
2. **Без Firebase**: Полностью исключён.
3. **Без Redis на текущем этапе**: PostgreSQL 16+ с PostGIS является единственным надёжным источником истины (Source of Truth).
4. **Защита от Race Conditions**: Использование транзакций с блокировкой строк (`SELECT ... FOR UPDATE`) и частичных уникальных индексов PostgreSQL (`CREATE UNIQUE INDEX ... WHERE active = 1`).
5. **Мультиязычность (RU / UZ)**: Полная изоляция текстов и кнопок в `app/locales/ru.json` и `app/locales/uz.json`.
6. **PostGIS Геометрия**: Хранение координат в типе `GEOGRAPHY(POINT, 4326)` с соблюдением стандарта `(longitude, latitude)` и поиском водителей через `ST_DWithin` и `ST_Distance`.

---

## 🏗 Архитектура проекта

```text
                         ┌──────────────────┐
                         │      CLIENT      │
                         │     Telegram     │
                         └────────┬─────────┘
                                  │
                                  ▼
                         ┌──────────────────┐
                         │  Telegram Bot    │
                         │   (aiogram 3.x)  │
                         └────────┬─────────┘
                                  │
                                  ▼
                         ┌──────────────────┐
                         │     FastAPI      │
                         │     Backend      │
                         └────────┬─────────┘
                                  │
                                  ▼
                         ┌──────────────────┐
                         │   PostgreSQL     │
                         │    + PostGIS     │
                         └──────────────────┘
                                  │
                                  ▼
                         ┌──────────────────┐
                         │ Driver Location  │
                         │   & Dispatch     │
                         └──────────────────┘
```

---

## 📁 Структура каталогов

```text
.
├── app/
│   ├── __init__.py
│   ├── main.py                     # Инициализация FastAPI и жизненного цикла aiogram
│   ├── config.py                   # Pydantic Settings конфигурация
│   │
│   ├── bot/
│   │   ├── bot_instance.py         # Фабрики Bot и Dispatcher с middlewares
│   │   ├── handlers/
│   │   │   ├── start.py            # /start, deep link ref_{telegram_id}
│   │   │   ├── registration.py     # Обработка контакта (валидация владельца)
│   │   │   ├── language.py         # Выбор языка (RU/UZ)
│   │   │   ├── menu.py             # Главное меню и навигация
│   │   │   ├── taxi.py             # Заказ такси, геолокация, отмена
│   │   │   ├── referral.py         # Реферальная ссылка
│   │   │   └── driver.py           # Раздел «Стать водителем»
│   │   ├── keyboards/
│   │   │   ├── registration.py     # Reply-кнопка отправки контакта
│   │   │   ├── language.py         # Inline-кнопки выбора языка
│   │   │   ├── menu.py             # Главное меню
│   │   │   └── taxi.py             # Кнопка геолокации, отмены заказа
│   │   └── middlewares/
│   │       ├── db.py               # Внедрение асинхронной сессии БД
│   │       └── i18n.py             # Инъекция языка пользователя
│   │
│   ├── api/
│   │   ├── dependencies.py         # Зависимости БД для FastAPI
│   │   └── routes/
│   │       ├── orders.py           # API заказов (создание, отмена, принятие, завершение)
│   │       ├── drivers.py          # API водителей (GPS, статусы, поиск заказов)
│   │       └── users.py            # API пользователей и настроек
│   │
│   ├── database/
│   │   ├── database.py             # Async Engine, sessionmaker, init_db
│   │   ├── models/
│   │   │   ├── base.py             # Declarative Base
│   │   │   ├── user.py             # Модель пользователей (клиентов)
│   │   │   ├── driver.py           # Модель водителей с PostGIS Point
│   │   │   ├── order.py            # Модель заказов с partial unique indexes
│   │   │   ├── order_status.py     # История смены статусов
│   │   │   ├── notification.py     # Дедупликация уведомлений (UNIQUE order_id + status)
│   │   │   └── referral.py         # Реферальные связи
│   │   └── repositories/
│   │       ├── users.py
│   │       ├── drivers.py          # Поиск водителей через PostGIS ST_DWithin
│   │       ├── orders.py           # Атомарные операции с FOR UPDATE
│   │       └── notifications.py
│   │
│   ├── services/
│   │   ├── users.py
│   │   ├── orders.py               # Бизнес-логика жизненного цикла заказа
│   │   ├── dispatch.py             # Диспетчеризация и PostGIS радиус-поиск
│   │   ├── drivers.py
│   │   ├── notifications.py        # Дедуплицированные Telegram-уведомления
│   │   ├── referrals.py
│   │   └── localization.py         # Сервис локализации (RU/UZ)
│   │
│   ├── locales/
│   │   ├── ru.json                 # Русская локализация
│   │   └── uz.json                 # Узбекская локализация
│   │
│   └── utils/
│       └── geo.py                  # Валидация координат, WKT/GeoAlchemy helpers
│
├── migrations/                     # Alembic миграции
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│       └── 001_initial_schema.py   # Инициализация PostGIS и таблиц
│
├── alembic.ini
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
├── .env.example
├── .gitignore
├── run.py                          # Скрипт запуска
└── README.md
```

---

## 🔄 Клиентский сценарий (Flow)

1. `/start` или `/start ref_{telegram_id}`:
   - Проверка наличия пользователя в БД.
   - Если новый: запрос номера через нативную кнопку `📱 Поделиться контактом`.
2. Валидация контакта:
   - Проверка `contact.user_id == message.from_user.id` (чужие и пересланные контакты отклоняются).
   - Создание записи в `users` с `role = 'client'`.
   - Запись реферала при переходе по deep link.
3. Выбор языка:
   - `🇺🇿 O'zbekcha` или `🇷🇺 Русский`.
   - Сохранение `language` в профиле пользователя.
   - Приветственное сообщение: *"Ваш номер успешно зарегистрирован. Хотите вызвать такси?"* с переходом в главное меню.
4. Вызов такси (`🚕 Вызвать такси`):
   - Проверка наличия активного заказа (`active = 1`).
   - Если есть: предупреждение и кнопка `❌ Отменить заказ`.
   - Если нет: запрос текущей геолокации через нативную кнопку `📍 Отправить геолокацию`.
5. Создание заказа:
   - Валидация координат (lat: -90..90, lon: -180..180).
   - Запись в PostGIS: `pickup_location = ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography`.
   - Транзакция создания заказа (`status = 'searching'`, `active = 1`).
   - Запись в `order_status_history`.
   - Вызов `dispatch_order(order_id)` с поиском онлайн-водителей в радиусе 5 км (`ST_DWithin`).
   - Отображение статуса поиска с кнопкой отмены.
6. Уведомления об изменении статусов:
   - `accepted`: уведомление клиенту с именем и телефоном водителя.
   - `driver_arrived`: уведомление *"Водитель приехал и ожидает вас"*.
   - `completed`: уведомление *"Поездка завершена. Спасибо..."* (`active = 0`).
   - `cancelled`: уведомление об отмене.
   - Все уведомления регистрируются в `order_notifications` с ограничением `UNIQUE(order_id, status)` для исключения дублей.

---

## ⚡ Защита от Race Conditions

1. **Один активный заказ на клиента**:
   ```sql
   CREATE UNIQUE INDEX one_active_order_per_client
   ON orders(client_id)
   WHERE active = 1;
   ```
2. **Один активный заказ на водителя**:
   ```sql
   CREATE UNIQUE INDEX one_active_order_per_driver
   ON orders(driver_id)
   WHERE active = 1 AND driver_id IS NOT NULL;
   ```
3. **Атомарное принятие заказа водителем**:
   ```sql
   SELECT * FROM orders WHERE id = :order_id FOR UPDATE;
   -- Проверка status == 'searching', назначение driver_id и переход в status = 'accepted'
   ```

---

## 📡 Диспетчеризация и PostGIS (Поиск водителей)

Поиск доступных водителей в радиусе 5 км со свежими GPS-координатами (не старше 60 секунд):

```sql
SELECT
    d.id,
    d.user_id,
    d.name,
    d.phone,
    ST_Distance(d.current_location, :pickup_location) AS distance_meters
FROM drivers d
WHERE d.is_online = TRUE
  AND d.status = 'online'
  AND d.location_updated_at >= NOW() - (INTERVAL '1 second' * :location_timeout)
  AND ST_DWithin(d.current_location, :pickup_location, :radius_meters)
ORDER BY distance_meters ASC;
```

---

## 🔌 API Endpoints для будущей интеграции водителей

| Метод | Путь | Описание |
|---|---|---|
| `POST` | `/drivers` | Создание профиля водителя |
| `GET` | `/drivers/{driver_id}` | Получение информации о водителе |
| `POST` | `/drivers/location` | Обновление GPS-координат водителя |
| `POST` | `/drivers/status` | Переключение статуса (`online`, `offline`, `busy`) |
| `GET` | `/drivers/orders` | Поиск доступных заказов в радиусе вокруг водителя |
| `POST` | `/orders` | Создание заказа клиентом |
| `GET` | `/orders/{order_id}` | Детали заказа |
| `POST` | `/orders/{order_id}/accept` | Принятие заказа водителем (с `FOR UPDATE` lock) |
| `POST` | `/orders/{order_id}/arrived` | Отметка о прибытии на место посадки |
| `POST` | `/orders/{order_id}/complete` | Завершение поездки |
| `POST` | `/orders/{order_id}/cancel` | Отмена заказа |
| `GET` | `/users/{telegram_id}` | Профиль пользователя |
| `PUT` | `/users/{telegram_id}/language` | Смена языка интерфейса |
| `GET` | `/health` | Проверка статуса сервиса, БД и PostGIS |

---

## 🚀 Быстрый запуск

### 1. Настройка окружения
Создайте файл `.env` на основе `.env.example`:
```bash
cp .env.example .env
```
Заполните токен бота:
```env
BOT_TOKEN=123456789:ABCdefGhIJKlmNoPQRsTUVwxyZ_1234567
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/taxi

# Город по умолчанию и координаты
DEFAULT_CITY=Ташкент
DEFAULT_LAT=41.2995
DEFAULT_LON=69.2401

DRIVER_SEARCH_RADIUS_KM=5.0
DRIVER_LOCATION_TIMEOUT=60
```

### 2. Запуск через Docker Compose (Рекомендуется)
```bash
docker compose up --build -d
```

### 3. Применение миграций Alembic
```bash
docker compose exec app alembic upgrade head
```

### 4. Локальный запуск (без Docker)
```bash
pip install -r requirements.txt
python run.py
```

### 5. Запуск тестов
```bash
python tests/test_components.py
python tests/test_api_and_bot.py
```

---

## 🛡 Безопасность
- **Проверка подлинности контакта**: Бот сверяет `contact.user_id` с отправителем Telegram.
- **Параметризованные SQL-запросы**: Использование SQLAlchemy 2.0 ORM исключает SQL-инъекции.
- **Валидация диапазонов координат**: Проверка широты (-90..90) и долготы (-180..180).
- **Скрытие технических трассировок**: Пользователи получают понятные локализованные сообщения об ошибках.
