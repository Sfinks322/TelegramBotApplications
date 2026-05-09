import json
import requests
from datetime import datetime
import time

print("=" * 60)
print("👑 ADMIN PANEL MODULE")
print("=" * 60)

# Импортируем из database
from database import (
    update_request_status,
    get_request_by_id,
    get_new_requests, get_in_progress_requests,
    ADMIN_IDS, get_user_full_name, get_user_username
)
from notifications import send_status_notification_to_user

# Глобальная переменная для API URL (будет установлена из gateway_bot.py)
TELEGRAM_API_URL = None

# Хранилище временных состояний для комментариев админов
admin_comment_states = {}

def init_admin_panel(telegram_api_url):
    """Инициализация админ-панели"""
    global TELEGRAM_API_URL
    TELEGRAM_API_URL = telegram_api_url
    print(f"✅ Admin panel initialized")

def send_message(chat_id, text, reply_markup=None, parse_mode=None):
    """Отправка сообщения через Telegram API"""
    if not TELEGRAM_API_URL:
        print(f"⚠️ Admin panel: Cannot send message - TELEGRAM_API_URL not set")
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
        print(f"❌ Admin panel: Error sending message: {e}")
        return None

def send_photo(chat_id, photo_file_id, caption=None):
    """Отправка фото через Telegram API"""
    if not TELEGRAM_API_URL:
        print(f"⚠️ Admin panel: Cannot send photo - TELEGRAM_API_URL not set")
        return None
    
    payload = {
        'chat_id': chat_id,
        'photo': photo_file_id
    }
    
    if caption:
        payload['caption'] = caption
    
    try:
        response = requests.post(f"{TELEGRAM_API_URL}/sendPhoto", json=payload, timeout=10)
        return response.json()
    except Exception as e:
        print(f"❌ Admin panel: Error sending photo: {e}")
        return None

def answer_callback_query(callback_query_id, text=None, show_alert=False):
    """Ответ на callback query"""
    if not TELEGRAM_API_URL:
        return None
    
    payload = {
        'callback_query_id': callback_query_id
    }
    
    if text:
        payload['text'] = text
    
    if show_alert:
        payload['show_alert'] = show_alert
    
    try:
        response = requests.post(f"{TELEGRAM_API_URL}/answerCallbackQuery", json=payload, timeout=3)
        return response.json()
    except Exception as e:
        print(f"❌ Admin panel: Error answering callback: {e}")
        return None

def edit_message_reply_markup(chat_id, message_id, reply_markup):
    """Изменение reply_markup сообщения"""
    if not TELEGRAM_API_URL:
        return None
    
    payload = {
        'chat_id': chat_id,
        'message_id': message_id,
        'reply_markup': json.dumps(reply_markup)
    }
    
    try:
        response = requests.post(f"{TELEGRAM_API_URL}/editMessageReplyMarkup", json=payload, timeout=3)
        return response.json()
    except Exception as e:
        print(f"❌ Admin panel: Error editing message: {e}")
        return None

def edit_message_text(chat_id, message_id, text, parse_mode=None):
    """Редактирование текста сообщения"""
    if not TELEGRAM_API_URL:
        return None
    
    payload = {
        'chat_id': chat_id,
        'message_id': message_id,
        'text': text
    }
    
    if parse_mode:
        payload['parse_mode'] = parse_mode
    
    try:
        response = requests.post(f"{TELEGRAM_API_URL}/editMessageText", json=payload, timeout=3)
        return response.json()
    except Exception as e:
        print(f"❌ Admin panel: Error editing message text: {e}")
        return None

