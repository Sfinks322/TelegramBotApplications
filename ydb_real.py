import os
import ydb
import json
import time
from urllib.parse import urlparse

driver = None

print("=" * 60)
print("🚀 YDB REAL CONNECTION")
print("=" * 60)

def normalize_endpoint(endpoint):
    """Нормализация endpoint"""
    if not endpoint:
        return "ydb.serverless.yandexcloud.net:2135"
    
    if endpoint.startswith(('grpcs://', 'grpc://')):
        parsed = urlparse(endpoint)
        port = parsed.port if parsed.port else 2135
        return f"{parsed.hostname}:{port}"
    
    return endpoint

# Конфигурация из переменных окружения
YDB_ENDPOINT = normalize_endpoint(os.getenv("YDB_ENDPOINT"))
YDB_DATABASE = os.getenv("YDB_DATABASE")

print(f"📦 Endpoint: {YDB_ENDPOINT}")
print(f"📦 Database: {YDB_DATABASE}")

# Глобальный драйвер
driver = None

def get_driver():
    """Получение драйвера YDB"""
    global driver
    
    if driver is not None:
        return driver
    
    try:
        print("🔄 Creating YDB driver...")
        
        # Аутентификация через метаданные (работает в Cloud Functions)
        credentials = ydb.credentials_from_env_variables()
        print("✅ Using credentials_from_env_variables")
        
        # Конфигурация драйвера
        driver_config = ydb.DriverConfig(
            endpoint=YDB_ENDPOINT,
            database=YDB_DATABASE,
            credentials=credentials,
        )
        
        driver = ydb.Driver(driver_config)
        driver.wait(timeout=10)
        
        print("✅ YDB driver created successfully")
        
        # Проверяем/создаем таблицы
        create_tables()
        
        return driver
        
    except Exception as e:
        print(f"❌ YDB driver error: {e}")
        return None

def create_tables():
    """Создание таблиц если их нет"""
    try:
        session = driver.table_client.session().create()
        
        # Таблица пользователей
        users_table = """
        CREATE TABLE IF NOT EXISTS users (
            user_id Uint64,
            username Utf8,
            first_name Utf8,
            registered_at Uint64,
            is_admin Bool,
            PRIMARY KEY (user_id)
        );
        """
        
        # Таблица заявок
        requests_table = """
        CREATE TABLE IF NOT EXISTS requests (
            request_id Uint64,
            user_id Uint64,
            username Utf8,
            first_name Utf8,
            category Utf8,
            description Utf8,
            created_at Uint64,
            updated_at Uint64,
            status Utf8,
            assigned_to Utf8,
            PRIMARY KEY (request_id)
        );
        
        CREATE INDEX IF NOT EXISTS idx_user_id ON requests (user_id);
        CREATE INDEX IF NOT EXISTS idx_status ON requests (status);
        CREATE INDEX IF NOT EXISTS idx_created_at ON requests (created_at);
        """
        
        print("🔄 Creating/checking tables...")
        session.transaction().execute(users_table, commit_tx=True)
        session.transaction().execute(requests_table, commit_tx=True)
        print("✅ Tables ready")
        
    except Exception as e:
        print(f"⚠️ Table creation warning: {e}")

# Инициализация при импорте
print("🔄 Initializing YDB...")
get_driver()
print("✅ YDB initialization completed")

