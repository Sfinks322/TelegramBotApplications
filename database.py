import os
import ydb
import ydb.iam
import time
import traceback
import json

print("=" * 60)
print("📦 YDB DATABASE MODULE - ENHANCED")
print("=" * 60)

# Конфигурация YDB
YDB_ENDPOINT = os.getenv('YDB_ENDPOINT', 'grpcs://ydb.serverless.yandexcloud.net:2135')
YDB_DATABASE = os.getenv('YDB_DATABASE', '/ru-central1/b1gfm00o0dbmpiqb80p7/etn9obick4jasuqine8v')

print(f"🎯 Target: YDB Table 'requests' in {YDB_DATABASE}")

ADMIN_IDS = [510821590]  # Ваш ID

# Временное хранилище данных пользователей (кеш)
user_full_names = {}
user_usernames = {}

# Глобальный драйвер
driver = None
driver_initialized = False

def get_driver():
    """Создание драйвера YDB с улучшенной обработкой ошибок"""
    global driver, driver_initialized
    
    if driver is not None and driver_initialized:
        return driver
    
    try:
        print("🔄 Creating YDB driver...")
        credentials = ydb.iam.MetadataUrlCredentials()
        driver = ydb.Driver(
            endpoint=YDB_ENDPOINT,
            database=YDB_DATABASE,
            credentials=credentials,
        )
        
        print("⏳ Initializing driver (timeout: 3s)...")
        try:
            if driver.wait(timeout=3, fail_fast=True):
                driver_initialized = True
                print("✅ YDB driver initialized successfully")
            else:
                print("⚠️ Driver wait timeout, but will try to use anyway")
                driver_initialized = True
        except Exception as wait_error:
            print(f"⚠️ Driver wait error: {wait_error}")
            print("⚠️ But will try to use driver anyway...")
            driver_initialized = True
        
        return driver
        
    except Exception as e:
        print(f"❌ Driver creation error: {e}")
        driver = None
        driver_initialized = False
        return None

def check_connection():
    """Проверка подключения к базе данных"""
    global driver
    
    try:
        driver = get_driver()
        if driver is None:
            print("❌ No YDB driver available")
            return False
        
        session = driver.table_client.session().create()
        result = session.transaction().execute(
            "SELECT 1 as test;",
            commit_tx=True
        )
        print("✅ Database connection test successful")
        return True
        
    except Exception as e:
        print(f"❌ Connection test failed: {e}")
        return False

def ensure_table():
    """Создание таблицы если не существует"""
    global driver
    
    try:
        driver = get_driver()
        if driver is None:
            print("❌ Cannot ensure table: no driver")
            return False
        
        session = driver.table_client.session().create()
        
        create_query = """
        CREATE TABLE IF NOT EXISTS requests (
            request_id Uint64,
            user_id Uint64,
            username Utf8,
            first_name Utf8,
            full_name Utf8,
            category Utf8,
            description Utf8,
            department Utf8,
            photo_file_ids Json,
            admin_id Uint64,
            admin_username Utf8,
            admin_full_name Utf8,
            created_at Uint64,
            updated_at Uint64,
            status Utf8,
            PRIMARY KEY (request_id)
        );
        """
        
        session.execute_scheme(create_query)
        print("✅ Table 'requests' verified/created with all fields")
        return True
        
    except Exception as e:
        print(f"❌ Ensure table error: {e}")
        return False

def escape_sql_value(value):
    """Экранирование значений для SQL (для старых функций)"""
    if value is None:
        return ""
    return str(value).replace("'", "''")

def execute_query(query, max_retries=2):
    """Выполнение SQL запроса с повторами"""
    global driver
    
    for attempt in range(max_retries):
        try:
            driver = get_driver()
            if driver is None:
                print(f"❌ Attempt {attempt+1}: No driver")
                if attempt < max_retries - 1:
                    time.sleep(0.5)
                    continue
                return None
            
            session = driver.table_client.session().create()
            
            print(f"📝 Executing query (attempt {attempt+1})")
            print(f"📝 Query preview: {query[:200]}...")
            
            result = session.transaction().execute(
                query,
                commit_tx=True
            )
            
            if attempt > 0:
                print(f"✅ Query succeeded on attempt {attempt+1}")
            
            return result
            
        except Exception as e:
            print(f"❌ Attempt {attempt+1} failed: {type(e).__name__}")
            print(f"❌ Error details: {str(e)[:200]}")
            
            if attempt < max_retries - 1:
                driver = None
                driver_initialized = False
                time.sleep(1)
                print("🔄 Retrying query...")
            else:
                print(f"❌❌❌ All {max_retries} attempts failed")
                return None
    
    return None

