import telebot
from telebot import types
import sqlite3
from datetime import datetime
import threading
import time
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import qrcode
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib import colors

# ============ НАСТРОЙКИ ============
TOKEN = "8737392936:AAFu_klXmig8uqZFHod_Eq1tPfSPKU0EzLo"

# Настройки Email
EMAIL_SENDER = "your_email@gmail.com"
EMAIL_PASSWORD = "your_app_password"
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587

bot = telebot.TeleBot(TOKEN)

# ============ ФУНКЦИЯ ДЛЯ БЕЗОПАСНОЙ ОТПРАВКИ ============
def safe_send(chat_id, text, reply_markup=None):
    """Отправляет сообщение без спецсимволов"""
    # Убираем все проблемные символы
    clean_text = text.replace('*', '').replace('_', '').replace('[', '').replace(']', '')
    clean_text = clean_text.replace('(', '').replace(')', '').replace('~', '').replace('`', '')
    clean_text = clean_text.replace('>', '').replace('#', '').replace('+', '').replace('-', '')
    clean_text = clean_text.replace('=', '').replace('|', '').replace('{', '').replace('}', '')
    bot.send_message(chat_id, clean_text, reply_markup=reply_markup)

# ============ БАЗА ДАННЫХ ============
conn = sqlite3.connect('conference.db', check_same_thread=False)
cursor = conn.cursor()

# Создание таблиц
cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        fullname TEXT,
        email TEXT,
        role TEXT DEFAULT 'Участник',
        registered_at TEXT
    )
''')

cursor.execute('''
    CREATE TABLE IF NOT EXISTS conferences (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT,
        speaker TEXT,
        date TEXT,
        time TEXT,
        location TEXT,
        description TEXT,
        organizer_id INTEGER,
        material_file_id TEXT,
        material_file_name TEXT,
        created_at TEXT
    )
''')

cursor.execute('''
    CREATE TABLE IF NOT EXISTS user_conferences (
        user_id INTEGER,
        conference_id INTEGER,
        status TEXT DEFAULT 'registered',
        registered_at TEXT,
        attended_at TEXT,
        rating INTEGER,
        review TEXT,
        qr_code TEXT,
        certificate_sent INTEGER DEFAULT 0,
        PRIMARY KEY (user_id, conference_id)
    )
''')

cursor.execute('''
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        conference_id INTEGER,
        user_id INTEGER,
        user_name TEXT,
        message TEXT,
        sent_at TEXT
    )