def delete_message(chat_id, message_id):
    """Удаление сообщения"""
    if not TELEGRAM_API_URL:
        print(f"⚠️ Cannot delete message: TELEGRAM_API_URL not set")
        return False
    
    payload = {
        'chat_id': chat_id,
        'message_id': message_id
    }
    
    try:
        response = requests.post(f"{TELEGRAM_API_URL}/deleteMessage", json=payload, timeout=3)
        result = response.json()
        
        if result.get('ok'):
            print(f"✅ Message {message_id} deleted successfully")
            return True
        else:
            print(f"❌ Failed to delete message: {result.get('description', 'Unknown error')}")
            return False
            
    except Exception as e:
        print(f"❌ Error deleting message: {e}")
        return False

def fade_out_message(chat_id, message_id, request_id, status):
    """Эффект постепенного исчезновения заявки"""
    try:
        if status == '✅ Выполнена':
            icon = "✅"
            action_text = "выполнена"
        elif status == '❌ Отменена':
            icon = "❌"
            action_text = "отменена"
        elif status == '🔄 В работе':
            icon = "🔄"
            action_text = "взята в работу"
        else:
            icon = "⚡"
            action_text = "обработана"
        
        edit_message_text(chat_id, message_id, 
                         f"{icon} *Обработка заявки #{request_id}...*",
                         parse_mode='Markdown')
        time.sleep(0.5)
        
        edit_message_text(chat_id, message_id,
                         f"{icon} *Заявка #{request_id} {action_text}*\n\n"
                         f"⏱️ Сообщение удаляется...",
                         parse_mode='Markdown')
        time.sleep(1)
        
        delete_message(chat_id, message_id)
        
        print(f"✨ Сообщение #{request_id} плавно удалено")
        return True
        
    except Exception as e:
        print(f"❌ Error in fade out: {e}")
        delete_message(chat_id, message_id)
        return False

def format_datetime(timestamp):
    """Форматирование времени в правильный формат (Москва UTC+3)"""
    try:
        dt_utc = datetime.utcfromtimestamp(timestamp)
        dt_moscow = dt_utc.replace(hour=dt_utc.hour + 3)
        return dt_moscow.strftime("%d.%m.%Y %H:%M")
    except Exception as e:
        print(f"❌ Error formatting datetime: {e}")
        return f"Время не указано"

def format_admin_request(request):
    """Форматирование заявки для администратора"""
    username = request.get('username', '')
    first_name = request.get('first_name', '')
    full_name = request.get('full_name', '')
    department = request.get('department', '')
    photo_count = len(request.get('photo_file_ids', []))
    
    user_info = f"@{username}" if username else first_name or f"ID: {request['user_id']}"
    
    lines = []
    lines.append(f"📋 *#{request['request_id']}* - {request['category']}")
    lines.append(f"👤 *Пользователь:* {user_info}")
    
    if full_name:
        lines.append(f"👤 *ФИО:* {full_name}")
    
    if department:
        lines.append(f"🏢 *Отдел:* {department}")
    
    if request.get('description'):
        desc = request['description']
        if len(desc) > 60:
            desc = desc[:60] + "..."
        lines.append(f"📝 *Описание:* {desc}")
    
    if photo_count > 0:
        lines.append(f"📷 *Фото:* {photo_count} шт.")
    
    lines.append(f"📊 *Статус:* {request.get('status', '🆕 Новая')}")
    lines.append(f"🕐 *Создана:* {format_datetime(request['created_at'])}")
    
    return "\n".join(lines)

def get_admin_request_keyboard(request_id, has_photos=False):
    """Inline-кнопки для управления новой заявкой"""
    keyboard = {
        'inline_keyboard': [
            [
                {'text': '✅ Выполнена', 'callback_data': f'complete_{request_id}'},
                {'text': '🔄 В работе', 'callback_data': f'progress_{request_id}'}
            ]
        ]
    }
    
    if has_photos:
        keyboard['inline_keyboard'].append([
            {'text': '📷 Показать фото', 'callback_data': f'show_photos_{request_id}'}
        ])
    
    keyboard['inline_keyboard'].append([
        {'text': '❌ Отменить', 'callback_data': f'cancel_{request_id}'}
    ])
    
    return keyboard

