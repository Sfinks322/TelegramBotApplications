import os
import json
import time
from datetime import datetime
import requests

print("=" * 60)
print("🤖 TELEGRAM BOT FOR USERS")
print("=" * 60)

# ==== КОНФИГУРАЦИЯ ТОКЕНА ====
TELEGRAM_TOKEN = os.getenv('API_TOKEN')

if TELEGRAM_TOKEN:
    TELEGRAM_API_URL = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"
    print(f"✅ Telegram token loaded from API_TOKEN ({len(TELEGRAM_TOKEN)} chars)")
else:
    print("❌ API_TOKEN not found in environment variables!")
    print("ℹ️ Available env vars:", list(os.environ.keys()))
    TELEGRAM_API_URL = None
# =============================

# Импортируем модули
from database import (
    save_request_to_db, get_user_requests_from_db,
    get_user_stats, ADMIN_IDS, save_user_full_name,
    get_user_full_name
)
from notifications import send_notification_to_admins
from admin_panel import init_admin_panel

# Инициализируем админ-панель
if TELEGRAM_API_URL:
    init_admin_panel(TELEGRAM_API_URL)

# Категории заявок с эмодзи
CATEGORIES = {
    '1': '🖨️ Поменять картридж',
    '2': '💻 Проблема с компьютером', 
    '3': '📡 Проблема с интернетом',
    '4': '📄 Печать документов',
    '5': '🔐 Сброс пароля',
    '6': '📱 Настройка телефона',
    '7': '🛠️ Другое'
}

# Состояния пользователей
user_states = {}

# Состояния для поиска по заявкам
search_states = {}

# ==================== КНОПКИ ====================

def get_main_keyboard(user_id):
    """Основная клавиатура"""
    keyboard = {
        'keyboard': [],
        'resize_keyboard': True
    }
    
    # Кнопки для обычных пользователей
    if user_id not in ADMIN_IDS:
        keyboard['keyboard'] = [
            [{'text': '📝 Создать заявку'}],
            [{'text': '📋 Мои заявки'}]
        ]
    # Кнопки для администраторов
    else:
        keyboard['keyboard'] = [
            [{'text': '📝 Создать заявку'}],
            [{'text': '📈 Статистика'}, {'text': '🆕 Новые'}],
            [{'text': '🔄 В работе'}]
        ]
    
    return keyboard

def get_stats_keyboard():
    """Клавиатура для нового меню статистики"""
    return {
        'keyboard': [
            [{'text': '⏱ За 24 часа'}],
            [{'text': '🔍 Поиск по заявкам'}],
            [{'text': '🔙 Назад'}]
        ],
        'resize_keyboard': True
    }

def get_categories_keyboard():
    """Клавиатура выбора категории"""
    keyboard = {
        'keyboard': [
            [
                {'text': '🖨️ Картридж'}, 
                {'text': '💻 Компьютер'}
            ],
            [
                {'text': '📡 Интернет'}, 
                {'text': '📄 Печать'}
            ],
            [
                {'text': '🔐 Пароль'}, 
                {'text': '📱 Телефон'}
            ],
            [
                {'text': '🛠️ Другое'}, 
                {'text': '❌ Отмена'}
            ]
        ],
        'resize_keyboard': True
    }
    return keyboard

def get_back_keyboard():
    """Кнопка Назад"""
    return {
        'keyboard': [[{'text': '🔙 Назад'}]],
        'resize_keyboard': True
    }

def send_message(chat_id, text, reply_markup=None, parse_mode=None):
    """Отправка сообщения через Telegram API"""
    if not TELEGRAM_API_URL:
        print(f"⚠️ Cannot send message: Telegram token not configured")
        return None
    
    payload = {
        'chat_id': chat_id,
        'text': text
    }
    
    if reply_markup:
        payload['reply_markup'] = json.dumps(reply_markup)
    
    if parse_mode:
        payload['parse_mode'] = parse_mode
    
    try:
        response = requests.post(f"{TELEGRAM_API_URL}/sendMessage", json=payload, timeout=5)
        return response.json()
    except Exception as e:
        print(f"❌ Error sending message: {e}")
        return None