# ========== ФУНКЦИИ ДЛЯ РАБОТЫ С ДАННЫМИ ПОЛЬЗОВАТЕЛЕЙ ==========

def save_user_full_name(user_id, full_name):
    """Сохранение ФИО пользователя"""
    print(f"👤 Saving full name for user {user_id}: {full_name}")
    user_full_names[user_id] = full_name
    return True

def get_user_full_name(user_id):
    """Получение ФИО пользователя (сначала из памяти, потом из последней заявки)"""
    if user_id in user_full_names:
        return user_full_names[user_id]
    
    try:
        query = f"""
        SELECT full_name
        FROM requests
        WHERE user_id = {user_id} AND full_name != ''
        ORDER BY created_at DESC
        LIMIT 1;
        """
        
        result = execute_query(query)
        
        if result and result[0].rows:
            full_name = result[0].rows[0].full_name
            print(f"✅ Found full_name in DB for user {user_id}: {full_name}")
            user_full_names[user_id] = full_name
            return full_name
        else:
            print(f"ℹ️ No full_name found in DB for user {user_id}")
            
    except Exception as e:
        print(f"❌ Error getting full name from DB: {e}")
    
    return ''

def get_user_username(user_id):
    """Получение username пользователя (из последней заявки)"""
    if user_id in user_usernames:
        return user_usernames[user_id]
    
    try:
        query = f"""
        SELECT username
        FROM requests
        WHERE user_id = {user_id} AND username != ''
        ORDER BY created_at DESC
        LIMIT 1;
        """
        
        result = execute_query(query)
        
        if result and result[0].rows:
            username = result[0].rows[0].username
            print(f"✅ Found username in DB for user {user_id}: {username}")
            user_usernames[user_id] = username
            return username
        else:
            print(f"ℹ️ No username found in DB for user {user_id}")
            
    except Exception as e:
        print(f"❌ Error getting username from DB: {e}")
    
    return ''

def save_request_to_db(request_data):
    """Сохранение заявки в YDB"""
    request_id = request_data['request_id']
    print(f"💾 Saving request #{request_id} to YDB")
    
    try:
        save_user_full_name(request_data['user_id'], request_data.get('full_name', ''))
        
        user_id = request_data['user_id']
        username = request_data.get('username', '')
        first_name = request_data.get('first_name', '')
        full_name = request_data.get('full_name', '')
        category = request_data['category']
        description = request_data.get('description', '')
        department = request_data.get('department', '')
        
        # Сохраняем photo_file_ids как JSON строку
        photo_file_ids = request_data.get('photo_file_ids', [])
        import json
        photo_file_ids_json = json.dumps(photo_file_ids)
        print(f"📝 Photo IDs JSON: {photo_file_ids_json}")
        
        admin_id = request_data.get('admin_id', 0)
        admin_username = request_data.get('admin_username', '')
        admin_full_name = request_data.get('admin_full_name', '')
        
        created_at = request_data['created_at']
        updated_at = int(time.time())
        status = request_data.get('status', '🆕 Новая')
        
        # Параметризованный запрос
        query = """
        DECLARE $request_id AS Uint64;
        DECLARE $user_id AS Uint64;
        DECLARE $username AS Utf8;
        DECLARE $first_name AS Utf8;
        DECLARE $full_name AS Utf8;
        DECLARE $category AS Utf8;
        DECLARE $description AS Utf8;
        DECLARE $department AS Utf8;
        DECLARE $photo_file_ids AS Json;
        DECLARE $admin_id AS Uint64;
        DECLARE $admin_username AS Utf8;
        DECLARE $admin_full_name AS Utf8;
        DECLARE $created_at AS Uint64;
        DECLARE $updated_at AS Uint64;
        DECLARE $status AS Utf8;

        UPSERT INTO requests (
            request_id, user_id, username, first_name, full_name,
            category, description, department, photo_file_ids,
            admin_id, admin_username, admin_full_name,
            created_at, updated_at, status
        ) VALUES (
            $request_id, 
            $user_id, 
            $username, 
            $first_name,
            $full_name,
            $category, 
            $description, 
            $department,
            $photo_file_ids,
            $admin_id,
            $admin_username,
            $admin_full_name,
            $created_at, 
            $updated_at,
            $status
        );
        """
        
        # Создаем сессию и подготавливаем запрос
        driver = get_driver()
        if not driver:
            print("❌ No driver available")
            return False
            
        session = driver.table_client.session().create()
        prepared_query = session.prepare(query)
        
        # Выполняем с параметрами
        result = session.transaction().execute(
            prepared_query,
            {
                '$request_id': request_id,
                '$user_id': user_id,
                '$username': username,
                '$first_name': first_name,
                '$full_name': full_name,
                '$category': category,
                '$description': description,
                '$department': department,
                '$photo_file_ids': photo_file_ids_json,
                '$admin_id': admin_id,
                '$admin_username': admin_username,
                '$admin_full_name': admin_full_name,
                '$created_at': created_at,
                '$updated_at': updated_at,
                '$status': status
            },
            commit_tx=True
        )
        
        print(f"✅ Request #{request_id} saved to YDB with {len(photo_file_ids)} photos")
        return True
            
    except Exception as e:
        print(f"❌ Save request error: {e}")
        import traceback
        traceback.print_exc()
        return False