def get_in_progress_request_keyboard(request_id, has_photos=False):
    """Inline-кнопки для управления заявкой в работе"""
    keyboard = {
        'inline_keyboard': [
            [
                {'text': '✅ Выполнена', 'callback_data': f'complete_{request_id}'},
                {'text': '❌ Отменить', 'callback_data': f'cancel_{request_id}'}
            ]
        ]
    }
    
    if has_photos:
        keyboard['inline_keyboard'].append([
            {'text': '📷 Показать фото', 'callback_data': f'show_photos_{request_id}'}
        ])
    
    return keyboard

def handle_new_requests(user_id, chat_id):
    """Обработка просмотра НОВЫХ заявок"""
    if user_id not in ADMIN_IDS:
        send_message(chat_id, "⛔ У вас нет прав доступа.")
        return
    
    requests = get_new_requests(limit=20)
    
    if not requests:
        send_message(chat_id, "📭 Новых заявок пока нет.")
        return
    
    requests.sort(key=lambda x: x['created_at'], reverse=False)
    
    for req in requests:
        text = format_admin_request(req)
        has_photos = len(req.get('photo_file_ids', [])) > 0
        
        send_message(
            chat_id,
            text,
            reply_markup=get_admin_request_keyboard(req['request_id'], has_photos),
            parse_mode='Markdown'
        )
    
    summary_text = f"🆕 Новые заявки ({len(requests)})"
    send_message(chat_id, summary_text, parse_mode='Markdown')

def handle_in_progress_requests(user_id, chat_id):
    """Обработка просмотра заявок В РАБОТЕ"""
    if user_id not in ADMIN_IDS:
        send_message(chat_id, "⛔ У вас нет прав доступа.")
        return
    
    requests = get_in_progress_requests(limit=20)
    
    if not requests:
        send_message(chat_id, "📭 Заявок в работе пока нет.")
        return
    
    requests.sort(key=lambda x: x['created_at'], reverse=False)
    
    for req in requests:
        text = format_admin_request(req)
        has_photos = len(req.get('photo_file_ids', [])) > 0
        
        send_message(
            chat_id,
            text,
            reply_markup=get_in_progress_request_keyboard(req['request_id'], has_photos),
            parse_mode='Markdown'
        )
    
    summary_text = f"🔄 Заявки в работе ({len(requests)})"
    send_message(chat_id, summary_text, parse_mode='Markdown')

def handle_admin(user_id, chat_id):
    """Обработка команды /admin"""
    if user_id not in ADMIN_IDS:
        send_message(chat_id, "⛔ У вас нет прав доступа.")
        return
    
    admin_text = "👑 *Панель администратора*\n\n"
    admin_text += "📋 *Доступные действия:*\n"
    admin_text += "• *🆕 Новые* - только новые заявки\n"
    admin_text += "• *🔄 В работе* - заявки в работе\n"
    admin_text += "• *📈 Статистика* - расширенная статистика\n\n"
    admin_text += "⚡️ *Управление статусами через кнопки под заявками:*\n"
    admin_text += "• ✅ *Выполнена* - заявка выполнена\n"
    admin_text += "• 🔄 *В работе* - приступили к выполнению\n"
    admin_text += "• ❌ *Отменить* - отмена заявки\n"
    admin_text += "• 📷 *Показать фото* - просмотр фото к заявке\n\n"
    admin_text += "📝 *При изменении статуса можно оставить комментарий*\n"
    admin_text += "✨ *После обработки заявка автоматически удалится из чата*"
    
    send_message(chat_id, admin_text, parse_mode='Markdown')