def send_photo(chat_id, photo_file_id, caption=None, reply_markup=None):
    """Отправка фото через Telegram API"""
    if not TELEGRAM_API_URL:
        print(f"⚠️ Cannot send photo: Telegram token not configured")
        return None
    
    payload = {
        'chat_id': chat_id,
        'photo': photo_file_id
    }
    
    if caption:
        payload['caption'] = caption
    
    if reply_markup:
        payload['reply_markup'] = json.dumps(reply_markup)
    
    try:
        response = requests.post(f"{TELEGRAM_API_URL}/sendPhoto", json=payload, timeout=10)
        return response.json()
    except Exception as e:
        print(f"❌ Error sending photo: {e}")
        return None

# ==================== ФОРМАТИРОВАНИЕ ====================

def format_datetime(timestamp):
    """Форматирование времени в правильный формат (Москва UTC+3)"""
    try:
        dt_utc = datetime.utcfromtimestamp(timestamp)
        dt_moscow = dt_utc.replace(hour=dt_utc.hour + 3)
        return dt_moscow.strftime("%d.%m.%Y %H:%M")
    except Exception as e:
        print(f"❌ Error formatting datetime: {e}")
        return f"Время не указано"

def format_user_request(request):
    """Форматирование заявки для пользователя"""
    lines = []
    lines.append(f"📋 *Заявка #{request['request_id']}*")
    lines.append(f"📂 {request['category']}")
    
    if request.get('department'):
        lines.append(f"🏢 *Отдел:* {request['department']}")
    
    if request.get('description'):
        desc = request['description']
        if len(desc) > 80:
            desc = desc[:80] + "..."
        lines.append(f"📝 {desc}")
    
    # Показываем информацию об админе, если есть
    if request.get('admin_username') or request.get('admin_full_name'):
        admin_display = request.get('admin_username') or request.get('admin_full_name')
        lines.append(f"👨‍💻 *Админ:* {admin_display}")
    
    lines.append(f"📊 {request.get('status', '🆕 Новая')}")
    lines.append(f"🕐 {format_datetime(request['created_at'])}")
    
    return "\n".join(lines)

def format_stats_request(request):
    """Форматирование заявки для статистики (без кнопок)"""
    lines = []
    lines.append(f"📋 *Заявка #{request['request_id']}*")
    lines.append(f"📂 {request['category']}")
    
    if request.get('full_name'):
        lines.append(f"👤 *ФИО:* {request['full_name']}")
    
    if request.get('department'):
        lines.append(f"🏢 *Отдел:* {request['department']}")
    
    if request.get('admin_username'):
        lines.append(f"👨‍💻 *Выполнил:* @{request['admin_username']}")
    elif request.get('admin_full_name'):
        lines.append(f"👨‍💻 *Выполнил:* {request['admin_full_name']}")
    
    if request.get('description'):
        desc = request['description']
        if len(desc) > 100:
            desc = desc[:100] + "..."
        lines.append(f"📝 *Описание:* {desc}")
    
    lines.append(f"📊 *Статус:* {request.get('status', '🆕 Новая')}")
    lines.append(f"📅 *Создана:* {format_datetime(request['created_at'])}")
    
    if request.get('updated_at') and request.get('updated_at') != request.get('created_at'):
        lines.append(f"✅ *Выполнена:* {format_datetime(request['updated_at'])}")
    
    if request.get('admin_comment'):
        lines.append(f"💬 *Комментарий:* {request['admin_comment']}")
    
    return "\n".join(lines)

# ==================== ОБРАБОТЧИКИ КОМАНД ====================