''')

conn.commit()

# ============ ТЕСТОВАЯ КОНФЕРЕНЦИЯ ============
def add_test_conference():
    cursor.execute("SELECT COUNT(*) FROM conferences")
    count = cursor.fetchone()[0]
    
    if count == 0:
        cursor.execute('''
            INSERT INTO conferences (title, speaker, date, time, location, description, organizer_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', ("Международная конференция по ИИ", 
              "Проф. Иванов А.А.", 
              "2026-06-10", 
              "10:00", 
              "г. Улан-Удэ, ул. Смолина, 24а", 
              "Ежегодная конференция по искусственному интеллекту", 
              0, 
              datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        conn.commit()
        print("Добавлена тестовая конференция")

add_test_conference()

# ============ ФУНКЦИИ БАЗЫ ДАННЫХ ============

def register_user(user_id, fullname, email):
    try:
        cursor.execute("INSERT INTO users (user_id, fullname, email, role, registered_at) VALUES (?, ?, ?, 'Участник', ?)",
                      (user_id, fullname, email, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
        conn.commit()
        return True
    except:
        return False

def is_registered(user_id):
    cursor.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
    return cursor.fetchone() is not None

def get_user_info(user_id):
    cursor.execute("SELECT fullname, email, role FROM users WHERE user_id = ?", (user_id,))
    return cursor.fetchone()

def set_user_role(user_id, role):
    cursor.execute("UPDATE users SET role = ? WHERE user_id = ?", (role, user_id))
    conn.commit()

def create_conference(title, speaker, date, time, location, description, organizer_id):
    cursor.execute('''
        INSERT INTO conferences (title, speaker, date, time, location, description, organizer_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (title, speaker, date, time, location, description, organizer_id, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    return cursor.lastrowid

def get_all_conferences():
    cursor.execute("SELECT id, title, speaker, date, time, location, description, organizer_id FROM conferences ORDER BY date, time")
    return cursor.fetchall()

def get_conference(conf_id):
    cursor.execute("SELECT id, title, speaker, date, time, location, description, organizer_id, material_file_id, material_file_name FROM conferences WHERE id = ?", (conf_id,))
    return cursor.fetchone()

def update_conference(conf_id, title, speaker, date, time, location, description):
    cursor.execute('''
        UPDATE conferences 
        SET title = ?, speaker = ?, date = ?, time = ?, location = ?, description = ?
        WHERE id = ?
    ''', (title, speaker, date, time, location, description, conf_id))
    conn.commit()

def update_conference_material(conf_id, file_id, file_name):
    cursor.execute("UPDATE conferences SET material_file_id = ?, material_file_name = ? WHERE id = ?",
                  (file_id, file_name, conf_id))
    conn.commit()

def delete_conference(conf_id):
    cursor.execute("DELETE FROM conferences WHERE id = ?", (conf_id,))
    cursor.execute("DELETE FROM user_conferences WHERE conference_id = ?", (conf_id,))
    cursor.execute("DELETE FROM messages WHERE conference_id = ?", (conf_id,))
    conn.commit()

def register_for_conference(user_id, conference_id):
    qr_data = f"user_{user_id}_conf_{conference_id}"
    qr_path = generate_qr_code(qr_data, user_id, conference_id)
    
    cursor.execute('''
        INSERT OR REPLACE INTO user_conferences (user_id, conference_id, status, registered_at, qr_code)
        VALUES (?, ?, 'registered', ?, ?)
    ''', (user_id, conference_id, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), qr_path))
    conn.commit()
    
    if qr_path and os.path.exists(qr_path):
        with open(qr_path, 'rb') as f:
            bot.send_photo(user_id, f, caption="Ваш QR-код для входа на конференцию")
    return True

def cancel_registration(user_id, conference_id):
    cursor.execute("SELECT qr_code FROM user_conferences WHERE user_id = ? AND conference_id = ?", (user_id, conference_id))
    row = cursor.fetchone()
    if row and row[0] and os.path.exists(row[0]):
        os.remove(row[0])
    cursor.execute("DELETE FROM user_conferences WHERE user_id = ? AND conference_id = ?", (user_id, conference_id))
    conn.commit()

def is_registered_for_conference(user_id, conference_id):
    cursor.execute("SELECT status FROM user_conferences WHERE user_id = ? AND conference_id = ?", (user_id, conference_id))
    row = cursor.fetchone()
    return row is not None and row[0] == 'registered'

def mark_attended(user_id, conference_id):
    cursor.execute('''
        UPDATE user_conferences 
        SET status = 'attended', attended_at = ?
        WHERE user_id = ? AND conference_id = ?
    ''', (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), user_id, conference_id))
    conn.commit()

def add_review(user_id, conference_id, rating, review_text):
    cursor.execute('''
        UPDATE user_conferences 
        SET rating = ?, review = ?
        WHERE user_id = ? AND conference_id = ?
    ''', (rating, review_text, user_id, conference_id))
    conn.commit()
    cursor.execute("UPDATE user_conferences SET certificate_sent = 0 WHERE user_id = ? AND conference_id = ?",
                  (user_id, conference_id))
    conn.commit()

def has_reviewed(user_id, conference_id):
    cursor.execute("SELECT rating FROM user_conferences WHERE user_id = ? AND conference_id = ? AND rating IS NOT NULL", (user_id, conference_id))
    return cursor.fetchone() is not None

def mark_certificate_sent(user_id, conference_id):
    cursor.execute("UPDATE user_conferences SET certificate_sent = 1 WHERE user_id = ? AND conference_id = ?",
                  (user_id, conference_id))
    conn.commit()

def is_certificate_sent(user_id, conference_id):
    cursor.execute("SELECT certificate_sent FROM user_conferences WHERE user_id = ? AND conference_id = ?",
                  (user_id, conference_id))
    row = cursor.fetchone()
    return row and row[0] == 1

def get_user_attended_count(user_id):
    cursor.execute("SELECT COUNT(*) FROM user_conferences WHERE user_id = ? AND status = 'attended'", (user_id,))
    return cursor.fetchone()[0]

def get_user_avg_rating(user_id):
    cursor.execute("SELECT AVG(rating) FROM user_conferences WHERE user_id = ? AND status = 'attended' AND rating IS NOT NULL", (user_id,))
    row = cursor.fetchone()
    return round(row[0], 1) if row and row[0] else 0

def save_message(conference_id, user_id, user_name, message):
    cursor.execute('''
        INSERT INTO messages (conference_id, user_id, user_name, message, sent_at)
        VALUES (?, ?, ?, ?, ?)
    ''', (conference_id, user_id, user_name, message, datetime.now().strftime("%H:%M:%S")))
    conn.commit()

def get_messages(conference_id, limit=50):
    cursor.execute('''
        SELECT user_name, message, sent_at
        FROM messages
        WHERE conference_id = ?
        ORDER BY id DESC LIMIT ?
    ''', (conference_id, limit))
    rows = cursor.fetchall()
    return list(reversed(rows))

def get_conference_participants(conference_id):
    cursor.execute('''
        SELECT u.user_id, u.fullname, u.email, u.role
        FROM user_conferences uc
        JOIN users u ON uc.user_id = u.user_id
        WHERE uc.conference_id = ? AND uc.status = 'registered'
    ''', (conference_id,))
    return cursor.fetchall()

def is_organizer(user_id, conference_id):
    cursor.execute("SELECT organizer_id FROM conferences WHERE id = ?", (conference_id,))
    row = cursor.fetchone()
    return row and row[0] == user_id

# ============ PDF СЕРТИФИКАТ ============
# ============ РУССКИЙ ШРИФТ БЕЗ СКАЧИВАНИЯ ============
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase import ttfonts
import os

# Регистрируем стандартный шрифт Windows (если есть)
def register_russian_font():
    """Регистрация шрифта с поддержкой русского языка"""
    possible_fonts = [
        "C:/Windows/Fonts/times.ttf",           # Windows Times New Roman
        "C:/Windows/Fonts/arial.ttf",           # Windows Arial
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",  # Linux
        "/System/Library/Fonts/Times.ttc",      # MacOS
    ]
    
    for font_path in possible_fonts:
        if os.path.exists(font_path):
            try:
                pdfmetrics.registerFont(ttfonts.TTFont('RussianFont', font_path))
                return 'RussianFont'
            except:
                continue
    
    # Если шрифтов нет, используем стандартный (латиница)
    return 'Helvetica'

RUSSIAN_FONT = register_russian_font()

def generate_pdf_certificate(user_name, conf_title, conf_date, conf_location, user_id, conf_id):
    """Генерация красивого PDF-сертификата с поддержкой русского языка"""
    filename = f"certificate_{user_id}_{conf_id}.pdf"
    filepath = os.path.join(os.getcwd(), filename)
    
    c = canvas.Canvas(filepath, pagesize=A4)
    width, height = A4
    
    # ===== ЛОГОТИП =====
    if os.path.exists("logo.png"):
        from reportlab.lib.utils import ImageReader
        logo = ImageReader("logo.png")
        c.drawImage(logo, width - 80, height - 80, width=40, height=40, mask='auto')
        c.drawImage(logo, 40, height - 80, width=40, height=40, mask='auto')
    
    # Золотая рамка
    c.setStrokeColor(colors.Color(0.85, 0.65, 0.15))
    c.setLineWidth(5)
    c.rect(30, 30, width - 60, height - 60)
    
    # Внутренняя рамка
    c.setStrokeColor(colors.Color(0.7, 0.5, 0.1))
    c.setLineWidth(1.5)
    c.rect(38, 38, width - 76, height - 76)
    
    # Заголовок
    c.setFont(RUSSIAN_FONT, 38)
    c.setFillColor(colors.Color(0.6, 0.4, 0.1))
    c.drawCentredString(width / 2, height - 120, "СЕРТИФИКАТ")
    
    # Линия
    c.line(width / 2 - 150, height - 140, width / 2 + 150, height - 140)
    
    # Текст
    c.setFont(RUSSIAN_FONT, 14)
    c.setFillColor(colors.darkgray)
    c.drawCentredString(width / 2, height - 180, "настоящим подтверждает, что")
    
    # Имя участника
    c.setFont(RUSSIAN_FONT, 28)
    c.setFillColor(colors.Color(0.2, 0.3, 0.5))
    c.drawCentredString(width / 2, height - 240, user_name)
    
    # Детали
    c.setFont(RUSSIAN_FONT, 14)
    c.setFillColor(colors.black)
    c.drawCentredString(width / 2, height - 300, "принял(а) участие в конференции")
    
    c.setFont(RUSSIAN_FONT, 16)
    c.setFillColor(colors.Color(0.85, 0.65, 0.15))
    c.drawCentredString(width / 2, height - 340, f"«{conf_title}»")
    
    c.setFont(RUSSIAN_FONT, 12)
    c.setFillColor(colors.gray)
    c.drawCentredString(width / 2, height - 380, f"Дата проведения: {conf_date}")
    c.drawCentredString(width / 2, height - 400, f"Место проведения: {conf_location}")
    
    # Подпись
    c.setFont(RUSSIAN_FONT, 10)
    c.drawString(80, 100, "Председатель оргкомитета")
    c.line(80, 90, 250, 90)
    c.drawString(100, 75, "_____________ /Проф. Иванов А.А./")
    
    c.save()
    return filepath

def send_certificate(user_id, conf_id):
    """Отправка красивого сертификата пользователю"""
    user_info = get_user_info(user_id)
    conf = get_conference(conf_id)
    
    if user_info and conf:
        # Формируем дату для сертификата
        cert_date = conf[3]
        if conf[4]:
            cert_date = f"{conf[3]} в {conf[4]}"
        
        cert_path = generate_pdf_certificate(
            user_name=user_info[0],
            conf_title=conf[1],
            conf_date=cert_date,
            conf_location=conf[5],
            user_id=user_id,
            conf_id=conf_id
        )
        
        if os.path.exists(cert_path):
            with open(cert_path, 'rb') as f:
                bot.send_document(
                    user_id, 
                    f, 
                    caption="🏆 Поздравляем! Ваш сертификат участника конференции готов."
                )
            mark_certificate_sent(user_id, conf_id)
            os.remove(cert_path)
            return True
    return False
# ============ QR-КОД ============

def generate_qr_code(data, user_id, conf_id):
    qr_dir = "qr_codes"
    if not os.path.exists(qr_dir):
        os.makedirs(qr_dir)
    
    filename = f"{qr_dir}/qr_{user_id}_{conf_id}.png"
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    img.save(filename)
    return filename

# ============ EMAIL ============

def send_email_notification(to_email, subject, body):
    try:
        msg = MIMEMultipart()
        msg['From'] = EMAIL_SENDER
        msg['To'] = to_email
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'plain', 'utf-8'))
        
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(EMAIL_SENDER, EMAIL_PASSWORD)
            server.send_message(msg)
        return True
    except Exception as e:
        print(f"Email error: {e}")
        return False

# ============ КЛАВИАТУРЫ ============

def main_menu_keyboard():
    keyboard = types.ReplyKeyboardMarkup(row_width=2, resize_keyboard=True)
    btn1 = types.KeyboardButton("Конференции")
    btn2 = types.KeyboardButton("Создать конференцию")
    btn3 = types.KeyboardButton("Личный кабинет")
    btn4 = types.KeyboardButton("Помощь")
    btn5 = types.KeyboardButton("Рейтинг спикеров")
    keyboard.add(btn1, btn2, btn3, btn4, btn5)
    return keyboard

def conference_actions_keyboard(conf_id, user_id):
    keyboard = types.InlineKeyboardMarkup(row_width=2)
    
    if is_registered_for_conference(user_id, conf_id):
        keyboard.add(types.InlineKeyboardButton("Открепиться", callback_data=f"cancel_{conf_id}"))
        keyboard.add(types.InlineKeyboardButton("Получить QR-код", callback_data=f"qr_{conf_id}"))
    else:
        keyboard.add(types.InlineKeyboardButton("Записаться", callback_data=f"join_{conf_id}"))
    
    keyboard.add(types.InlineKeyboardButton("Программа", callback_data=f"program_{conf_id}"))
    keyboard.add(types.InlineKeyboardButton("Чат конференции", callback_data=f"chat_{conf_id}"))
    keyboard.add(types.InlineKeyboardButton("Оставить отзыв", callback_data=f"review_{conf_id}"))
    
    conf = get_conference(conf_id)
    if conf and conf[8]:
        keyboard.add(types.InlineKeyboardButton("Скачать материалы", callback_data=f"material_{conf_id}"))
    
    if is_organizer(user_id, conf_id):
        keyboard.add(types.InlineKeyboardButton("Редактировать", callback_data=f"edit_{conf_id}"))
        keyboard.add(types.InlineKeyboardButton("Удалить", callback_data=f"delete_{conf_id}"))
    
    keyboard.add(types.InlineKeyboardButton("Обновить", callback_data=f"refresh_{conf_id}"))
    return keyboard

def role_selection_keyboard():
    keyboard = types.InlineKeyboardMarkup(row_width=2)
    for role in ["VIP", "Спикер", "Волонтер", "Участник"]:
        keyboard.add(types.InlineKeyboardButton(role, callback_data=f"role_{role}"))
    return keyboard

# ============ ХРАНИЛИЩЕ ============
user_active_chat = {}

# ============ КОМАНДЫ ============

@bot.message_handler(commands=['start'])
def start(message):
    user_id = message.from_user.id
    if not is_registered(user_id):
        msg = bot.send_message(message.chat.id, "Добро пожаловать! Введите ваше ФИО:")
        bot.register_next_step_handler(msg, get_name)
    else:
        user_info = get_user_info(user_id)
        safe_send(message.chat.id, f"С возвращением, {user_info[0]}!\n\nВыберите действие:", main_menu_keyboard())

def get_name(message):
    user_id = message.from_user.id
    name = message.text
    msg = bot.send_message(message.chat.id, "Введите ваш Email:")
    bot.register_next_step_handler(msg, lambda m: get_email(m, name))

def get_email(message, name):
    user_id = message.from_user.id
    email = message.text
    if '@' not in email:
        msg = bot.send_message(message.chat.id, "Неверный email. Попробуйте снова:")
        bot.register_next_step_handler(msg, lambda m: get_email(m, name))
        return
    
    register_user(user_id, name, email)
    safe_send(message.chat.id, f"Регистрация завершена!\nФИО: {name}\nEmail: {email}\n\nВыберите действие:", main_menu_keyboard())

@bot.message_handler(commands=['leave_chat'])
def leave_chat(message):
    user_id = message.from_user.id
    if user_id in user_active_chat:
        del user_active_chat[user_id]
        bot.send_message(message.chat.id, "Вы вышли из чата конференции")
    else:
        bot.send_message(message.chat.id, "Вы не находитесь в чате")

@bot.message_handler(commands=['set_role'])
def set_role_command(message):
    user_id = message.from_user.id
    if not is_registered(user_id):
        bot.send_message(message.chat.id, "Сначала зарегистрируйтесь: /start")
        return
    bot.send_message(message.chat.id, "Выберите вашу роль:", reply_markup=role_selection_keyboard())

@bot.message_handler(commands=['speaker_rating'])
def speaker_rating_command(message):
    user_id = message.from_user.id
    if not is_registered(user_id):
        bot.send_message(message.chat.id, "Сначала зарегистрируйтесь: /start")
        return
    
    cursor.execute('''
        SELECT c.speaker, AVG(uc.rating) as avg_rating, COUNT(uc.rating) as votes_count
        FROM conferences c
        JOIN user_conferences uc ON c.id = uc.conference_id
        WHERE uc.rating IS NOT NULL
        GROUP BY c.speaker
        ORDER BY avg_rating DESC
    ''')
    speakers = cursor.fetchall()
    
    if not speakers:
        bot.send_message(message.chat.id, "Пока нет оценок спикеров")
        return
    
    text = "РЕЙТИНГ СПИКЕРОВ\n\n"
    for i, (speaker, rating, votes) in enumerate(speakers, 1):
        if i == 1:
            medal = "1 место"
        elif i == 2:
            medal = "2 место"
        elif i == 3:
            medal = "3 место"
        else:
            medal = f"{i} место"
        text += f"{medal}: {speaker}\n   Рейтинг: {rating:.1f}/10\n   Голосов: {votes}\n\n"
    
    safe_send(message.chat.id, text)

# ============ МЕНЮ ============

@bot.message_handler(func=lambda message: message.text == "Конференции")
def show_conferences(message):
    user_id = message.from_user.id
    if not is_registered(user_id):
        bot.send_message(message.chat.id, "Сначала зарегистрируйтесь: /start")
        return
    
    confs = get_all_conferences()
    if not confs:
        bot.send_message(message.chat.id, "Пока нет доступных конференций.\n\nВы можете создать свою через меню 'Создать конференцию'")
        return
    
    for conf in confs:
        conf_id = conf[0]
        title = conf[1]
        speaker = conf[2]
        date = conf[3]
        time = conf[4]
        location = conf[5]
        desc = conf[6][:100]
        
        status = "Записан" if is_registered_for_conference(user_id, conf_id) else "Не записан"
        
        text = f"{title}\n   Спикер: {speaker}\n   Дата: {date} в {time}\n   Место: {location}\n   Ваш статус: {status}"
        
        keyboard = conference_actions_keyboard(conf_id, user_id)
        bot.send_message(message.chat.id, text, reply_markup=keyboard)

@bot.message_handler(func=lambda message: message.text == "Создать конференцию")
def organize_conference(message):
    user_id = message.from_user.id
    if not is_registered(user_id):
        bot.send_message(message.chat.id, "Сначала зарегистрируйтесь: /start")
        return
    
    msg = bot.send_message(message.chat.id, "Создание новой конференции\n\nВведите название конференции:")
    bot.register_next_step_handler(msg, get_conf_title)

def get_conf_title(message):
    title = message.text
    msg = bot.send_message(message.chat.id, "Введите имя спикера:")
    bot.register_next_step_handler(msg, lambda m: get_conf_speaker(m, title))

def get_conf_speaker(message, title):
    speaker = message.text
    msg = bot.send_message(message.chat.id, "Введите дату (ГГГГ-ММ-ДД):")
    bot.register_next_step_handler(msg, lambda m: get_conf_date(m, title, speaker))

def get_conf_date(message, title, speaker):
    date = message.text
    msg = bot.send_message(message.chat.id, "Введите время (ЧЧ:ММ):")
    bot.register_next_step_handler(msg, lambda m: get_conf_time(m, title, speaker, date))

def get_conf_time(message, title, speaker, date):
    time = message.text
    msg = bot.send_message(message.chat.id, "Введите место проведения:")
    bot.register_next_step_handler(msg, lambda m: get_conf_location(m, title, speaker, date, time))

def get_conf_location(message, title, speaker, date, time):
    location = message.text
    msg = bot.send_message(message.chat.id, "Введите описание конференции:")
    bot.register_next_step_handler(msg, lambda m: get_conf_desc(m, title, speaker, date, time, location))

def get_conf_desc(message, title, speaker, date, time, location):
    user_id = message.from_user.id
    description = message.text
    
    conf_id = create_conference(title, speaker, date, time, location, description, user_id)
    register_for_conference(user_id, conf_id)
    
    safe_send(message.chat.id, 
        f"Конференция создана!\n\nНазвание: {title}\nСпикер: {speaker}\nДата: {date} в {time}\nМесто: {location}\n\nВы автоматически записаны как организатор",
        main_menu_keyboard())

@bot.message_handler(func=lambda message: message.text == "Личный кабинет")
def profile(message):
    user_id = message.from_user.id
    if not is_registered(user_id):
        bot.send_message(message.chat.id, "Сначала зарегистрируйтесь: /start")
        return
    
    user_info = get_user_info(user_id)
    attended_count = get_user_attended_count(user_id)
    avg_rating = get_user_avg_rating(user_id)
    
    registrations = []
    for conf in get_all_conferences():
        if is_registered_for_conference(user_id, conf[0]):
            registrations.append(conf)
    
    text = f"ЛИЧНЫЙ КАБИНЕТ\n\nФИО: {user_info[0]}\nEmail: {user_info[1]}\nРоль: {user_info[2]}\n\nСТАТИСТИКА\n   Прикрепленных конференций: {len(registrations)}\n   Посещенных конференций: {attended_count}\n   Средняя оценка: {avg_rating}\n\n"
    
    if registrations:
        text += "ВАШИ КОНФЕРЕНЦИИ:\n"
        for conf in registrations:
            is_org = " (организатор)" if is_organizer(user_id, conf[0]) else ""
            text += f"   - {conf[1]} - {conf[3]} {conf[4]}{is_org}\n"
    
    keyboard = types.InlineKeyboardMarkup()
    keyboard.add(types.InlineKeyboardButton("Сменить роль", callback_data="change_role"))
    
    safe_send(message.chat.id, text, keyboard)

@bot.message_handler(func=lambda message: message.text == "Помощь")
def help_menu(message):
    text = """
ПОМОЩЬ

Команды:
/start - Начать работу
/leave_chat - Выйти из чата
/set_role - Выбрать роль
/speaker_rating - Рейтинг спикеров

Функции бота:
- Запись на конференции
- Чат конференции
- Отзывы и оценки
- QR-код для входа
- PDF-сертификат
- Скачивание материалов

Как получить сертификат:
1. Запишитесь на конференцию
2. Посетите конференцию
3. Оставьте отзыв
4. Бот автоматически отправит сертификат
    """
    safe_send(message.chat.id, text, main_menu_keyboard())

@bot.message_handler(func=lambda message: message.text == "Рейтинг спикеров")
def rating_menu(message):
    speaker_rating_command(message)

# ============ ОБРАБОТКА КНОПОК ============

@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call):
    user_id = call.from_user.id
    data = call.data
    
    if not is_registered(user_id):
        bot.answer_callback_query(call.id, "Сначала зарегистрируйтесь: /start", show_alert=True)
        return
    
    if data == "change_role":
        bot.edit_message_text("Выберите вашу роль:", call.message.chat.id, call.message.message_id, reply_markup=role_selection_keyboard())
        bot.answer_callback_query(call.id)
        return
    
    elif data.startswith("role_"):
        role = data.split("_")[1]
        set_user_role(user_id, role)
        bot.answer_callback_query(call.id, f"Роль '{role}' присвоена!", show_alert=True)
        bot.edit_message_text(f"Роль изменена на {role}", call.message.chat.id, call.message.message_id)
        return
    
    elif data.startswith("join_"):
        conf_id = int(data.split("_")[1])
        register_for_conference(user_id, conf_id)
        bot.answer_callback_query(call.id, "Вы записались!", show_alert=True)
        
        conf = get_conference(conf_id)
        if conf:
            text = f"{conf[1]}\n   Спикер: {conf[2]}\n   Дата: {conf[3]} в {conf[4]}\n   Место: {conf[5]}\n   Вы записаны!"
            keyboard = conference_actions_keyboard(conf_id, user_id)
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=keyboard)
    
    elif data.startswith("cancel_"):
        conf_id = int(data.split("_")[1])
        if user_id in user_active_chat and user_active_chat[user_id] == conf_id:
            del user_active_chat[user_id]
        cancel_registration(user_id, conf_id)
        bot.answer_callback_query(call.id, "Участие отменено", show_alert=True)
        
        conf = get_conference(conf_id)
        if conf:
            text = f"{conf[1]}\n   Спикер: {conf[2]}\n   Дата: {conf[3]} в {conf[4]}\n   Место: {conf[5]}\n   Вы не записаны"
            keyboard = conference_actions_keyboard(conf_id, user_id)
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=keyboard)
    
    elif data.startswith("qr_"):
        conf_id = int(data.split("_")[1])
        qr_data = f"user_{user_id}_conf_{conf_id}"
        qr_path = generate_qr_code(qr_data, user_id, conf_id)
        if os.path.exists(qr_path):
            with open(qr_path, 'rb') as f:
                bot.send_photo(user_id, f, caption="Ваш QR-код для входа")
        bot.answer_callback_query(call.id)
    
    elif data.startswith("refresh_"):
        conf_id = int(data.split("_")[1])
        conf = get_conference(conf_id)
        if conf:
            status = "Записан" if is_registered_for_conference(user_id, conf_id) else "Не записан"
            text = f"{conf[1]}\n   Спикер: {conf[2]}\n   Дата: {conf[3]} в {conf[4]}\n   Место: {conf[5]}\n   Статус: {status}"
            keyboard = conference_actions_keyboard(conf_id, user_id)
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=keyboard)
        bot.answer_callback_query(call.id)
    
    elif data.startswith("program_"):
        conf_id = int(data.split("_")[1])
        conf = get_conference(conf_id)
        if conf:
            text = f"ПРОГРАММА КОНФЕРЕНЦИИ\n\nНазвание: {conf[1]}\nСпикер: {conf[2]}\nДата: {conf[3]} в {conf[4]}\nМесто: {conf[5]}\n\nОписание:\n{conf[6]}"
            safe_send(call.message.chat.id, text)
        bot.answer_callback_query(call.id)
    
    elif data.startswith("material_"):
        conf_id = int(data.split("_")[1])
        conf = get_conference(conf_id)
        if conf and conf[8]:
            try:
                bot.send_document(user_id, conf[8], caption=f"Материалы: {conf[9]}")
            except:
                bot.send_message(user_id, "Ошибка загрузки материалов")
        else:
            bot.send_message(user_id, "Материалы ещё не загружены")
        bot.answer_callback_query(call.id)
    
    elif data.startswith("chat_"):
        conf_id = int(data.split("_")[1])
        if not is_registered_for_conference(user_id, conf_id):
            bot.answer_callback_query(call.id, "Сначала запишитесь!", show_alert=True)
            return
        
        user_active_chat[user_id] = conf_id
        conf = get_conference(conf_id)
        
        bot.send_message(call.message.chat.id, f"Вы вошли в чат конференции: {conf[1]}\n\nПросто напишите сообщение - его увидят все участники!\n\nЧтобы выйти: /leave_chat")
        
        messages = get_messages(conf_id, 20)
        if messages:
            history = "Последние сообщения:\n\n"
            for name, msg, t in messages[-10:]:
                history += f"{name}: {msg}\n({t})\n\n"
            bot.send_message(call.message.chat.id, history)
        
        bot.answer_callback_query(call.id)
    
    elif data.startswith("review_"):
        conf_id = int(data.split("_")[1])
        
        if is_organizer(user_id, conf_id):
            bot.answer_callback_query(call.id, "Организатор не может оценивать свою конференцию!", show_alert=True)
            return
        
        if has_reviewed(user_id, conf_id):
            bot.answer_callback_query(call.id, "Вы уже оставляли отзыв!", show_alert=True)
            if not is_certificate_sent(user_id, conf_id):
                send_certificate(user_id, conf_id)
                bot.send_message(call.message.chat.id, "Ваш сертификат отправлен!")
            return
        
        keyboard = types.InlineKeyboardMarkup(row_width=5)
        for i in range(1, 11):
            keyboard.add(types.InlineKeyboardButton(str(i), callback_data=f"rate_{conf_id}_{i}"))
        
        bot.send_message(call.message.chat.id, "Оцените конференцию (1-10):", reply_markup=keyboard)
        bot.answer_callback_query(call.id)
    
    elif data.startswith("rate_"):
        parts = data.split("_")
        conf_id = int(parts[1])
        rating = int(parts[2])
        
        msg = bot.send_message(call.message.chat.id, "Напишите ваш отзыв:")
        bot.register_next_step_handler(msg, lambda m: save_review(m, user_id, conf_id, rating))
        bot.delete_message(call.message.chat.id, call.message.message_id)
    
    elif data.startswith("edit_"):
        conf_id = int(data.split("_")[1])
        if not is_organizer(user_id, conf_id):
            bot.answer_callback_query(call.id, "Только организатор может редактировать!", show_alert=True)
            return
        
        conf = get_conference(conf_id)
        if conf:
            keyboard = types.InlineKeyboardMarkup(row_width=1)
            keyboard.add(types.InlineKeyboardButton("Название", callback_data=f"editf_title_{conf_id}"))
            keyboard.add(types.InlineKeyboardButton("Спикер", callback_data=f"editf_speaker_{conf_id}"))
            keyboard.add(types.InlineKeyboardButton("Дата", callback_data=f"editf_date_{conf_id}"))
            keyboard.add(types.InlineKeyboardButton("Время", callback_data=f"editf_time_{conf_id}"))
            keyboard.add(types.InlineKeyboardButton("Место", callback_data=f"editf_location_{conf_id}"))
            keyboard.add(types.InlineKeyboardButton("Описание", callback_data=f"editf_desc_{conf_id}"))
            keyboard.add(types.InlineKeyboardButton("Назад", callback_data=f"refresh_{conf_id}"))
            bot.edit_message_text("Что редактируем?", call.message.chat.id, call.message.message_id, reply_markup=keyboard)
        bot.answer_callback_query(call.id)
    
    elif data.startswith("editf_"):
        parts = data.split("_")
        field = parts[1]
        conf_id = int(parts[2])
        
        prompts = {
            'title': 'Введите новое название:',
            'speaker': 'Введите нового спикера:',
            'date': 'Введите новую дату (ГГГГ-ММ-ДД):',
            'time': 'Введите новое время (ЧЧ:ММ):',
            'location': 'Введите новое место:',
            'desc': 'Введите новое описание:'
        }
        
        msg = bot.send_message(call.message.chat.id, prompts.get(field, "Введите новое значение:"))
        bot.register_next_step_handler(msg, lambda m: update_field(m, conf_id, field))
        bot.delete_message(call.message.chat.id, call.message.message_id)
    
    elif data.startswith("delete_"):
        conf_id = int(data.split("_")[1])
        if not is_organizer(user_id, conf_id):
            bot.answer_callback_query(call.id, "Только организатор может удалить!", show_alert=True)
            return
        
        delete_conference(conf_id)
        bot.answer_callback_query(call.id, "Конференция удалена", show_alert=True)
        bot.delete_message(call.message.chat.id, call.message.message_id)

def update_field(message, conf_id, field):
    new_value = message.text
    conf = get_conference(conf_id)
    if conf:
        title = conf[1] if field != 'title' else new_value
        speaker = conf[2] if field != 'speaker' else new_value
        date = conf[3] if field != 'date' else new_value
        time = conf[4] if field != 'time' else new_value
        location = conf[5] if field != 'location' else new_value
        description = conf[6] if field != 'desc' else new_value
        
        update_conference(conf_id, title, speaker, date, time, location, description)
        safe_send(message.chat.id, "Конференция обновлена!", main_menu_keyboard())

def save_review(message, user_id, conf_id, rating):
    review_text = message.text
    add_review(user_id, conf_id, rating, review_text)
    mark_attended(user_id, conf_id)
    
    bot.send_message(message.chat.id, f"Спасибо за отзыв!\nОценка: {rating}/10\n\nСертификат будет отправлен через несколько секунд", reply_markup=main_menu_keyboard())
    
    send_certificate(user_id, conf_id)

# ============ ОБРАБОТКА ЧАТА ============

@bot.message_handler(func=lambda message: True)
def handle_chat(message):
    user_id = message.from_user.id
    
    if message.text.startswith('/'):
        return
    
    if message.text in ["Конференции", "Создать конференцию", "Личный кабинет", "Помощь", "Рейтинг спикеров"]:
        return
    
    if user_id in user_active_chat:
        conf_id = user_active_chat[user_id]
        
        if not is_registered_for_conference(user_id, conf_id):
            bot.send_message(message.chat.id, "Вы больше не участвуете в этой конференции")
            del user_active_chat[user_id]
            return
        
        user_info = get_user_info(user_id)
        conf = get_conference(conf_id)
        
        if user_info and conf:
            save_message(conf_id, user_id, user_info[0], message.text)
            
            participants = get_conference_participants(conf_id)
            sent = 0
            
            for p_id, p_name, p_email, p_role in participants:
                if p_id != user_id:
                    try:
                        bot.send_message(p_id, f"[{conf[1]}]\n\n{user_info[0]}:\n{message.text}")
                        sent += 1
                    except:
                        pass
            
            if sent > 0:
                bot.reply_to(message, f"Сообщение отправлено {sent} участникам")
            else:
                bot.reply_to(message, "Вы пока единственный участник этой конференции")

# ============ ЗАПУСК ============

if __name__ == '__main__':
    print("=" * 60)
    print("БОТ ЗАПУЩЕН")
    print("=" * 60)
    print("\nФункции:")
    print("   - PDF сертификаты")
    print("   - QR коды для входа")
    print("   - Роли участников (VIP, Спикер, Волонтер)")
    print("   - Рейтинг спикеров")
    print("   - Прикрепление материалов")
    print("=" * 60)
    
    try:
        bot.infinity_polling()
    except KeyboardInterrupt:
        print("\nБОТ ОСТАНОВЛЕН")
        conn.close()
    except Exception as e:
        print(f"\nОшибка: {e}")
        conn.close()