def handle_show_photos(user_id, chat_id, request_id):
    """Показ всех фото заявки"""
    print(f"📷 Showing photos for request #{request_id}")
    
    request_info = get_request_by_id(request_id)
    if not request_info:
        send_message(chat_id, f"❌ Заявка #{request_id} не найдена")
        return
    
    photo_file_ids = request_info.get('photo_file_ids', [])
    
    if not photo_file_ids:
        send_message(chat_id, f"📷 К заявке #{request_id} нет прикрепленных фото")
        return
    
    caption = f"📷 Фото к заявке #{request_id}"
    
    for i, file_id in enumerate(photo_file_ids, 1):
        photo_caption = f"{caption} ({i}/{len(photo_file_ids)})" if len(photo_file_ids) > 1 else caption
        send_photo(chat_id, file_id, photo_caption)
        time.sleep(0.5)

# ========== ОБНОВЛЕННЫЕ ФУНКЦИИ ==========

def handle_callback_query(callback_query, user_id, chat_id, message_id):
    """Обработка callback query"""
    callback_data = callback_query.get('data', '')
    
    print(f"🔄 Admin panel callback: {callback_data} from user {user_id}")
    
    answer_callback_query(callback_query['id'], "🔄 Обработка...")
    
    if not callback_data:
        return
    
    try:
        # Проверяем, что это за действие
        if callback_data.startswith('show_photos_'):
            request_id = int(callback_data.replace('show_photos_', ''))
            handle_show_photos(user_id, chat_id, request_id)
            answer_callback_query(callback_query['id'], "📷 Загружаю фото...")
            return
        
        # Обычные действия: complete_, progress_, cancel_
        action, request_id_str = callback_data.split('_', 1)
        request_id = int(request_id_str)
        
        request_info = get_request_by_id(request_id)
        if not request_info:
            answer_callback_query(callback_query['id'], f"❌ Заявка #{request_id} не найдена", show_alert=True)
            return
        
        if action == 'complete':
            action_text = "✅ Выполнена"
            prompt = "✏️ Введите комментарий к заявке (или отправьте пустое сообщение, чтобы пропустить):"
        elif action == 'progress':
            action_text = "🔄 В работе"
            prompt = "✏️ Введите комментарий к заявке (или отправьте пустое сообщение, чтобы пропустить):"
        elif action == 'cancel':
            action_text = "❌ Отменена"
            prompt = "✏️ Введите причину отмены (или отправьте пустое сообщение, чтобы пропустить):"
        else:
            answer_callback_query(callback_query['id'], "❌ Неизвестное действие", show_alert=True)
            return
        
        # Отправляем сообщение с запросом комментария
        sent_message = send_message(
            chat_id,
            f"{action_text}\n\n{prompt}",
            reply_markup={'keyboard': [[{'text': '⏭ Пропустить'}]], 'resize_keyboard': True}
        )
        
        # Сохраняем состояние для ожидания комментария
        state_data = {
            'request_id': request_id,
            'action': action,
            'action_text': action_text,
            'message_id': message_id,
            'request_info': request_info
        }
        
        # Добавляем ID отправленного сообщения, если удалось отправить
        if sent_message and isinstance(sent_message, dict) and sent_message.get('ok'):
            prompt_message_id = sent_message['result']['message_id']
            state_data['prompt_message_id'] = prompt_message_id
            print(f"📝 Prompt message ID: {prompt_message_id}")
        
        admin_comment_states[user_id] = state_data
        
        answer_callback_query(callback_query['id'], f"✏️ Введите комментарий")
            
    except ValueError as e:
        print(f"❌ Error parsing callback data: {e}")
        answer_callback_query(callback_query['id'], "❌ Ошибка обработки", show_alert=True)
    except Exception as e:
        print(f"❌ Error in callback handler: {e}")
        answer_callback_query(callback_query['id'], "❌ Ошибка сервера", show_alert=True)