def get_user_requests_from_db(user_id, limit=10):
    """Получение заявок пользователя"""
    print(f"📥 Getting requests for user {user_id}")
    
    try:
        query = f"""
        SELECT 
            request_id,
            category,
            description,
            department,
            created_at,
            status,
            admin_username,
            admin_full_name
        FROM requests
        WHERE user_id = {user_id}
        ORDER BY created_at DESC
        LIMIT {limit};
        """
        
        result = execute_query(query)
        
        if result is None:
            return []
        
        requests = []
        for row in result[0].rows:
            request_data = {
                'request_id': row.request_id,
                'category': row.category,
                'description': row.description,
                'department': row.department if hasattr(row, 'department') else '',
                'created_at': row.created_at,
                'status': row.status,
                'admin_username': row.admin_username if hasattr(row, 'admin_username') else '',
                'admin_full_name': row.admin_full_name if hasattr(row, 'admin_full_name') else ''
            }
            requests.append(request_data)
        
        print(f"✅ Retrieved {len(requests)} requests for user {user_id}")
        return requests
        
    except Exception as e:
        print(f"❌ Get user requests error: {e}")
        return []

def get_all_requests(limit=100):
    """Получение всех заявок"""
    print(f"👑 Getting all requests (limit: {limit})")
    
    try:
        query = f"""
        SELECT 
            request_id,
            user_id,
            username,
            first_name,
            full_name,
            category,
            description,
            department,
            photo_file_ids,
            admin_id,
            admin_username,
            admin_full_name,
            created_at,
            updated_at,
            status
        FROM requests
        ORDER BY created_at DESC
        LIMIT {limit};
        """
        
        result = execute_query(query)
        
        if result is None:
            return []
        
        requests = []
        for row in result[0].rows:
            photo_file_ids = []
            if hasattr(row, 'photo_file_ids') and row.photo_file_ids:
                try:
                    photo_file_ids = json.loads(row.photo_file_ids)
                except:
                    photo_file_ids = []
            
            request_data = {
                'request_id': row.request_id,
                'user_id': row.user_id,
                'username': row.username,
                'first_name': row.first_name,
                'full_name': row.full_name if hasattr(row, 'full_name') else '',
                'category': row.category,
                'description': row.description,
                'department': row.department if hasattr(row, 'department') else '',
                'photo_file_ids': photo_file_ids,
                'admin_id': row.admin_id if hasattr(row, 'admin_id') else 0,
                'admin_username': row.admin_username if hasattr(row, 'admin_username') else '',
                'admin_full_name': row.admin_full_name if hasattr(row, 'admin_full_name') else '',
                'created_at': row.created_at,
                'updated_at': row.updated_at if hasattr(row, 'updated_at') else 0,
                'status': row.status
            }
            requests.append(request_data)
        
        print(f"✅ Retrieved {len(requests)} total requests")
        return requests
        
    except Exception as e:
        print(f"❌ Get all requests error: {e}")
        return []

