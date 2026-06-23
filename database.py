import asyncpg
from config import DATABASE_URL

# Полный список рабочих слотов времени
WORKING_SLOTS = ["10:00", "11:00", "12:00", "13:00", "14:00", "15:00", "16:00", "17:00", "18:00", "19:00"]

# Глобальный пул соединений
pool = None

async def init_db():
    """Инициализация базы данных PostgreSQL и создание таблиц."""
    global pool
    if not pool:
        if not DATABASE_URL or DATABASE_URL == "postgresql://user:password@host/neondb?sslmode=require":
            raise ValueError("DATABASE_URL не задан или содержит шаблонное значение!")
        pool = await asyncpg.create_pool(DATABASE_URL)
        
    async with pool.acquire() as conn:
        # Создаем таблицу услуг
        await conn.execute("""
        CREATE TABLE IF NOT EXISTS services (
            id SERIAL PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            price INTEGER NOT NULL,
            duration INTEGER NOT NULL
        );
        """)
        
        # Создаем таблицу мастеров
        await conn.execute("""
        CREATE TABLE IF NOT EXISTS masters (
            id SERIAL PRIMARY KEY,
            telegram_id BIGINT UNIQUE,
            name VARCHAR(255) NOT NULL,
            description TEXT,
            photo_url TEXT
        );
        """)
        
        # Создаем таблицу записей
        await conn.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id SERIAL PRIMARY KEY,
            user_id BIGINT NOT NULL,
            client_name VARCHAR(255) NOT NULL,
            client_phone VARCHAR(50) NOT NULL,
            service_id INTEGER NOT NULL REFERENCES services(id),
            master_id INTEGER NOT NULL REFERENCES masters(id),
            booking_date VARCHAR(50) NOT NULL,
            booking_time VARCHAR(50) NOT NULL,
            status VARCHAR(50) DEFAULT 'active'
        );
        """)
        
        # Заполняем начальными услугами, если таблица пуста
        count_services = await conn.fetchval("SELECT COUNT(*) FROM services")
        if count_services == 0:
            services = [
                ("Мужская стрижка", 1000, 60),
                ("Стрижка бороды", 600, 30),
                ("Комплекс (Стрижка + Борода)", 1400, 90),
                ("Детская стрижка", 800, 45)
            ]
            await conn.executemany("INSERT INTO services (name, price, duration) VALUES ($1, $2, $3)", services)
            
        # Заполняем начальными мастерами, если таблица пуста
        count_masters = await conn.fetchval("SELECT COUNT(*) FROM masters")
        if count_masters == 0:
            masters = [
                (None, "Алексей", "Топ-барбер с опытом более 5 лет. Специалист по современным стрижкам.", None),
                (None, "Дмитрий", "Специалист по классическим стрижкам и бритью опасной бритвой.", None)
            ]
            await conn.executemany("INSERT INTO masters (telegram_id, name, description, photo_url) VALUES ($1, $2, $3, $4)", masters)

async def close_db():
    """Закрытие пула соединений при остановке бота."""
    global pool
    if pool:
        await pool.close()
        pool = None

# --- Функции для услуг (Services) ---

async def get_services():
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT * FROM services ORDER BY id ASC")

async def get_service_by_id(service_id: int):
    async with pool.acquire() as conn:
        return await conn.fetchrow("SELECT * FROM services WHERE id = $1", service_id)

# --- Функции для мастеров (Masters) ---

async def get_masters():
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT * FROM masters ORDER BY id ASC")

async def get_master_by_id(master_id: int):
    async with pool.acquire() as conn:
        return await conn.fetchrow("SELECT * FROM masters WHERE id = $1", master_id)

async def get_master_by_telegram_id(telegram_id: int):
    async with pool.acquire() as conn:
        return await conn.fetchrow("SELECT * FROM masters WHERE telegram_id = $1", telegram_id)

async def link_master_telegram(telegram_id: int, name: str) -> bool:
    """Привязка Telegram ID к существующему мастеру по его имени."""
    async with pool.acquire() as conn:
        master = await conn.fetchrow("SELECT id FROM masters WHERE name = $1", name)
        if master:
            await conn.execute("UPDATE masters SET telegram_id = $1 WHERE name = $2", telegram_id, name)
            return True
        return False

async def register_new_master(telegram_id: int, name: str, description: str = None) -> bool:
    """Регистрация нового мастера с привязкой Telegram ID."""
    async with pool.acquire() as conn:
        try:
            await conn.execute(
                "INSERT INTO masters (telegram_id, name, description) VALUES ($1, $2, $3)",
                telegram_id, name, description
            )
            return True
        except asyncpg.UniqueViolationError:
            return False

# --- Функции для записей (Bookings) ---

async def get_available_slots(master_id: int, date_str: str):
    """
    Возвращает список свободных слотов времени для мастера на определенную дату.
    Если master_id == 0 (любой мастер), возвращаются слоты, в которые свободен хотя бы один мастер.
    """
    async with pool.acquire() as conn:
        if master_id == 0:
            masters = await conn.fetch("SELECT id FROM masters")
            
            occupied_by_master = {}
            for m in masters:
                m_id = m['id']
                rows = await conn.fetch(
                    "SELECT booking_time FROM bookings WHERE master_id = $1 AND booking_date = $2 AND status = 'active'",
                    m_id, date_str
                )
                occupied = [row['booking_time'] for row in rows]
                occupied_by_master[m_id] = occupied
            
            free_slots = []
            for slot in WORKING_SLOTS:
                for m_id, occupied in occupied_by_master.items():
                    if slot not in occupied:
                        free_slots.append(slot)
                        break
            return free_slots
        else:
            rows = await conn.fetch(
                "SELECT booking_time FROM bookings WHERE master_id = $1 AND booking_date = $2 AND status = 'active'",
                master_id, date_str
            )
            occupied_slots = [row['booking_time'] for row in rows]
            return [slot for slot in WORKING_SLOTS if slot not in occupied_slots]

async def create_booking(user_id: int, client_name: str, client_phone: str, service_id: int, master_id: int, date_str: str, time_str: str):
    """Создает запись на стрижку. Если выбран 'Любой мастер' (master_id=0), выбирает первого свободного."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            target_master_id = master_id
            
            if master_id == 0:
                masters = await conn.fetch("SELECT id FROM masters")
                for m in masters:
                    m_id = m['id']
                    count = await conn.fetchval(
                        "SELECT COUNT(*) FROM bookings WHERE master_id = $1 AND booking_date = $2 AND booking_time = $3 AND status = 'active'",
                        m_id, date_str, time_str
                    )
                    if count == 0:
                        target_master_id = m_id
                        break
                
                if target_master_id == 0:
                    return None

            # Создаем запись и получаем её ID
            booking_id = await conn.fetchval(
                """
                INSERT INTO bookings (user_id, client_name, client_phone, service_id, master_id, booking_date, booking_time)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                RETURNING id
                """,
                user_id, client_name, client_phone, service_id, target_master_id, date_str, time_str
            )
            
            # Возвращаем созданную запись с информацией о мастере и услуге
            return await conn.fetchrow(
                """
                SELECT b.*, m.name as master_name, m.telegram_id as master_tg_id, s.name as service_name, s.price as service_price
                FROM bookings b
                JOIN masters m ON b.master_id = m.id
                JOIN services s ON b.service_id = s.id
                WHERE b.id = $1
                """,
                booking_id
            )