def save_request_to_db(request_data):
    """Сохранение заявки в YDB"""
    print(f"💾 REAL YDB: Saving request #{request_data['request_id']}")
    
    try:
        driver = get_driver()
        if not driver:
            print("❌ No YDB driver")
            return False
        
        # 1. Сохраняем/обновляем пользователя
        save_user({
            'user_id': request_data['user_id'],
            'username': request_data.get('username', ''),
            'first_name': request_data.get('first_name', ''),
            'registered_at': request_data['created_at']
        })
        
        # 2. Сохраняем заявку
        query = """
        DECLARE $request_id AS Uint64;
        DECLARE $user_id AS Uint64;
        DECLARE $username AS Utf8;
        DECLARE $first_name AS Utf8;
        DECLARE $category AS Utf8;
        DECLARE $description AS Utf8;
        DECLARE $created_at AS Uint64;
        DECLARE $status AS Utf8;

        UPSERT INTO requests (
            request_id, user_id, username, first_name, 
            category, description, created_at, updated_at, status
        ) VALUES (
            $request_id, $user_id, $username, $first_name,
            $category, $description, $created_at, $created_at, $status
        );
        """
        
        session = driver.table_client.session().create()
        prepared = session.prepare(query)
        
        session.transaction().execute(
            prepared,
            {
                '$request_id': request_data['request_id'],
                '$user_id': request_data['user_id'],
                '$username': request_data.get('username', ''),
                '$first_name': request_data.get('first_name', ''),
                '$category': request_data['category'],
                '$description': request_data.get('description', ''),
                '$created_at': request_data['created_at'],
                '$status': request_data.get('status', 'Новая')
            },
            commit_tx=True
        )
        
        print(f"✅✅✅ REAL YDB SAVED: #{request_data['request_id']}")
        return True
        
    except Exception as e:
        print(f"❌ YDB save error: {e}")
        return False

def save_user(user_data):
    """Сохранение пользователя в YDB"""
    try:
        driver = get_driver()
        if not driver:
            return False
        
        query = """
        DECLARE $user_id AS Uint64;
        DECLARE $username AS Utf8;
        DECLARE $first_name AS Utf8;
        DECLARE $registered_at AS Uint64;
        DECLARE $is_admin AS Bool;

        UPSERT INTO users (
            user_id, username, first_name, registered_at, is_admin
        ) VALUES (
            $user_id, $username, $first_name, $registered_at, $is_admin
        );
        """
        
        session = driver.table_client.session().create()
        prepared = session.prepare(query)
        
        # Проверяем админские права (можно расширить)
        is_admin = user_data['user_id'] in [510821590]  # Ваш ID
        
        session.transaction().execute(
            prepared,
            {
                '$user_id': user_data['user_id'],
                '$username': user_data.get('username', ''),
                '$first_name': user_data.get('first_name', ''),
                '$registered_at': user_data.get('registered_at', int(time.time())),
                '$is_admin': is_admin
            },
            commit_tx=True
        )
        
        print(f"✅ User saved: {user_data['user_id']}")
        return True
        
    except Exception as e:
        print(f"⚠️ User save error: {e}")
        return False

def get_user_requests_from_db(user_id, limit=10):
    """Получение заявок пользователя из YDB"""
    print(f"📥 REAL YDB: Getting requests for user {user_id}")
    
    try:
        driver = get_driver()
        if not driver:
            return []
        
        query = """
        DECLARE $user_id AS Uint64;
        DECLARE $limit AS Uint64;
        
        SELECT 
            request_id,
            category,
            description,
            created_at,
            status
        FROM requests
        WHERE user_id = $user_id
        ORDER BY created_at DESC
        LIMIT $limit;
        """
        
        session = driver.table_client.session().create()
        prepared = session.prepare(query)
        
        result = session.transaction().execute(
            prepared,
            {
                '$user_id': user_id,
                '$limit': limit
            },
            commit_tx=True
        )
        
        requests = []
        for row in result[0].rows:
            requests.append({
                'request_id': row.request_id,
                'category': row.category,
                'description': row.description,
                'created_at': row.created_at,
                'status': row.status
            })
        
        print(f"✅ Got {len(requests)} requests from YDB")
        return requests
        
    except Exception as e:
        print(f"❌ YDB get requests error: {e}")
        return []

