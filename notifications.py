import os
import json
import requests
from datetime import datetime

print("=" * 60)
print("🔔 NOTIFICATIONS MODULE - WITH COMMENTS AND ADMIN LINKS")
print("=" * 60)

# Импортируем из database
from database import ADMIN_IDS

# Конфигурация
TELEGRAM_TOKEN = os.getenv('API_TOKEN')
if TELEGRAM_TOKEN:
    TELEGRAM_API_URL = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"
    print(f"✅ Notifications: Telegram token loaded ({len(TELEGRAM_TOKEN)} chars)")
    print(f"✅ API URL: {TELEGRAM_API_URL}")
else:
    print("❌ Notifications: API_TOKEN not found!")
    TELEGRAM_API_URL = None

def send_telegram_message(chat_id, text, parse_mode=None):
    """Отправка сообщения в Telegram с расширенным логированием"""
    if not TELEGRAM_API_URL:
        print(f"❌ Cannot send message: TELEGRAM_API_URL is None")
        return False
    
    print(f"📤 Sending message to {chat_id}")
    print(f"📝 Message preview: {text[:100]}...")
    
    payload = {
        'chat_id': chat_id,
        'text': text
    }
    
    if parse_mode:
        payload['parse_mode'] = parse_mode
    
    try:
        response = requests.post(f"{TELEGRAM_API_URL}/sendMessage", json=payload, timeout=10)
        result = response.json()
        
        if result.get('ok'):
            print(f"✅✅✅ Message sent SUCCESSFULLY to {chat_id}")
            return True
        else:
            print(f"❌❌❌ Telegram API error: {result.get('description', 'Unknown error')}")
            print(f"❌ Full response: {result}")
            return False
            
    except requests.exceptions.Timeout:
        print(f"❌ Timeout sending message to {chat_id}")
        return False
    except requests.exceptions.ConnectionError as e:
        print(f"❌ Connection error: {e}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False

def format_datetime(timestamp):
    """Форматирование времени (Москва UTC+3)"""
    try:
        dt_utc = datetime.utcfromtimestamp(timestamp)
        dt_moscow = dt_utc.replace(hour=dt_utc.hour + 3)
        return dt_moscow.strftime("%d.%m.%Y %H:%M")
    except Exception as e:
        print(f"❌ Error formatting datetime: {e}")
        return f"Время не указано"

def format_admin_link(username, full_name, user_id):
    """Форматирование ссылки на админа"""
    if username:
        return f"@{username}"
    elif full_name:
        return full_name
    else:
        return f"ID: {user_id}"

def send_notification_to_admins(request_data):
    """Отправка уведомления администраторам о новой заявке"""
    print(f"🔔 NEW REQUEST NOTIFICATION: #{request_data['request_id']}")
    
    if not TELEGRAM_API_URL:
        print("❌ Notifications disabled: no Telegram token")
        return False
    
    request_id = request_data['request_id']
    user_id = request_data['user_id']
    username = request_data.get('username', '')
    first_name = request_data.get('first_name', '')
    full_name = request_data.get('full_name', '')
    department = request_data.get('department', '')
    category = request_data['category']
    description = request_data.get('description', '')
    photo_count = len(request_data.get('photo_file_ids', []))
    created_at = request_data['created_at']
    
    user_info = f"@{username}" if username else first_name or f"ID: {user_id}"
    
    notification_text = f"""
🚨 *НОВАЯ ЗАЯВКА!*

📋 *Номер:* #{request_id}
📂 *Категория:* {category}
👤 *Пользователь:* {user_info}"""
    
    if full_name:
        notification_text += f"\n👤 *ФИО:* {full_name}"
    
    if department:
        notification_text += f"\n🏢 *Отдел:* {department}"
    
    if photo_count > 0:
        notification_text += f"\n📷 *Фото:* {photo_count} шт."
    
    notification_text += f"\n🕐 *Время:* {format_datetime(created_at)}"
    
    if description:
        desc_preview = description[:100] + "..." if len(description) > 100 else description
        notification_text += f"\n📝 *Описание:* {desc_preview}"
    
    notification_text += f"\n\n📊 *Статус:* 🆕 Новая"
    
    print(f"📢 Sending to admins: {ADMIN_IDS}")
    print(f"📝 Notification text: {notification_text[:150]}...")
    
    success_count = 0
    for admin_id in ADMIN_IDS:
        try:
            print(f"📤 Sending to admin {admin_id}...")
            if send_telegram_message(admin_id, notification_text, parse_mode='Markdown'):
                print(f"✅ Notification sent to admin {admin_id}")
                success_count += 1
            else:
                print(f"❌ Failed to send notification to admin {admin_id}")
        except Exception as e:
            print(f"❌ Error sending to admin {admin_id}: {e}")
    
    print(f"📊 Notifications sent: {success_count}/{len(ADMIN_IDS)}")
    return success_count > 0

def send_status_notification_to_user(user_id, request_id, new_status, comment=None, admin_username=None, admin_full_name=None):
    """Отправка уведомления пользователю об изменении статуса с комментарием и ссылкой на админа"""
    print(f"🔔🔔🔔 USER NOTIFICATION ATTEMPT: #{request_id} -> {new_status} for user {user_id}")
    print(f"🔔 API URL: {TELEGRAM_API_URL}")
    print(f"🔔 Token exists: {bool(TELEGRAM_TOKEN)}")
    
    if not TELEGRAM_API_URL:
        print(f"❌❌❌ CANNOT SEND: TELEGRAM_API_URL is None")
        return False
    
    if not TELEGRAM_TOKEN:
        print(f"❌❌❌ CANNOT SEND: TELEGRAM_TOKEN is None")
        return False
    
    current_time = format_datetime(datetime.now().timestamp())
    
    # Формируем информацию об админе
    admin_info = ""
    if admin_username or admin_full_name:
        if admin_username:
            admin_info = f"\n👨‍💻 *Администратор:* @{admin_username}"
        else:
            admin_info = f"\n👨‍💻 *Администратор:* {admin_full_name}"
    
    # ФОРМИРУЕМ ТЕКСТ СООБЩЕНИЯ В ЗАВИСИМОСТИ ОТ СТАТУСА
    if new_status == '✅ Выполнена':
        notification_text = f"""✅ *ВАША ЗАЯВКА ВЫПОЛНЕНА!*

📋 *Номер заявки:* #{request_id}
📊 *Статус:* Выполнена
🕐 *Время:* {current_time}{admin_info}"""
        
        if comment:
            notification_text += f"\n\n💬 *Комментарий:* {comment}"
        
        notification_text += "\n\n🎉 Спасибо за обращение!"
    
    elif new_status == '🔄 В работе':
        notification_text = f"""🔄 *СТАТУС ЗАЯВКИ ИЗМЕНЕН*

📋 *Номер заявки:* #{request_id}
📊 *Статус:* В работе
🕐 *Время:* {current_time}{admin_info}"""
        
        if comment:
            notification_text += f"\n\n💬 *Комментарий:* {comment}"
        
        notification_text += "\n\n👨‍💻 Специалист уже приступил к выполнению."
    
    elif new_status == '❌ Отменена':
        notification_text = f"""❌ *ЗАЯВКА ОТМЕНЕНА*

📋 *Номер заявки:* #{request_id}
📊 *Статус:* Отменена
🕐 *Время:* {current_time}{admin_info}"""
        
        if comment:
            notification_text += f"\n\n💬 *Комментарий:* {comment}"
        else:
            notification_text += "\n\n⚠️ Заявка была отменена администратором."
    
    else:
        notification_text = f"""📢 *ОБНОВЛЕНИЕ СТАТУСА ЗАЯВКИ*

📋 *Номер заявки:* #{request_id}
📊 *Новый статус:* {new_status}
🕐 *Время:* {current_time}{admin_info}"""
        
        if comment:
            notification_text += f"\n\n💬 *Комментарий:* {comment}"
    
    try:
        print(f"📤 Attempting to send notification to user {user_id}")
        print(f"📝 Message length: {len(notification_text)} chars")
        print(f"📝 Status: {new_status}")
        print(f"📝 Has comment: {bool(comment)}")
        print(f"📝 Admin info: {bool(admin_username or admin_full_name)}")
        
        # ПРОБУЕМ ОТПРАВИТЬ С MARKDOWN
        print("🔄 Trying with Markdown parsing...")
        success = send_telegram_message(user_id, notification_text, parse_mode='Markdown')
        
        if success:
            print(f"✅✅✅ User notification sent SUCCESSFULLY with Markdown to {user_id}")
            return True
        else:
            # ЕСЛИ НЕ ПОЛУЧИЛОСЬ, ПРОБУЕМ БЕЗ ФОРМАТИРОВАНИЯ
            print("🔄 Markdown failed, trying without parse_mode...")
            
            # УБИРАЕМ СПЕЦСИМВОЛЫ MARKDOWN
            plain_text = notification_text.replace('*', '').replace('_', '').replace('`', '')
            
            success = send_telegram_message(user_id, plain_text, parse_mode=None)
            
            if success:
                print(f"✅✅✅ User notification sent SUCCESSFULLY (plain text) to {user_id}")
                return True
            else:
                # ПОСЛЕДНЯЯ ПОПЫТКА - МАКСИМАЛЬНО ПРОСТОЙ ТЕКСТ
                print("🔄 Plain text failed, trying minimal format...")
                
                if new_status == '✅ Выполнена':
                    minimal_text = f"Заявка #{request_id} выполнена!"
                elif new_status == '🔄 В работе':
                    minimal_text = f"Заявка #{request_id} взята в работу."
                elif new_status == '❌ Отменена':
                    minimal_text = f"Заявка #{request_id} отменена."
                else:
                    minimal_text = f"Статус заявки #{request_id} изменен на: {new_status}"
                
                if admin_username:
                    minimal_text += f"\nАдминистратор: @{admin_username}"
                elif admin_full_name:
                    minimal_text += f"\nАдминистратор: {admin_full_name}"
                
                if comment:
                    minimal_text += f"\nКомментарий: {comment}"
                
                minimal_text += f"\n{current_time}"
                
                success = send_telegram_message(user_id, minimal_text, parse_mode=None)
                
                if success:
                    print(f"✅✅✅ User notification sent SUCCESSFULLY (minimal) to {user_id}")
                    return True
                else:
                    print(f"❌❌❌ All attempts FAILED for user {user_id}")
                    return False
            
    except Exception as e:
        print(f"❌❌❌ EXCEPTION sending to user {user_id}: {e}")
        import traceback
        traceback.print_exc()
        return False

print("✅✅✅ NOTIFICATIONS MODULE READY - WITH COMMENTS AND ADMIN LINKS")
print("=" * 60)