def handle_start(user_id, chat_id, username, first_name):
    """Обработка команды /start"""
    print(f"👤 User: {user_id} (@{username}) - {first_name}")
    
    # Проверяем, есть ли у пользователя ФИО
    full_name = get_user_full_name(user_id)
    
    if not full_name and user_id not in ADMIN_IDS:
        # Запрашиваем ФИО
        user_states[user_id] = {
            'state': 'awaiting_full_name',
            'data': {}
        }
        
        welcome_text = "👋 *Добро пожаловать в систему заявок IT-отдела!*\n\n"
        welcome_text += "Для начала работы введите ваше *ФИО*:"
        
        send_message(
            chat_id, 
            welcome_text,
            parse_mode='Markdown'
        )
    else:
        # ФИО уже есть, показываем главное меню
        welcome_text = "👋 *Добро пожаловать в систему заявок IT-отдела!*\n\n"
        welcome_text += "Я помогу вам создать заявку на техническую помощь.\n\n"
        welcome_text += "🎯 *Используйте кнопки ниже:*"
        
        send_message(
            chat_id, 
            welcome_text,
            reply_markup=get_main_keyboard(user_id),
            parse_mode='Markdown'
        )

def handle_full_name_input(user_id, chat_id, full_name):
    """Обработка ввода ФИО"""
    print(f"📝 Received full name for user {user_id}: {full_name}")
    
    # Сохраняем ФИО
    save_user_full_name(user_id, full_name)
    
    # Очищаем состояние
    user_states.pop(user_id, None)
    
    # Показываем главное меню
    welcome_text = "✅ *ФИО сохранено!*\n\n"
    welcome_text += "👋 *Добро пожаловать в систему заявок IT-отдела!*\n\n"
    welcome_text += "Я помогу вам создать заявку на техническую помощь.\n\n"
    welcome_text += "🎯 *Используйте кнопки ниже:*"
    
    send_message(
        chat_id,
        welcome_text,
        reply_markup=get_main_keyboard(user_id),
        parse_mode='Markdown'
    )

def handle_help(user_id, chat_id):
    """Обработка команды /help"""
    help_text = "🆘 *Помощь*\n\n"
    help_text += "📝 *Создать заявку* - нажмите кнопку 'Создать заявку'\n"
    help_text += "📋 *Мои заявки* - просмотр ваших заявок\n\n"
    
    if user_id in ADMIN_IDS:
        help_text += "👑 *Для администраторов:*\n"
        help_text += "• Используйте кнопки 'Статистика', 'Новые', 'В работе'\n"
        help_text += "• *Админ-панель* - /admin\n"
    
    send_message(chat_id, help_text, parse_mode='Markdown')

def handle_request(user_id, chat_id):
    """Обработка создания заявки"""
    # Проверяем, есть ли ФИО у пользователя
    full_name = get_user_full_name(user_id)
    
    if not full_name and user_id not in ADMIN_IDS:
        # Если нет ФИО, отправляем на его ввод
        user_states[user_id] = {
            'state': 'awaiting_full_name',
            'data': {}
        }
        
        send_message(
            chat_id,
            "⚠️ Для создания заявки сначала введите ваше *ФИО*:",
            parse_mode='Markdown'
        )
        return
    
    user_states[user_id] = {
        'state': 'awaiting_category',
        'data': {
            'photo_file_ids': []  # Инициализируем массив для фото
        }
    }
    
    text = "📝 *Создание заявки*\n\n"
    text += "Выберите категорию:"
    
    send_message(
        chat_id,
        text,
        reply_markup=get_categories_keyboard(),
        parse_mode='Markdown'
    )

def handle_myrequests(user_id, chat_id):
    """Обработка просмотра заявок пользователя"""
    if user_id in ADMIN_IDS:
        send_message(
            chat_id,
            "👑 Используйте админские кнопки для просмотра заявок",
            reply_markup=get_main_keyboard(user_id)
        )
        return
    
    requests = get_user_requests_from_db(user_id, limit=10)
    
    if not requests:
        send_message(
            chat_id,
            "📭 У вас пока нет заявок.\n\nНажмите 'Создать заявку' чтобы создать первую!",
            reply_markup=get_main_keyboard(user_id)
        )
        return
    
    text = f"📋 *Ваши заявки ({len(requests)})*\n\n"
    
    for i, req in enumerate(requests, 1):
        text += f"{i}. {format_user_request(req)}\n\n"
    
    text += "📊 *Отслеживайте статус ваших заявок здесь!*\n"
    text += "📢 *Вы получите уведомление при изменении статуса*"
    
    send_message(
        chat_id,
        text,
        reply_markup=get_main_keyboard(user_id),
        parse_mode='Markdown'
    )