def get_new_requests(limit=50):
    """Получение НОВЫХ заявок (статус '🆕 Новая')"""
    print(f"🆕 Getting new requests (limit: {limit})")
    
    try:
        query = f"""
        SELECT 
            request_id,
            user_id,
            username,
            first_name,
            full_name,
            category,
            description,
            department,
            photo_file_ids,
            admin_id,
            admin_username,
            admin_full_name,
            created_at,
            updated_at,
            status
        FROM requests
        WHERE status = '🆕 Новая'
        ORDER BY created_at DESC
        LIMIT {limit};
        """
        
        result = execute_query(query)
        
        if result is None:
            return []
        
        requests = []
        for row in result[0].rows:
            photo_file_ids = []
            if hasattr(row, 'photo_file_ids') and row.photo_file_ids:
                try:
                    photo_file_ids = json.loads(row.photo_file_ids)
                except:
                    photo_file_ids = []
            
            request_data = {
                'request_id': row.request_id,
                'user_id': row.user_id,
                'username': row.username,
                'first_name': row.first_name,
                'full_name': row.full_name if hasattr(row, 'full_name') else '',
                'category': row.category,
                'description': row.description,
                'department': row.department if hasattr(row, 'department') else '',
                'photo_file_ids': photo_file_ids,
                'admin_id': row.admin_id if hasattr(row, 'admin_id') else 0,
                'admin_username': row.admin_username if hasattr(row, 'admin_username') else '',
                'admin_full_name': row.admin_full_name if hasattr(row, 'admin_full_name') else '',
                'created_at': row.created_at,
                'updated_at': row.updated_at if hasattr(row, 'updated_at') else 0,
                'status': row.status
            }
            requests.append(request_data)
        
        print(f"✅ Retrieved {len(requests)} new requests")
        return requests
        
    except Exception as e:
        print(f"❌ Get new requests error: {e}")
        return []

def get_in_progress_requests(limit=50):
    """Получение заявок В РАБОТЕ"""
    print(f"🔄 Getting in-progress requests (limit: {limit})")
    
    try:
        query = f"""
        SELECT 
            request_id,
            user_id,
            username,
            first_name,
            full_name,
            category,
            description,
            department,
            photo_file_ids,
            admin_id,
            admin_username,
            admin_full_name,
            created_at,
            updated_at,
            status
        FROM requests
        WHERE status = '🔄 В работе'
        ORDER BY created_at DESC
        LIMIT {limit};
        """
        
        result = execute_query(query)
        
        if result is None:
            return []
        
        requests = []
        for row in result[0].rows:
            photo_file_ids = []
            if hasattr(row, 'photo_file_ids') and row.photo_file_ids:
                try:
                    photo_file_ids = json.loads(row.photo_file_ids)
                except:
                    photo_file_ids = []
            
            request_data = {
                'request_id': row.request_id,
                'user_id': row.user_id,
                'username': row.username,
                'first_name': row.first_name,
                'full_name': row.full_name if hasattr(row, 'full_name') else '',
                'category': row.category,
                'description': row.description,
                'department': row.department if hasattr(row, 'department') else '',
                'photo_file_ids': photo_file_ids,
                'admin_id': row.admin_id if hasattr(row, 'admin_id') else 0,
                'admin_username': row.admin_username if hasattr(row, 'admin_username') else '',
                'admin_full_name': row.admin_full_name if hasattr(row, 'admin_full_name') else '',
                'created_at': row.created_at,
                'updated_at': row.updated_at if hasattr(row, 'updated_at') else 0,
                'status': row.status
            }
            requests.append(request_data)
        
        print(f"✅ Retrieved {len(requests)} in-progress requests")
        return requests
        
    except Exception as e:
        print(f"❌ Get in-progress requests error: {e}")
        return []

# ========== НОВЫЕ ФУНКЦИИ ДЛЯ СТАТИСТИКИ ==========

