import telebot
from telebot import types
import requests
import json
import os
from datetime import datetime, timedelta

# Настройки (лучше вынести в переменные окружения)
TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', 'YOUR_TELEGRAM_BOT_TOKEN')
WEATHER_API_KEY = os.getenv('WEATHER_API_KEY', 'YOUR_OPENWEATHER_API_KEY')

bot = telebot.TeleBot(TOKEN)


# Класс для работы с погодой
class WeatherService:
    def __init__(self, api_key):
        self.api_key = api_key
        self.base_url = "https://api.openweathermap.org/data/2.5"

    def get_current_weather(self, city):
        """Получить текущую погоду"""
        url = f"{self.base_url}/weather"
        params = {
            'q': city,
            'appid': self.api_key,
            'units': 'metric',
            'lang': 'ru'
        }

        try:
            response = requests.get(url, params=params)
            if response.status_code == 200:
                return response.json()
            else:
                return None
        except:
            return None

    def get_5day_forecast(self, city):
        """Получить прогноз на 5 дней"""
        url = f"{self.base_url}/forecast"
        params = {
            'q': city,
            'appid': self.api_key,
            'units': 'metric',
            'lang': 'ru'
        }

        try:
            response = requests.get(url, params=params)
            if response.status_code == 200:
                return response.json()
            else:
                return None
        except:
            return None


# Создаем экземпляр сервиса погоды
weather_service = WeatherService(WEATHER_API_KEY)


def format_current_weather(data):
    """Форматирование данных о текущей погоде"""
    city = data['name']
    country = data['sys']['country']
    temp = data['main']['temp']
    feels_like = data['main']['feels_like']
    humidity = data['main']['humidity']
    pressure = data['main']['pressure']
    wind_speed = data['wind']['speed']
    description = data['weather'][0]['description'].capitalize()
    icon = data['weather'][0]['icon']

    # Эмодзи для разных условий погоды
    weather_emojis = {
        '01': '☀️',  # ясно
        '02': '⛅',  # малооблачно
        '03': '☁️',  # облачно
        '04': '☁️',  # пасмурно
        '09': '🌧️',  # ливень
        '10': '🌦️',  # дождь
        '11': '⛈️',  # гроза
        '13': '❄️',  # снег
        '50': '🌫️'  # туман
    }

    emoji = weather_emojis.get(icon[:2], '🌈')

    message = (
        f"{emoji} <b>Погода в {city}, {country}</b>\n\n"
        f"🌡️ <b>Температура:</b> {temp}°C\n"
        f"🤔 <b>Ощущается как:</b> {feels_like}°C\n"
        f"💧 <b>Влажность:</b> {humidity}%\n"
        f"📊 <b>Давление:</b> {pressure} гПа\n"
        f"💨 <b>Ветер:</b> {wind_speed} м/с\n"
        f"📝 <b>Описание:</b> {description}\n"
    )

    return message


def format_forecast(data):
    """Форматирование прогноза на 5 дней"""
    city = data['city']['name']
    country = data['city']['country']

    # Группируем прогноз по дням (берем прогноз на 12:00 каждого дня)
    daily_forecasts = {}

    for forecast in data['list']:
        date = forecast['dt_txt'].split()[0]  # получаем дату
        time = forecast['dt_txt'].split()[1]  # получаем время

        # Берем прогноз на 12:00 дня
        if time == "12:00:00":
            daily_forecasts[date] = forecast

    message = f"<b>📅 Прогноз погоды в {city}, {country} на 5 дней:</b>\n\n"

    for date_str, forecast in daily_forecasts.items():
        date = datetime.strptime(date_str, '%Y-%m-%d')
        day_name = get_day_name(date.weekday())

        temp = forecast['main']['temp']
        description = forecast['weather'][0]['description'].capitalize()
        humidity = forecast['main']['humidity']

        message += (
            f"<b>{day_name} ({date_str})</b>\n"
            f"🌡️ {temp}°C, {description}\n"
            f"💧 Влажность: {humidity}%\n\n"
        )

    return message


def get_day_name(weekday):
    """Получить название дня недели на русском"""
    days = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']
    return days[weekday]