def handle_stats_menu(user_id, chat_id):
    """Обработка вызова меню статистики"""
    if user_id not in ADMIN_IDS:
        return
    
    text = "📊 *Меню статистики*\n\n"
    text += "Выберите нужный раздел:"
    
    send_message(
        chat_id,
        text,
        reply_markup=get_stats_keyboard(),
        parse_mode='Markdown'
    )

def handle_last_24h(user_id, chat_id):
    """Обработка запроса заявок за 24 часа"""
    if user_id not in ADMIN_IDS:
        return
    
    from database import get_requests_last_24h
    
    requests = get_requests_last_24h(limit=50)
    
    if not requests:
        send_message(
            chat_id,
            "⏱ За последние 24 часа заявок нет.",
            reply_markup=get_stats_keyboard()
        )
        return
    
    send_message(
        chat_id,
        f"⏱ *Заявки за последние 24 часа ({len(requests)})*",
        parse_mode='Markdown'
    )
    
    # Отправляем каждую заявку отдельным сообщением без кнопок
    for req in requests:
        text = format_stats_request(req)
        send_message(chat_id, text, parse_mode='Markdown')
    
    send_message(
        chat_id,
        "📊 Выберите действие:",
        reply_markup=get_stats_keyboard()
    )

def handle_search_init(user_id, chat_id):
    """Инициализация поиска по заявкам"""
    if user_id not in ADMIN_IDS:
        return
    
    search_states[user_id] = {'state': 'awaiting_search_input'}
    
    text = "🔍 *Поиск по заявкам*\n\n"
    text += "Введите данные в формате:\n"
    text += "`@username MM.YYYY`\n\n"
    
    send_message(
        chat_id,
        text,
        reply_markup=get_back_keyboard(),
        parse_mode='Markdown'
    )

def handle_search_input(user_id, chat_id, text):
    """Обработка ввода для поиска"""
    if user_id not in search_states or search_states[user_id]['state'] != 'awaiting_search_input':
        return False
    
    if text == '🔙 Назад':
        search_states.pop(user_id, None)
        handle_stats_menu(user_id, chat_id)
        return True
    
    # Парсим ввод: @username MM.YYYY
    parts = text.strip().split()
    if len(parts) != 2:
        send_message(
            chat_id,
            "❌ Неверный формат. Используйте: `@username MM.YYYY`",
            parse_mode='Markdown'
        )
        return True
    
    username_part = parts[0]
    date_part = parts[1]
    
    # Проверяем username
    if not username_part.startswith('@'):
        send_message(
            chat_id,
            "❌ Username должен начинаться с @",
            parse_mode='Markdown'
        )
        return True
    
    admin_username = username_part[1:]  # убираем @
    
    # Парсим дату
    try:
        month, year = map(int, date_part.split('.'))
        if month < 1 or month > 12 or year < 2000 or year > 2100:
            raise ValueError
    except:
        send_message(
            chat_id,
            "❌ Неверный формат даты. Используйте MM.YYYY (например 02.2026)",
            parse_mode='Markdown'
        )
        return True
    
    from database import get_requests_by_admin_and_month
    
    requests = get_requests_by_admin_and_month(admin_username, month, year, limit=100)
    
    if not requests:
        send_message(
            chat_id,
            f"🔍 Заявок, выполненных @{admin_username} за {month:02d}.{year} не найдено.",
            reply_markup=get_stats_keyboard()
        )
    else:
        send_message(
            chat_id,
            f"🔍 *Заявки, выполненные @{admin_username} за {month:02d}.{year} ({len(requests)})*",
            parse_mode='Markdown'
        )
        
        # Отправляем каждую заявку отдельным сообщением
        for req in requests:
            text = format_stats_request(req)
            send_message(chat_id, text, parse_mode='Markdown')
        
        send_message(
            chat_id,
            "📊 Выберите действие:",
            reply_markup=get_stats_keyboard()
        )
    
    search_states.pop(user_id, None)
    return True