async def get_user_bookings(user_id: int):
    """Возвращает список активных записей пользователя."""
    async with pool.acquire() as conn:
        return await conn.fetch(
            """
            SELECT b.*, m.name as master_name, s.name as service_name, s.price as service_price
            FROM bookings b
            JOIN masters m ON b.master_id = m.id
            JOIN services s ON b.service_id = s.id
            WHERE b.user_id = $1 AND b.status = 'active'
            ORDER BY b.booking_date ASC, b.booking_time ASC
            """,
            user_id
        )

async def get_booking_by_id(booking_id: int):
    async with pool.acquire() as conn:
        return await conn.fetchrow(
            """
            SELECT b.*, m.name as master_name, m.telegram_id as master_tg_id, s.name as service_name, s.price as service_price
            FROM bookings b
            JOIN masters m ON b.master_id = m.id
            JOIN services s ON b.service_id = s.id
            WHERE b.id = $1
            """,
            booking_id
        )

async def cancel_booking(booking_id: int, user_id: int) -> bool:
    """Отменяет запись пользователя."""
    async with pool.acquire() as conn:
        # Проверяем принадлежность записи
        val = await conn.fetchval(
            "SELECT id FROM bookings WHERE id = $1 AND user_id = $2 AND status = 'active'",
            booking_id, user_id
        )
        if not val:
            return False
            
        await conn.execute("UPDATE bookings SET status = 'cancelled' WHERE id = $1", booking_id)
        return True

async def get_bookings_for_admin(date_str: str = None):
    """Возвращает все активные записи на дату (или вообще все активные, если дата не указана)."""
    async with pool.acquire() as conn:
        if date_str:
            query = """
                SELECT b.*, m.name as master_name, s.name as service_name, s.price as service_price
                FROM bookings b
                JOIN masters m ON b.master_id = m.id
                JOIN services s ON b.service_id = s.id
                WHERE b.booking_date = $1 AND b.status = 'active'
                ORDER BY b.booking_time ASC
            """
            return await conn.fetch(query, date_str)
        else:
            query = """
                SELECT b.*, m.name as master_name, s.name as service_name, s.price as service_price
                FROM bookings b
                JOIN masters m ON b.master_id = m.id
                JOIN services s ON b.service_id = s.id
                WHERE b.status = 'active'
                ORDER BY b.booking_date ASC, b.booking_time ASC
            """
            return await conn.fetch(query)