def handle_admin_comment(user_id, chat_id, text):
    """Обработка комментария от администратора"""
    
    if user_id not in admin_comment_states:
        print(f"⚠️ No comment state found for user {user_id}")
        return False
    
    state = admin_comment_states[user_id]
    request_id = state['request_id']
    action = state['action']
    message_id = state['message_id']
    prompt_message_id = state.get('prompt_message_id')  # ID сообщения с запросом
    request_info = state['request_info']
    
    if action == 'complete':
        new_status = '✅ Выполнена'
        emoji = "✅"
    elif action == 'progress':
        new_status = '🔄 В работе'
        emoji = "🔄"
    elif action == 'cancel':
        new_status = '❌ Отменена'
        emoji = "❌"
    else:
        return False
    
    if text == '⏭ Пропустить':
        comment = None
        print(f"⏭ Admin skipped comment for #{request_id}")
    else:
        comment = text
        print(f"💬 Admin comment for #{request_id}: {comment[:50]}...")
    
    print(f"🔄 Updating request #{request_id} -> {new_status}")
    
    # Получаем данные админа
    admin_id = user_id
    admin_username = get_user_username(user_id)
    admin_full_name = get_user_full_name(user_id)
    
    print(f"👤 Admin info: username={admin_username}, full_name={admin_full_name}")
    
    if update_request_status(request_id, new_status, admin_id, admin_username, admin_full_name):
        print(f"✅ Status updated successfully")
        
        user_notified = send_status_notification_to_user(
            request_info['user_id'], 
            request_id, 
            new_status,
            comment,
            admin_username,
            admin_full_name
        )
        
        # Удаляем сообщение с заявкой (с эффектом)
        fade_out_message(chat_id, message_id, request_id, new_status)
        
        # Удаляем сообщение с запросом комментария
        if prompt_message_id:
            delete_message(chat_id, prompt_message_id)
            print(f"✅ Prompt message {prompt_message_id} deleted")
        
        # Отправляем постоянное подтверждение админу
        user_display = f"@{request_info.get('username', '')}" if request_info.get('username') else request_info.get('first_name', f"ID: {request_info['user_id']}")
        full_name = request_info.get('full_name', '')
        department = request_info.get('department', '')
        
        confirm_text = f"{emoji} *Заявка обработана*\n\n"
        confirm_text += f"📋 *Номер:* #{request_id}\n"
        confirm_text += f"📂 *Категория:* {request_info['category']}\n"
        confirm_text += f"👤 *Пользователь:* {user_display}\n"
        
        if full_name:
            confirm_text += f"👤 *ФИО:* {full_name}\n"
        if department:
            confirm_text += f"🏢 *Отдел:* {department}\n"
            
        confirm_text += f"📊 *Статус:* {new_status}\n"
        confirm_text += f"🕐 *Время обработки:* {format_datetime(time.time())}\n"
        
        if comment:
            confirm_text += f"\n💬 *Комментарий:* {comment}\n"
        
        if admin_username:
            confirm_text += f"\n👨‍💻 *Администратор:* @{admin_username}"
        elif admin_full_name:
            confirm_text += f"\n👨‍💻 *Администратор:* {admin_full_name}"
        
        if user_notified:
            confirm_text += f"\n📤 *Пользователь уведомлен*"
        else:
            confirm_text += f"\n⚠️ *Не удалось уведомить пользователя*"
        
        send_message(chat_id, confirm_text, parse_mode='Markdown')
        
        # Очищаем состояние
        del admin_comment_states[user_id]
        print(f"✅ Comment state cleared for user {user_id}")
        
        return True
    else:
        print(f"❌ Failed to update status for #{request_id}")
        send_message(chat_id, f"❌ Не удалось обновить заявку #{request_id}")
        return False

# Экспортируем переменные и функции
__all__ = ['admin_comment_states', 'handle_admin_comment', 'handle_callback_query', 
           'handle_new_requests', 'handle_in_progress_requests', 'handle_admin']

print("✅ ADMIN PANEL MODULE READY WITH COMMENT AND PHOTO FEATURES")
print("=" * 60)