# Обработчики команд
@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    btn_current = types.KeyboardButton('🌤️ Текущая погода')
    btn_forecast = types.KeyboardButton('📅 Прогноз на 5 дней')
    markup.add(btn_current, btn_forecast)

    welcome_text = (
        "👋 <b>Добро пожаловать в WeatherBot!</b>\n\n"
        "Я помогу вам узнать погоду в любом городе мира.\n\n"
        "<b>Доступные команды:</b>\n"
        "🌤️ <b>Текущая погода</b> - погода прямо сейчас\n"
        "📅 <b>Прогноз на 5 дней</b> - прогноз на ближайшие дни\n\n"
        "<b>Как использовать:</b>\n"
        "1. Нажмите кнопку ниже\n"
        "2. Введите название города\n"
        "3. Получите актуальную информацию о погоде!\n\n"
        "Пример: <i>Москва</i> или <i>London</i>"
    )

    bot.send_message(message.chat.id, welcome_text,
                     reply_markup=markup, parse_mode='HTML')


@bot.message_handler(func=lambda message: message.text == '🌤️ Текущая погода')
def ask_city_current(message):
    msg = bot.send_message(message.chat.id,
                           "🌍 <b>Введите название города:</b>\n\n"
                           "Например: <i>Moscow</i>, <i>London</i>, <i>New York</i>",
                           parse_mode='HTML')
    bot.register_next_step_handler(msg, process_current_weather)


def process_current_weather(message):
    city = message.text.strip()

    if not city:
        bot.send_message(message.chat.id, "⚠️ Пожалуйста, введите название города.")
        return

    bot.send_message(message.chat.id, "⏳ Загружаю данные о погоде...")

    weather_data = weather_service.get_current_weather(city)

    if weather_data:
        formatted_weather = format_current_weather(weather_data)
        bot.send_message(message.chat.id, formatted_weather, parse_mode='HTML')
    else:
        bot.send_message(message.chat.id,
                         "❌ <b>Город не найден!</b>\n\n"
                         "Пожалуйста, проверьте:\n"
                         "• Правильность написания\n"
                         "• Попробуйте ввести название на английском\n"
                         "• Укажите страну через запятую (например: London,UK)",
                         parse_mode='HTML')


@bot.message_handler(func=lambda message: message.text == '📅 Прогноз на 5 дней')
def ask_city_forecast(message):
    msg = bot.send_message(message.chat.id,
                           "🌍 <b>Введите название города для прогноза:</b>\n\n"
                           "Например: <i>Москва</i>, <i>Париж</i>, <i>Tokyo</i>",
                           parse_mode='HTML')
    bot.register_next_step_handler(msg, process_forecast)


def process_forecast(message):
    city = message.text.strip()

    if not city:
        bot.send_message(message.chat.id, "⚠️ Пожалуйста, введите название города.")
        return

    bot.send_message(message.chat.id, "⏳ Загружаю прогноз погоды...")

    forecast_data = weather_service.get_5day_forecast(city)

    if forecast_data:
        formatted_forecast = format_forecast(forecast_data)
        bot.send_message(message.chat.id, formatted_forecast, parse_mode='HTML')
    else:
        bot.send_message(message.chat.id,
                         "❌ <b>Город не найден!</b>\n\n"
                         "Пожалуйста, проверьте:\n"
                         "• Правильность написания\n"
                         "• Попробуйте ввести название на английском\n"
                         "• Укажите страну через запятую",
                         parse_mode='HTML')


@bot.message_handler(commands=['current'])
def current_weather_command(message):
    try:
        city = message.text.split(' ', 1)[1]
        process_current_weather(message)
    except IndexError:
        msg = bot.send_message(message.chat.id,
                               "🌍 <b>Введите название города после команды:</b>\n"
                               "Например: <code>/current Москва</code>",
                               parse_mode='HTML')


@bot.message_handler(commands=['forecast'])
def forecast_command(message):
    try:
        city = message.text.split(' ', 1)[1]
        process_forecast(message)
    except IndexError:
        msg = bot.send_message(message.chat.id,
                               "🌍 <b>Введите название города после команды:</b>\n"
                               "Например: <code>/forecast Москва</code>",
                               parse_mode='HTML')


@bot.message_handler(func=lambda message: True)
def handle_other_messages(message):
    if message.text.startswith('/'):
        bot.send_message(message.chat.id,
                         "❌ <b>Неизвестная команда</b>\n\n"
                         "Используйте кнопки меню или команды:\n"
                         "/start - начать работу\n"
                         "/current - текущая погода\n"
                         "/forecast - прогноз на 5 дней",
                         parse_mode='HTML')
    else:
        bot.send_message(message.chat.id,
                         "🤔 <b>Я не понял ваш запрос</b>\n\n"
                         "Используйте кнопки ниже для получения информации о погоде "
                         "или введите команду /start",
                         parse_mode='HTML')


# Запуск бота
if __name__ == '__main__':
    print("Бот запущен...")
    bot.polling(none_stop=True)