def handle_category_selection(user_id, chat_id, category_text):
    """Обработка выбора категории"""
    category_map = {
        '🖨️ Картридж': '🖨️ Поменять картридж',
        '💻 Компьютер': '💻 Проблема с компьютером',
        '📡 Интернет': '📡 Проблема с интернетом',
        '📄 Печать': '📄 Печать документов',
        '🔐 Пароль': '🔐 Сброс пароля',
        '📱 Телефон': '📱 Настройка телефона',
        '🛠️ Другое': '🛠️ Другое',
        '❌ Отмена': None
    }
    
    if category_text not in category_map:
        send_message(
            chat_id,
            "❌ Пожалуйста, выберите категорию из списка.",
            reply_markup=get_categories_keyboard()
        )
        return
    
    if category_text == '❌ Отмена':
        user_states.pop(user_id, None)
        send_message(
            chat_id,
            "❌ Создание заявки отменено.",
            reply_markup=get_main_keyboard(user_id)
        )
        return
    
    category = category_map[category_text]
    
    # Переходим к запросу номера отдела
    user_states[user_id] = {
        'state': 'awaiting_department',
        'data': {
            'category': category,
            'photo_file_ids': user_states[user_id]['data'].get('photo_file_ids', [])
        }
    }
    
    send_message(
        chat_id,
        f"📂 *Категория:* {category}\n\n"
        "🏢 Введите *номер вашего отдела*:",
        reply_markup=get_back_keyboard(),
        parse_mode='Markdown'
    )

def handle_department_input(user_id, chat_id, department):
    """Обработка ввода номера отдела"""
    if user_id not in user_states or user_states[user_id]['state'] != 'awaiting_department':
        send_message(
            chat_id,
            "❌ Ошибка. Начните создание заявки заново.",
            reply_markup=get_main_keyboard(user_id)
        )
        return
    
    if department == '🔙 Назад':
        user_states[user_id] = {
            'state': 'awaiting_category',
            'data': {
                'photo_file_ids': user_states[user_id]['data'].get('photo_file_ids', [])
            }
        }
        send_message(
            chat_id,
            "Выберите категорию:",
            reply_markup=get_categories_keyboard()
        )
        return
    
    # Сохраняем отдел и переходим к описанию
    user_states[user_id]['data']['department'] = department
    user_states[user_id]['state'] = 'awaiting_description'
    
    send_message(
        chat_id,
        f"🏢 *Отдел:* {department}\n\n"
        "📝 Теперь опишите проблему подробнее.\n"
        "Вы также можете прикрепить до 3 фото (отправляйте фото вместе с описанием или отдельно):",
        reply_markup=get_back_keyboard(),
        parse_mode='Markdown'
    )

def handle_photo(user_id, chat_id, photo_file_id):
    """Обработка фото для заявки"""
    if user_id not in user_states:
        send_message(chat_id, "❌ Сначала начните создание заявки через кнопку 'Создать заявку'")
        return
    
    state = user_states[user_id]['state']
    
    # Принимаем фото на любом этапе после выбора категории
    if state in ['awaiting_department', 'awaiting_description']:
        photo_ids = user_states[user_id]['data'].get('photo_file_ids', [])
        
        # Проверяем лимит в 3 фото
        if len(photo_ids) >= 3:
            send_message(chat_id, "⚠️ Вы можете прикрепить не более 3 фото. Остальные фото не будут сохранены.")
            return
        
        photo_ids.append(photo_file_id)
        user_states[user_id]['data']['photo_file_ids'] = photo_ids
        print(f"📸 Photo saved for user {user_id}. Total: {len(photo_ids)}/3")

