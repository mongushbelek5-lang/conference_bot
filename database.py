import sqlite3
from datetime import datetime

class ConferenceDB:
    def __init__(self):
        self.conn = sqlite3.connect('conference.db', check_same_thread=False)
        self.cursor = self.conn.cursor()
        self.create_tables()
        self.add_test_data()
    
    def create_tables(self):
        """Создание всех необходимых таблиц"""
        
        # Таблица пользователей
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                fullname TEXT NOT NULL,
                email TEXT NOT NULL,
                phone TEXT,
                organization TEXT,
                registered_at TEXT,
                is_confirmed INTEGER DEFAULT 1
            )
        ''')
        
        # Таблица докладов (программа)
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                speaker TEXT NOT NULL,
                speaker_bio TEXT,
                start_time TEXT NOT NULL,
                end_time TEXT,
                room TEXT NOT NULL,
                description TEXT,
                max_seats INTEGER DEFAULT 100
            )
        ''')
        
        # Таблица регистраций на доклады
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS session_registrations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                session_id INTEGER,
                registered_at TEXT,
                FOREIGN KEY (user_id) REFERENCES users(user_id),
                FOREIGN KEY (session_id) REFERENCES sessions(id)
            )
        ''')
        
        # Таблица сообщений общего чата
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                user_name TEXT,
                message TEXT,
                sent_at TEXT,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        ''')
        
        # Таблица вопросов к спикерам
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                user_name TEXT,
                session_id INTEGER,
                question TEXT,
                is_answered INTEGER DEFAULT 0,
                asked_at TEXT,
                FOREIGN KEY (user_id) REFERENCES users(user_id),
                FOREIGN KEY (session_id) REFERENCES sessions(id)
            )
        ''')
        
        self.conn.commit()
    
    def add_test_data(self):
        """Добавление тестовых данных: программа конференции"""
        
        # Проверяем, есть ли уже данные
        self.cursor.execute("SELECT COUNT(*) FROM sessions")
        count = self.cursor.fetchone()[0]
        
        if count == 0:
            # Данные конференции IT-2026
            sessions = [
                (
                    "🔮 Искусственный интеллект в образовании",
                    "Проф. Иванов Анатолий Сергеевич",
                    "Доктор технических наук, профессор кафедры ИТ, эксперт в области ИИ",
                    "2026-06-10 10:00",
                    "2026-06-10 11:30",
                    "Зал А (2 этаж)",
                    "Как искусственный интеллект меняет систему образования. Практические кейсы внедрения.",
                    50
                ),
                (
                    "⛓️ Блокчейн технологии: настоящее и будущее",
                    "Д-р Петрова Елена Владимировна",
                    "Руководитель лаборатории блокчейн-технологий, автор 50+ научных работ",
                    "2026-06-10 12:00",
                    "2026-06-10 13:30",
                    "Зал Б (2 этаж)",
                    "Обзор современных блокчейн-платформ. Применение в финансах и логистике.",
                    80
                ),
                (
                    "🔐 Кибербезопасность 2026",
                    "Сидоров Константин Николаевич",
                    "Главный аналитик по кибербезопасности компании SecurityLab",
                    "2026-06-10 14:00",
                    "2026-06-10 15:30",
                    "Зал А (2 этаж)",
                    "Актуальные угрозы информационной безопасности. Методы защиты данных.",
                    60
                ),
                (
                    "📱 Разработка мобильных приложений",
                    "Кузнецова Мария Игоревна",
                    "Tech Lead в крупной IT-компании, спикер международных конференций",
                    "2026-06-11 10:00",
                    "2026-06-11 11:30",
                    "Зал В (3 этаж)",
                    "Современные подходы к кроссплатформенной разработке. .NET MAUI vs Flutter.",
                    40
                ),
                (
                    "☁️ Облачные технологии в бизнесе",
                    "Воробьев Дмитрий Сергеевич",
                    "Cloud Architect, сертифицированный эксперт AWS и Azure",
                    "2026-06-11 12:00",
                    "2026-06-11 13:30",
                    "Зал Б (2 этаж)",
                    "Миграция предприятий в облако. Оптимизация затрат на IT-инфраструктуру.",
                    70
                ),
                (
                    "🤖 Нейросети для бизнеса",
                    "Соколова Анна Дмитриевна",
                    "CEO AI-стартапа, победитель конкурса инноваций",
                    "2026-06-11 14:00",
                    "2026-06-11 15:30",
                    "Зал А (2 этаж)",
                    "Как中小企业 могут использовать нейросети. Обзор доступных инструментов.",
                    65
                ),
            ]
            
            self.cursor.executemany('''
                INSERT INTO sessions (title, speaker, speaker_bio, start_time, end_time, room, description, max_seats)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', sessions)
            
            self.conn.commit()
            print("✅ Тестовые данные добавлены")
    
    # ============ МЕТОДЫ ДЛЯ РАБОТЫ С ПОЛЬЗОВАТЕЛЯМИ ============
    
    def register_user(self, user_id, fullname, email, phone=None, organization=None):
        """Регистрация нового участника"""
        try:
            self.cursor.execute('''
                INSERT INTO users (user_id, fullname, email, phone, organization, registered_at, is_confirmed)
                VALUES (?, ?, ?, ?, ?, ?, 1)
            ''', (user_id, fullname, email, phone, organization, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False  # Пользователь уже существует
    
    def is_registered(self, user_id):
        """Проверка, зарегистрирован ли пользователь"""
        self.cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        return self.cursor.fetchone() is not None
    
    def get_user_info(self, user_id):
        """Получение информации о пользователе"""
        self.cursor.execute("SELECT fullname, email, organization FROM users WHERE user_id = ?", (user_id,))
        return self.cursor.fetchone()
    
    def get_all_users(self):
        """Получение всех зарегистрированных пользователей (для рассылки)"""
        self.cursor.execute("SELECT user_id, fullname FROM users WHERE is_confirmed = 1")
        return self.cursor.fetchall()
    
    # ============ МЕТОДЫ ДЛЯ ПРОГРАММЫ КОНФЕРЕНЦИИ ============
    
    def get_program(self):
        """Получение полной программы конференции"""
        self.cursor.execute('''
            SELECT title, speaker, start_time, room, description 
            FROM sessions 
            ORDER BY start_time
        ''')
        return self.cursor.fetchall()
    
    def get_session(self, session_id):
        """Получение информации о конкретном докладе"""
        self.cursor.execute('''
            SELECT title, speaker, speaker_bio, start_time, end_time, room, description, max_seats
            FROM sessions WHERE id = ?
        ''', (session_id,))
        return self.cursor.fetchone()
    
    def register_for_session(self, user_id, session_id):
        """Регистрация на конкретный доклад"""
        try:
            self.cursor.execute('''
                INSERT INTO session_registrations (user_id, session_id, registered_at)
                VALUES (?, ?, ?)
            ''', (user_id, session_id, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
            self.conn.commit()
            return True
        except:
            return False
    
    def get_user_sessions(self, user_id):
        """Получение докладов, на которые записан пользователь"""
        self.cursor.execute('''
            SELECT s.title, s.start_time, s.room 
            FROM sessions s
            JOIN session_registrations sr ON s.id = sr.session_id
            WHERE sr.user_id = ?
            ORDER BY s.start_time
        ''', (user_id,))
        return self.cursor.fetchall()
    
    # ============ МЕТОДЫ ДЛЯ ЧАТА И ВОПРОСОВ ============
    
    def save_message(self, user_id, user_name, message):
        """Сохранение сообщения в чате"""
        self.cursor.execute('''
            INSERT INTO messages (user_id, user_name, message, sent_at)
            VALUES (?, ?, ?, ?)
        ''', (user_id, user_name, message, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        self.conn.commit()
    
    def get_recent_messages(self, limit=30):
        """Получение последних сообщений чата"""
        self.cursor.execute('''
            SELECT user_name, message, sent_at 
            FROM messages 
            ORDER BY id DESC LIMIT ?
        ''', (limit,))
        messages = self.cursor.fetchall()
        return list(reversed(messages))  # В хронологическом порядке
    
    def ask_question(self, user_id, user_name, session_id, question):
        """Задать вопрос спикеру"""
        self.cursor.execute('''
            INSERT INTO questions (user_id, user_name, session_id, question, asked_at)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_id, user_name, session_id, question, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        self.conn.commit()
        return self.cursor.lastrowid
    
    def get_questions_for_session(self, session_id):
        """Получение вопросов для конкретного доклада"""
        self.cursor.execute('''
            SELECT user_name, question, asked_at 
            FROM questions 
            WHERE session_id = ? AND is_answered = 0
            ORDER BY asked_at
        ''', (session_id,))
        return self.cursor.fetchall()
    
    # ============ СТАТИСТИКА ============
    
    def get_stats(self):
        """Получение статистики конференции"""
        self.cursor.execute("SELECT COUNT(*) FROM users")
        total_users = self.cursor.fetchone()[0]
        
        self.cursor.execute("SELECT COUNT(*) FROM messages")
        total_messages = self.cursor.fetchone()[0]
        
        self.cursor.execute("SELECT COUNT(*) FROM session_registrations")
        total_registrations = self.cursor.fetchone()[0]
        
        return {
            'total_users': total_users,
            'total_messages': total_messages,
            'total_registrations': total_registrations
        }
    
    def close(self):
        """Закрытие соединения с БД"""
        self.conn.close()
