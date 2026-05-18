import schedule
import time
import telebot
from database import ConferenceDB

TOKEN = "ВАШ_ТОКЕН_СЮДА"
bot = telebot.TeleBot(TOKEN)
db = ConferenceDB()

def send_notification():
    """Отправка массового уведомления"""
    users = db.get_all_users()
    
    message = """
🔔 *ВАЖНОЕ УВЕДОМЛЕНИЕ*

Конференция IT-2026 начинается завтра в 10:00!

Пожалуйста, проверьте своё расписание через команду /program

Если у вас возникли вопросы, используйте команду /help
    """
    
    for user in users:
        try:
            bot.send_message(user[0], message, parse_mode='Markdown')
            print(f"Уведомление отправлено пользователю {user[0]}")
        except Exception as e:
            print(f"Ошибка отправки {user[0]}: {e}")

# Запланировать отправку
schedule.every().day.at("18:00").do(send_notification)

print("🔄 Планировщик уведомлений запущен")

while True:
    schedule.run_pending()
    time.sleep(60)