def handle_description(user_id, chat_id, username, first_name, description):
    """Обработка описания заявки"""
    if user_id not in user_states or user_states[user_id]['state'] != 'awaiting_description':
        send_message(
            chat_id,
            "❌ Ошибка. Начните создание заявки заново.",
            reply_markup=get_main_keyboard(user_id)
        )
        return
    
    if description == '🔙 Назад':
        user_states[user_id]['state'] = 'awaiting_department'
        send_message(
            chat_id,
            "🏢 Введите *номер вашего отдела*:",
            reply_markup=get_back_keyboard(),
            parse_mode='Markdown'
        )
        return
    
    # Получаем данные из состояния
    category = user_states[user_id]['data']['category']
    department = user_states[user_id]['data']['department']
    photo_file_ids = user_states[user_id]['data'].get('photo_file_ids', [])
    
    # Получаем ФИО пользователя
    full_name = get_user_full_name(user_id)
    
    # Создание заявки
    request_id = int(time.time() * 1000)
    created_at = int(time.time())
    
    request_data = {
        'request_id': request_id,
        'user_id': user_id,
        'username': username or '',
        'first_name': first_name or '',
        'full_name': full_name,
        'category': category,
        'description': description,
        'department': department,
        'photo_file_ids': photo_file_ids,
        'created_at': created_at,
        'status': '🆕 Новая'
    }
    
    print(f"📝 Creating request: #{request_id}")
    print(f"👤 User: {username} ({full_name}), Dept: {department}, Photos: {len(photo_file_ids)}")
    
    # Сохранение в YDB
    save_result = save_request_to_db(request_data)
    
    # Очистка состояния
    user_states.pop(user_id, None)
    
    if save_result:
        # Уведомление администраторов
        send_notification_to_admins(request_data)
        
        # Ответ пользователю
        response_text = f"✅ *Заявка создана успешно!*\n\n"
        response_text += f"📋 Номер заявки: #{request_id}\n"
        response_text += f"📂 Категория: {category}\n"
        response_text += f"🏢 Отдел: {department}\n"
        
        if photo_file_ids:
            response_text += f"📷 Прикреплено фото: {len(photo_file_ids)} шт.\n"
        
        response_text += f"📊 Статус: 🆕 Новая\n"
        response_text += f"🕐 Время: {format_datetime(created_at)}\n\n"
        response_text += "📌 *Отслеживайте статус заявки в разделе 'Мои заявки'*\n"
        response_text += "📢 *Вы получите уведомление при изменении статуса*"
        
        send_message(
            chat_id,
            response_text,
            reply_markup=get_main_keyboard(user_id),
            parse_mode='Markdown'
        )
    else:
        send_message(
            chat_id,
            "❌ Не удалось сохранить заявку. Попробуйте позже.",
            reply_markup=get_main_keyboard(user_id)
        )

# ==================== ОСНОВНОЙ ОБРАБОТЧИК ====================

