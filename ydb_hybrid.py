import os
import time
import json

print("=" * 60)
print("🔄 YDB HYBRID MODE - TRANSITION")
print("=" * 60)

driver = None

REQUESTS_FILE = "/tmp/telegram_requests.json"

def save_request_to_db(request_data):
    """Гибридное сохранение - пробуем YDB, если не работает - файл"""
    print(f"💾 HYBRID SAVE: Request #{request_data['request_id']}")
    
    # Сначала пробуем реальный YDB
    try:
        from ydb_real import save_request_to_db as save_to_ydb
        ydb_success = save_to_ydb(request_data)
        
        if ydb_success:
            print("✅ Saved to REAL YDB")
            # Также сохраняем в файл для совместимости
            save_to_file(request_data)
            return True
        else:
            print("⚠️ REAL YDB failed, using file")
            return save_to_file(request_data)
            
    except ImportError:
        print("⚠️ ydb_real not available, using file")
        return save_to_file(request_data)
    except Exception as e:
        print(f"⚠️ YDB error: {e}, using file")
        return save_to_file(request_data)

def save_to_file(request_data):
    """Сохранение в файл (fallback)"""
    try:
        all_requests = []
        try:
            with open(REQUESTS_FILE, 'r') as f:
                all_requests = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            all_requests = []
        
        all_requests.append(request_data)
        
        if len(all_requests) > 1000:
            all_requests = all_requests[-1000:]
        
        with open(REQUESTS_FILE, 'w') as f:
            json.dump(all_requests, f, indent=2, ensure_ascii=False)
        
        print(f"✅ Saved to file. Total: {len(all_requests)}")
        return True
        
    except Exception as e:
        print(f"❌ File save error: {e}")
        return True  # Все равно True чтобы бот работал

def get_user_requests_from_db(user_id, limit=10):
    """Гибридное получение - пробуем YDB, если не работает - файл"""
    print(f"📥 HYBRID GET: User {user_id}")
    
    # Сначала пробуем реальный YDB
    try:
        from ydb_real import get_user_requests_from_db as get_from_ydb
        ydb_requests = get_from_ydb(user_id, limit)
        
        if ydb_requests is not None:
            print(f"✅ Got {len(ydb_requests)} from REAL YDB")
            return ydb_requests
        else:
            print("⚠️ REAL YDB returned None, using file")
            return get_from_file(user_id, limit)
            
    except ImportError:
        print("⚠️ ydb_real not available, using file")
        return get_from_file(user_id, limit)
    except Exception as e:
        print(f"⚠️ YDB error: {e}, using file")
        return get_from_file(user_id, limit)

def get_from_file(user_id, limit):
    """Получение из файла (fallback)"""
    try:
        if not os.path.exists(REQUESTS_FILE):
            return []
        
        with open(REQUESTS_FILE, 'r') as f:
            all_requests = json.load(f)
        
        user_requests = [
            req for req in all_requests 
            if req.get('user_id') == user_id
        ]
        
        user_requests.sort(key=lambda x: x.get('created_at', 0), reverse=True)
        user_requests = user_requests[:limit]
        
        print(f"✅ Got {len(user_requests)} from file")
        return user_requests
        
    except Exception as e:
        print(f"❌ File get error: {e}")
        return []

# Для админ-панели также делаем гибридные функции
def get_all_requests(limit=100):
    try:
        from ydb_real import get_all_requests as get_all_from_ydb
        return get_all_from_ydb(limit)
    except:
        return []

def update_request_status(request_id, new_status):
    try:
        from ydb_real import update_request_status as update_in_ydb
        return update_in_ydb(request_id, new_status)
    except:
        return False

def get_admin_stats():
    try:
        from ydb_real import get_admin_stats as get_stats_from_ydb
        return get_stats_from_ydb()
    except:
        return {}

print("✅ YDB HYBRID MODE READY")
print("=" * 60)