def get_requests_last_24h(limit=100):
    """Получение заявок за последние 24 часа (все статусы)"""
    print(f"⏱ Getting requests from last 24 hours")
    
    try:
        day_ago = int(time.time()) - 86400
        
        # ТОЧНО ТАКОЙ ЖЕ ЗАПРОС, КАК В get_new_requests
        query = f"""
        SELECT 
            request_id,
            user_id,
            username,
            first_name,
            full_name,
            category,
            description,
            department,
            photo_file_ids,
            admin_id,
            admin_username,
            admin_full_name,
            created_at,
            updated_at,
            status
        FROM requests
        WHERE created_at > {day_ago}
        ORDER BY created_at DESC
        LIMIT {limit};
        """
        
        print(f"📝 Executing query for last 24h")
        result = execute_query(query)
        
        if result is None:
            print("⚠️ Query returned None")
            return []
        
        if not result or len(result) == 0:
            print("⚠️ Empty result")
            return []
        
        # ТОЧНО ТАКАЯ ЖЕ ОБРАБОТКА, КАК В get_new_requests
        requests = []
        for row in result[0].rows:
            photo_file_ids = []
            if hasattr(row, 'photo_file_ids') and row.photo_file_ids:
                try:
                    photo_file_ids = json.loads(row.photo_file_ids)
                except:
                    photo_file_ids = []
            
            request_data = {
                'request_id': row.request_id,
                'user_id': row.user_id,
                'username': row.username,
                'first_name': row.first_name,
                'full_name': row.full_name if hasattr(row, 'full_name') else '',
                'category': row.category,
                'description': row.description,
                'department': row.department if hasattr(row, 'department') else '',
                'photo_file_ids': photo_file_ids,
                'admin_id': row.admin_id if hasattr(row, 'admin_id') else 0,
                'admin_username': row.admin_username if hasattr(row, 'admin_username') else '',
                'admin_full_name': row.admin_full_name if hasattr(row, 'admin_full_name') else '',
                'created_at': row.created_at,
                'updated_at': row.updated_at if hasattr(row, 'updated_at') else 0,
                'status': row.status
            }
            requests.append(request_data)
        
        print(f"✅ Retrieved {len(requests)} requests from last 24h")
        return requests
        
    except Exception as e:
        print(f"❌ Get last 24h requests error: {e}")
        import traceback
        traceback.print_exc()
        return []

def get_requests_by_admin_and_month(admin_username, month, year, limit=200):
    """Получение заявок, обработанных конкретным админом за указанный месяц"""
    print(f"🔍 Getting requests by admin @{admin_username} for {month:02d}.{year}")
    
    try:
        # Вычисляем timestamp начала и конца месяца
        from datetime import datetime
        start_date = datetime(year, month, 1, 0, 0, 0)
        if month == 12:
            end_date = datetime(year + 1, 1, 1, 0, 0, 0)
        else:
            end_date = datetime(year, month + 1, 1, 0, 0, 0)
        
        start_timestamp = int(start_date.timestamp())
        end_timestamp = int(end_date.timestamp())
        
        # ТОЧНО ТАКОЙ ЖЕ ЗАПРОС, КАК В get_new_requests, только с другими условиями
        query = f"""
        SELECT 
            request_id,
            user_id,
            username,
            first_name,
            full_name,
            category,
            description,
            department,
            photo_file_ids,
            admin_id,
            admin_username,
            admin_full_name,
            created_at,
            updated_at,
            status
        FROM requests
        WHERE admin_username = '{admin_username}'
        AND updated_at >= {start_timestamp}
        AND updated_at < {end_timestamp}
        AND status = '✅ Выполнена'
        ORDER BY updated_at DESC
        LIMIT {limit};
        """
        
        print(f"📝 Executing query for admin {admin_username}")
        result = execute_query(query)
        
        if result is None:
            print("⚠️ Query returned None")
            return []
        
        if not result or len(result) == 0:
            print("⚠️ Empty result")
            return []
        
        # ТОЧНО ТАКАЯ ЖЕ ОБРАБОТКА, КАК В get_new_requests
        requests = []
        for row in result[0].rows:
            photo_file_ids = []
            if hasattr(row, 'photo_file_ids') and row.photo_file_ids:
                try:
                    photo_file_ids = json.loads(row.photo_file_ids)
                except:
                    photo_file_ids = []
            
            request_data = {
                'request_id': row.request_id,
                'user_id': row.user_id,
                'username': row.username,
                'first_name': row.first_name,
                'full_name': row.full_name if hasattr(row, 'full_name') else '',
                'category': row.category,
                'description': row.description,
                'department': row.department if hasattr(row, 'department') else '',
                'photo_file_ids': photo_file_ids,
                'admin_id': row.admin_id if hasattr(row, 'admin_id') else 0,
                'admin_username': row.admin_username if hasattr(row, 'admin_username') else '',
                'admin_full_name': row.admin_full_name if hasattr(row, 'admin_full_name') else '',
                'created_at': row.created_at,
                'updated_at': row.updated_at if hasattr(row, 'updated_at') else 0,
                'status': row.status
            }
            requests.append(request_data)
        
        print(f"✅ Retrieved {len(requests)} requests for admin @{admin_username} in {month:02d}.{year}")
        return requests
        
    except Exception as e:
        print(f"❌ Get requests by admin error: {e}")
        import traceback
        traceback.print_exc()
        return []