def handler(event, context):
    """Основной обработчик Cloud Functions"""
    print("=" * 60)
    print("🚀 BOT HANDLER CALLED")
    print("=" * 60)
    
    try:
        update = json.loads(event['body'])
        
        # Обработка callback query
        if 'callback_query' in update:
            from admin_panel import handle_callback_query
            callback_query = update['callback_query']
            user_id = callback_query['from']['id']
            chat_id = callback_query['message']['chat']['id']
            message_id = callback_query['message']['message_id']
            
            print(f"🔄 Callback from user: {user_id}")
            print(f"📝 Callback data: {callback_query.get('data')}")
            
            handle_callback_query(callback_query, user_id, chat_id, message_id)
            return {
                'statusCode': 200,
                'body': json.dumps({'ok': True})
            }
        
        # Обработка обычных сообщений
        elif 'message' in update:
            message = update['message']
            chat_id = message['chat']['id']
            user_id = message['from']['id']
            username = message['from'].get('username', '')
            first_name = message['from'].get('first_name', '')
            
            # Проверяем, есть ли фото в сообщении
            if 'photo' in message:
                # Берем самое большое фото (последнее в массиве)
                photo_file_id = message['photo'][-1]['file_id']
                print(f"📸 Received photo from user {user_id}: {photo_file_id}")
                handle_photo(user_id, chat_id, photo_file_id)
                
                # Если есть текст вместе с фото, обрабатываем и его
                if 'caption' in message:
                    text = message['caption'].strip()
                else:
                    text = None
            else:
                text = message.get('text', '').strip()
            
            print(f"📦 Update ID: {update.get('update_id')}")
            print(f"👤 User: {user_id} (@{username})")
            print(f"💬 Text: {repr(text)}")
            print(f"🔐 Is admin: {user_id in ADMIN_IDS}")
            
            # Импортируем admin_comment_states для проверки
            from admin_panel import admin_comment_states
            
            # Обработка команд
            if text and text.startswith('/'):
                command = text.split('@')[0].lower()
                
                if command == '/start':
                    handle_start(user_id, chat_id, username, first_name)
                elif command == '/help':
                    handle_help(user_id, chat_id)
                elif command == '/request':
                    handle_request(user_id, chat_id)
                elif command == '/myrequests':
                    handle_myrequests(user_id, chat_id)
                elif command == '/admin':
                    from admin_panel import handle_admin
                    handle_admin(user_id, chat_id)
                else:
                    send_message(
                        chat_id,
                        "❌ Неизвестная команда. Используйте кнопки ниже.",
                        reply_markup=get_main_keyboard(user_id)
                    )
            
            # Обработка кнопок главного меню
            elif text == '📝 Создать заявку':
                handle_request(user_id, chat_id)
            elif text == '📋 Мои заявки':
                handle_myrequests(user_id, chat_id)
            
            # Админские кнопки
            elif text == '📈 Статистика' and user_id in ADMIN_IDS:
                handle_stats_menu(user_id, chat_id)
            elif text == '🆕 Новые' and user_id in ADMIN_IDS:
                from admin_panel import handle_new_requests
                handle_new_requests(user_id, chat_id)
            elif text == '🔄 В работе' and user_id in ADMIN_IDS:
                from admin_panel import handle_in_progress_requests
                handle_in_progress_requests(user_id, chat_id)
            
            # Кнопки меню статистики
            elif text == '⏱ За 24 часа' and user_id in ADMIN_IDS:
                handle_last_24h(user_id, chat_id)
            elif text == '🔍 Поиск по заявкам' and user_id in ADMIN_IDS:
                handle_search_init(user_id, chat_id)
            
            # Обработка комментариев от администратора
            elif user_id in admin_comment_states:
                from admin_panel import handle_admin_comment
                print(f"💬 Admin comment from {user_id}: {text}")
                handle_admin_comment(user_id, chat_id, text)
            
            # Обработка поискового ввода
            elif user_id in search_states:
                handle_search_input(user_id, chat_id, text)
            
            elif text == '🔙 Назад':
                if user_id in search_states:
                    search_states.pop(user_id, None)
                send_message(
                    chat_id,
                    "Главное меню:",
                    reply_markup=get_main_keyboard(user_id)
                )
            
            # Обработка состояний создания заявки (только текст)
            elif text and user_id in user_states:
                state = user_states[user_id]['state']
                
                if state == 'awaiting_full_name':
                    handle_full_name_input(user_id, chat_id, text)
                elif state == 'awaiting_category':
                    handle_category_selection(user_id, chat_id, text)
                elif state == 'awaiting_department':
                    handle_department_input(user_id, chat_id, text)
                elif state == 'awaiting_description':
                    handle_description(user_id, chat_id, username, first_name, text)
            
            # Если ничего не подошло
            else:
                send_message(
                    chat_id,
                    "👋 Используйте кнопки ниже:",
                    reply_markup=get_main_keyboard(user_id)
                )
            
            print("📤 Sending response to user")
        else:
            print("⚠️ No message or callback in update")
        
        return {
            'statusCode': 200,
            'body': json.dumps({'ok': True})
        }
        
    except Exception as e:
        print(f"❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }

print("✅ BOT MODULE LOADED SUCCESSFULLY")
print("=" * 60)