def get_all_requests(limit=100):
    """Получение всех заявок из YDB"""
    print(f"👑 REAL YDB: Getting all requests")
    
    try:
        driver = get_driver()
        if not driver:
            return []
        
        query = f"""
        SELECT 
            request_id,
            user_id,
            username,
            first_name,
            category,
            description,
            created_at,
            status
        FROM requests
        ORDER BY created_at DESC
        LIMIT {limit};
        """
        
        session = driver.table_client.session().create()
        result = session.transaction().execute(query, commit_tx=True)
        
        requests = []
        for row in result[0].rows:
            requests.append({
                'request_id': row.request_id,
                'user_id': row.user_id,
                'username': row.username,
                'first_name': row.first_name,
                'category': row.category,
                'description': row.description,
                'created_at': row.created_at,
                'status': row.status
            })
        
        print(f"✅ Got {len(requests)} total requests from YDB")
        return requests
        
    except Exception as e:
        print(f"❌ YDB get all error: {e}")
        return []

def update_request_status(request_id, new_status):
    """Обновление статуса заявки в YDB"""
    print(f"🔄 REAL YDB: Update request #{request_id}")
    
    try:
        driver = get_driver()
        if not driver:
            return False
        
        query = """
        DECLARE $request_id AS Uint64;
        DECLARE $new_status AS Utf8;
        DECLARE $updated_at AS Uint64;

        UPDATE requests 
        SET status = $new_status, updated_at = $updated_at
        WHERE request_id = $request_id;
        """
        
        session = driver.table_client.session().create()
        prepared = session.prepare(query)
        
        result = session.transaction().execute(
            prepared,
            {
                '$request_id': request_id,
                '$new_status': new_status,
                '$updated_at': int(time.time())
            },
            commit_tx=True
        )
        
        if result[0].stats.rows_affected > 0:
            print(f"✅ YDB updated: #{request_id} -> {new_status}")
            return True
        else:
            print(f"❌ Request #{request_id} not found in YDB")
            return False
        
    except Exception as e:
        print(f"❌ YDB update error: {e}")
        return False

def get_admin_stats():
    """Получение статистики из YDB"""
    print("📊 REAL YDB: Getting statistics")
    
    try:
        driver = get_driver()
        if not driver:
            return {}
        
        # Общее количество
        total_query = "SELECT COUNT(*) as total FROM requests;"
        status_query = "SELECT status, COUNT(*) as count FROM requests GROUP BY status;"
        category_query = "SELECT category, COUNT(*) as count FROM requests GROUP BY category;"
        recent_query = "SELECT COUNT(*) as recent FROM requests WHERE created_at > $day_ago;"
        
        session = driver.table_client.session().create()
        
        # Общее количество
        total_result = session.transaction().execute(total_query, commit_tx=True)
        total = total_result[0].rows[0].total if total_result[0].rows else 0
        
        # Статистика по статусам
        status_result = session.transaction().execute(status_query, commit_tx=True)
        status_stats = {row.status: row.count for row in status_result[0].rows}
        
        # Статистика по категориям
        category_result = session.transaction().execute(category_query, commit_tx=True)
        category_stats = {row.category: row.count for row in category_result[0].rows}
        
        # Заявки за последние 24 часа
        day_ago = int(time.time()) - 86400
        recent_result = session.transaction().execute(
            "SELECT COUNT(*) as recent FROM requests WHERE created_at > $day_ago;",
            {'$day_ago': day_ago},
            commit_tx=True
        )
        recent = recent_result[0].rows[0].recent if recent_result[0].rows else 0
        
        stats = {
            'total_requests': total,
            'status_stats': status_stats,
            'category_stats': category_stats,
            'recent_requests': recent,
            'last_updated': int(time.time())
        }
        
        print(f"✅ YDB stats: {total} total, {recent} recent")
        return stats
        
    except Exception as e:
        print(f"❌ YDB stats error: {e}")
        return {}

print("✅ REAL YDB MODULE READY")
print("=" * 60)