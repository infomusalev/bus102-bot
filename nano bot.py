import telebot
from telebot.types import ReplyKeyboardMarkup, KeyboardButton
import requests
from bs4 import BeautifulSoup
import re
import json
import threading
import time
import logging

TOKEN = "8556778844:AAFCO3JZ_wSQqIWFkmMcU6LfYQbLnlOVZ5w"

bot = telebot.TeleBot(TOKEN)

subscribers = set()

# Клавиатура
markup = ReplyKeyboardMarkup(resize_keyboard=True, row_width=3)
buttons = [
    "Автобус 1", "Автобус 2", "Автобус 3", "Автобус 4",
    "Автобус 5", "Автобус 6", "Все автобусы",
    "Подписаться на оповещения", "Отписаться от оповещений"
]
markup.add(*[KeyboardButton(btn) for btn in buttons])

def get_buses_data():
    """Парсим realtime данные с busti.me (как в 2GIS)"""
    url = "https://en.busti.me/perm/bus-102/"
    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        
        buses = []
        for script in soup.find_all('script'):
            if script.string and 'vehicles' in script.string:
                # Ищем JSON с vehicles
                match = re.search(r'vehicles:\s*(\[.*?\]),', script.string, re.DOTALL)
                if match:
                    vehicles = json.loads(match.group(1))
                    for v in vehicles:
                        if v.get('route') == '102' or v.get('route_name') == '102':
                            buses.append({
                                "board": v.get('board_number', 'Неизвестен'),
                                "lat": v.get('lat'),
                                "lon": v.get('lon'),
                                "speed": v.get('speed', 0)
                            })
        buses.sort(key=lambda x: x["board"] or "")
        return buses
    except Exception as e:
        logging.error(f"Ошибка получения данных с busti.me: {e}")
        return []

def send_bus_info(chat_id, bus_index=None):
    buses = get_buses_data()
    if not buses:
        bot.send_message(chat_id, "🚍 Сейчас на маршруте 102 нет автобусов (возможно, ночь или выходной).\nИли данные временно недоступны — попробуйте позже!")
        return
    
    if bus_index is not None and bus_index < len(buses):
        bus = buses[bus_index]
        text = f"<b>Автобус {bus_index + 1}</b>\nБортовой: {bus['board']}\nСкорость: {bus['speed']} км/ч"
        bot.send_location(chat_id, bus["lat"], bus["lon"])
        bot.send_message(chat_id, text, parse_mode="HTML")
    else:
        bot.send_message(chat_id, f"🚍 На маршруте 102 сейчас <b>{len(buses)}</b> автобус(ов):", parse_mode="HTML")
        for i, bus in enumerate(buses):
            text = f"<b>Автобус {i + 1}</b>\nБортовой: {bus['board']}\nСкорость: {bus['speed']} км/ч"
            bot.send_location(chat_id, bus["lat"], bus["lon"])
            bot.send_message(chat_id, text, parse_mode="HTML")
            time.sleep(0.5)  # Лимиты Telegram

@bot.message_handler(commands=['start'])
def start(message):
    bot.send_message(
        message.chat.id,
        "Привет! 👋\nТеперь я отслеживаю автобусы 102 в Перми в реальном времени (как в 2GIS).\nНажми кнопку для координат!",
        reply_markup=markup,
        parse_mode="HTML"
    )

@bot.message_handler(func=lambda m: m.text and m.text.startswith("Автобус "))
def single_bus(message):
    try:
        index = int(message.text.split()[1]) - 1
        send_bus_info(message.chat.id, index)
    except:
        bot.send_message(message.chat.id, "❌ Выберите кнопку из меню!")

@bot.message_handler(func=lambda m: m.text == "Все автобусы")
def all_buses(message):
    send_bus_info(message.chat.id)

@bot.message_handler(func=lambda m: m.text == "Подписаться на оповещения")
def subscribe(message):
    subscribers.add(message.chat.id)
    bot.send_message(message.chat.id, "✅ Подписка включена! Обновления каждые 2 минуты.")

@bot.message_handler(func=lambda m: m.text == "Отписаться от оповещений")
def unsubscribe(message):
    subscribers.discard(message.chat.id)
    bot.send_message(message.chat.id, "❌ Подписка отключена.")

def notifications_thread():
    while True:
        buses = get_buses_data()
        summary = f"🚍 Обновление маршрута 102 ({len(buses)} автобусов на линии):\n\n" if buses else "🚍 На маршруте 102 сейчас нет автобусов."
        if buses:
            for i, bus in enumerate(buses):
                summary += f"{i+1}. Бортовой {bus['board']} — {bus['speed']} км/ч\n"
        
        for chat_id in list(subscribers):
            try:
                bot.send_message(chat_id, summary, parse_mode="HTML")
            except:
                subscribers.discard(chat_id)
        time.sleep(120)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    threading.Thread(target=notifications_thread, daemon=True).start()
    print("Бот запущен с обновлённым источником данных!")
    bot.infinity_polling()