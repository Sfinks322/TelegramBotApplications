# 🤖 Telegram Bot — Система IT-заявок для Yandex Cloud

[![Python](https://img.shields.io/badge/Python-3.x-blue)](https://python.org)
[![Yandex Cloud](https://img.shields.io/badge/Yandex-Cloud_Functions-orange)](https://cloud.yandex.ru/services/functions)
[![YDB](https://img.shields.io/badge/YDB-Serverless-green)](https://ydb.tech)

Telegram-бот для создания и отслеживания IT-заявок, работающий **24/7** в Yandex Cloud Functions.

---

## 🚀 Особенности

- 🔄 **Работает круглосуточно** в Yandex Cloud Functions (Serverless)
- 📸 **Поддержка фото** — до 3 снимков к каждой заявке
- 👥 **Роли пользователей** — обычные сотрудники и администраторы
- 📊 **Статистика** — заявки за 24 часа, поиск по админу и месяцу
- 📢 **Уведомления** — админы получают оповещения о новых заявках
- 💬 **Комментарии** — админы могут оставлять комментарии к заявкам

---

## 🛠 Технологии

| Технология | Назначение |
|------------|------------|
| Python 3.x | Язык разработки |
| Yandex Cloud Functions | Бессерверное выполнение 24/7 |
| YDB Serverless | Распределённая база данных |
| Telegram Bot API | Интерфейс взаимодействия |

---

## 🏗 Структура проекта
├── gateway_bot.py # Основной обработчик бота
├── database.py # Работа с YDB (CRUD операции)
├── admin_panel.py # Админ-панель (статистика, управление)
├── notifications.py # Уведомления администраторам
├── ydb_real.py # Реализация YDB запросов
├── ydb_hybrid.py # Гибридный режим работы с YDB
└── requirements.py # Зависимости проекта

## 👤 Автор

**Sfinks322** — [GitHub](https://github.com/Sfinks322)