def get_request_by_id(request_id):
    """Получение заявки по ID"""
    print(f"🔍 Getting request by ID: #{request_id}")
    
    try:
        query = f"""
        SELECT 
            request_id,
            user_id,
            username,
            first_name,
            full_name,
            category,
            description,
            department,
            photo_file_ids,
            admin_id,
            admin_username,
            admin_full_name,
            created_at,
            updated_at,
            status
        FROM requests
        WHERE request_id = {request_id}
        LIMIT 1;
        """
        
        result = execute_query(query)
        
        if result is None:
            print(f"❌ No result for request #{request_id}")
            return None
        
        if result[0].rows:
            row = result[0].rows[0]
            
            photo_file_ids = []
            if hasattr(row, 'photo_file_ids') and row.photo_file_ids:
                try:
                    photo_file_ids = json.loads(row.photo_file_ids)
                except:
                    photo_file_ids = []
            
            request_info = {
                'request_id': row.request_id,
                'user_id': row.user_id,
                'username': row.username,
                'first_name': row.first_name,
                'full_name': row.full_name if hasattr(row, 'full_name') else '',
                'category': row.category,
                'description': row.description,
                'department': row.department if hasattr(row, 'department') else '',
                'photo_file_ids': photo_file_ids,
                'admin_id': row.admin_id if hasattr(row, 'admin_id') else 0,
                'admin_username': row.admin_username if hasattr(row, 'admin_username') else '',
                'admin_full_name': row.admin_full_name if hasattr(row, 'admin_full_name') else '',
                'created_at': row.created_at,
                'updated_at': row.updated_at if hasattr(row, 'updated_at') else 0,
                'status': row.status
            }
            print(f"✅ Found request #{request_id} with {len(photo_file_ids)} photos")
            return request_info
        else:
            print(f"❌ Request #{request_id} not found")
            return None
        
    except Exception as e:
        print(f"❌ Get request by ID error: {e}")
        return None

def update_request_status(request_id, new_status, admin_id=None, admin_username=None, admin_full_name=None):
    """Обновление статуса заявки и сохранение информации об админе"""
    print(f"🔄 Updating request #{request_id} -> {new_status}")
    
    try:
        updated_at = int(time.time())
        
        # Если передана информация об админе, обновляем и её
        if admin_id:
            query = f"""
            UPSERT INTO requests (request_id, status, updated_at, admin_id, admin_username, admin_full_name)
            VALUES ({request_id}, '{new_status}', {updated_at}, {admin_id}, '{admin_username or ''}', '{admin_full_name or ''}');
            """
        else:
            query = f"""
            UPSERT INTO requests (request_id, status, updated_at)
            VALUES ({request_id}, '{new_status}', {updated_at});
            """
        
        result = execute_query(query)
        
        if result is None:
            print(f"❌ Failed to update request #{request_id}")
            return False
        
        print(f"✅ Updated #{request_id} -> {new_status}")
        return True
            
    except Exception as e:
        print(f"❌ Update request error: {e}")
        return False

def get_admin_stats():
    """Статистика для админа (оставлено для совместимости)"""
    return {}

def get_user_stats(user_id):
    """Статистика пользователя"""
    print(f"📊 Getting stats for user {user_id}")
    
    try:
        day_ago = int(time.time()) - 86400
        
        query = f"""
        SELECT 
            COUNT(*) as total,
            SUM(CASE WHEN status = '✅ Выполнена' THEN 1 ELSE 0 END) as completed,
            SUM(CASE WHEN created_at > {day_ago} THEN 1 ELSE 0 END) as recent
        FROM requests
        WHERE user_id = {user_id};
        """
        
        result = execute_query(query)
        
        if result is None:
            return {
                'total_requests': 0,
                'completed_requests': 0,
                'recent_requests': 0
            }
        
        if result[0].rows:
            row = result[0].rows[0]
            stats = {
                'total_requests': row.total or 0,
                'completed_requests': row.completed or 0,
                'recent_requests': row.recent or 0
            }
            print(f"✅ User {user_id} stats: {stats}")
            return stats
        
        return {
            'total_requests': 0,
            'completed_requests': 0,
            'recent_requests': 0
        }
        
    except Exception as e:
        print(f"❌ Get user stats error: {e}")
        return {
            'total_requests': 0,
            'completed_requests': 0,
            'recent_requests': 0
        }

# Инициализация при запуске
print("🚀 Initializing database connection...")
get_driver()
ensure_table()
check_connection()

print("✅ YDB DATABASE MODULE READY")
print("=" * 60)