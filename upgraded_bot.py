"""
at5VSj2NjcykuSatN8bm5gJEUaPxM9EG - Tomororw.io
"""

import telebot
from telebot import types
import requests
import json
import os
from datetime import datetime, timedelta
import random
import time

# Настройки (лучше вынести в переменные окружения)
TOKEN = os.getenv('8481503085:AAGwce5CnLPRAOj2cgtHJmv14v-V0xQNS9w', '8481503085:AAGwce5CnLPRAOj2cgtHJmv14v-V0xQNS9w')
WEATHER_API_KEY = os.getenv('f3332f6c655fdfc6bf6d8d67302c3cfe', 'f3332f6c655fdfc6bf6d8d67302c3cfe')
TOMORROW_API_KEY = os.getenv('at5VSj2NjcykuSatN8bm5gJEUaPxM9EG', 'at5VSj2NjcykuSatN8bm5gJEUaPxM9EG')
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


class TomorrowWeatherService:
    def __init__(self, api_key):
        self.api_key = api_key
        self.base_url = "https://api.tomorrow.io/v4"
        self.cache = {}
        self.cache_ttl = 3600  # Кэш на 1 час

    def _get_cached_forecast(self, city):
        """Получить данные из кэша"""
        cache_key = f"forecast_{city.lower()}"
        if cache_key in self.cache:
            data, timestamp = self.cache[cache_key]
            if time.time() - timestamp < self.cache_ttl:
                return data
        return None

    def _set_cached_forecast(self, city, data):
        """Сохранить данные в кэш"""
        cache_key = f"forecast_{city.lower()}"
        self.cache[cache_key] = (data, time.time())

    def get_location_coordinates(self, city):
        """Получить координаты города"""
        try:
            url = "https://nominatim.openstreetmap.org/search"
            params = {
                "q": city,
                "format": "json",
                "limit": 1,
                "accept-language": "ru"
            }
            headers = {
                "User-Agent": "WeatherTelegramBot/1.0"
            }

            response = requests.get(url, params=params, headers=headers, timeout=5)
            if response.status_code == 200 and response.json():
                location = response.json()[0]
                return {
                    "lat": float(location["lat"]),
                    "lon": float(location["lon"]),
                    "display_name": location.get("display_name", city)
                }
        except Exception as e:
            print(f"Geocoding error: {e}")

        return None

    def get_16day_forecast(self, city):
        """Получить прогноз на 16 дней через Tomorrow.io"""
        # Проверяем кэш
        cached = self._get_cached_forecast(city)
        if cached:
            print(f"Используем кэшированные данные для {city}")
            return cached

        # Получаем координаты
        location = self.get_location_coordinates(city)
        if not location:
            print(f"Не удалось найти координаты для {city}")
            return None

        # Формируем запрос к Tomorrow.io
        lat = location["lat"]
        lon = location["lon"]

        url = f"{self.base_url}/timelines"

        # Параметры запроса
        params = {
            "apikey": self.api_key,
            "location": f"{lat},{lon}",
            "fields": [
                "temperature", "temperatureApparent",
                "humidity", "windSpeed", "windDirection",
                "pressureSurfaceLevel", "precipitationProbability",
                "weatherCode", "cloudCover"
            ],
            "timesteps": ["1d"],
            "startTime": "now",
            "endTime": (datetime.utcnow() + timedelta(days=16)).isoformat() + "Z",
            "timezone": "auto",
            "units": "metric"
        }

        try:
            headers = {
                "Accept-Encoding": "gzip",
                "Content-Type": "application/json",
                "Accept": "application/json"
            }

            print(f"Запрос к Tomorrow.io для {city}...")
            response = requests.post(
                url,
                json=params,
                headers=headers,
                timeout=15
            )

            if response.status_code == 200:
                data = response.json()
                processed_data = self.process_tomorrow_response(data, location["display_name"])
                if processed_data:
                    self._set_cached_forecast(city, processed_data)
                return processed_data
            else:
                print(f"Tomorrow.io API Error {response.status_code}: {response.text}")
                # Возвращаем симуляцию при ошибке
                return self.get_simulated_16day_forecast(city)

        except Exception as e:
            print(f"Error fetching from Tomorrow.io: {e}")
            return self.get_simulated_16day_forecast(city)

    def process_tomorrow_response(self, data, location_name):
        """Обработка ответа от Tomorrow.io"""
        if "data" not in data or "timelines" not in data["data"]:
            return None

        timelines = data["data"]["timelines"]
        daily_timeline = None

        for timeline in timelines:
            if timeline.get("timestep") == "1d":
                daily_timeline = timeline
                break

        if not daily_timeline or "intervals" not in daily_timeline:
            return None

        # Извлекаем название города и страны
        city_parts = location_name.split(',')
        city = city_parts[0].strip() if city_parts else location_name
        country = city_parts[-1].strip() if len(city_parts) > 1 else "Unknown"

        forecast_list = []

        for interval in daily_timeline["intervals"][:16]:  # Берем 16 дней
            values = interval["values"]
            weather_code = values.get("weatherCode", 1000)

            # Температурные значения
            temp_day = values.get("temperature", 20)
            temp_night = temp_day - random.uniform(5, 10)  # Ночью холоднее

            forecast_list.append({
                "dt": int(datetime.fromisoformat(
                    interval["startTime"].replace("Z", "+00:00")
                ).timestamp()),
                "temp": {
                    "day": round(temp_day, 1),
                    "min": round(temp_night, 1),
                    "max": round(temp_day + random.uniform(0, 3), 1),
                    "night": round(temp_night, 1),
                    "eve": round(temp_day - random.uniform(2, 4), 1),
                    "morn": round(temp_day - random.uniform(1, 3), 1)
                },
                "pressure": round(values.get("pressureSurfaceLevel", 1013), 1),
                "humidity": values.get("humidity", 50),
                "weather": [{
                    "main": self.get_weather_main(weather_code),
                    "description": self.get_weather_description_ru(weather_code),
                    "icon": self.get_weather_icon(weather_code)
                }],
                "speed": round(values.get("windSpeed", 0), 1),
                "deg": values.get("windDirection", 0),
                "clouds": values.get("cloudCover", 0),
                "pop": values.get("precipitationProbability", 0)  # Вероятность осадков %
            })

        return {
            "city": {
                "name": city,
                "country": country
            },
            "list": forecast_list,
            "cnt": len(forecast_list),
            "source": "Tomorrow.io"
        }

    def get_simulated_16day_forecast(self, city):
        """Симуляция прогноза на 16 дней (запасной вариант)"""
        location = self.get_location_coordinates(city)
        if not location:
            return None

        city_parts = location["display_name"].split(',')
        city_name = city_parts[0].strip() if city_parts else city
        country = city_parts[-1].strip() if len(city_parts) > 1 else "Unknown"

        # Базовые температуры для разных городов
        base_temps = {
            'москва': random.uniform(-5, 5),
            'moscow': random.uniform(-5, 5),
            'лондон': random.uniform(5, 15),
            'london': random.uniform(5, 15),
            'париж': random.uniform(8, 18),
            'paris': random.uniform(8, 18),
            'берлин': random.uniform(3, 13),
            'berlin': random.uniform(3, 13),
            'нью-йорк': random.uniform(10, 20),
            'new york': random.uniform(10, 20),
        }

        base_temp = base_temps.get(city.lower(), random.uniform(10, 25))

        forecast_list = []
        today = datetime.now()

        for day in range(16):
            forecast_date = today + timedelta(days=day)

            # Температурные колебания
            daily_variation = random.uniform(-3, 3)
            day_temp = round(base_temp + daily_variation + (day * 0.1), 1)
            night_temp = round(day_temp - random.uniform(4, 8), 1)

            # Погодные условия
            weather_types = [
                {'main': 'Clear', 'description': 'ясно', 'icon': '01d'},
                {'main': 'Clouds', 'description': 'облачно', 'icon': '03d'},
                {'main': 'Rain', 'description': 'небольшой дождь', 'icon': '10d'},
                {'main': 'Rain', 'description': 'дождь', 'icon': '09d'},
                {'main': 'Snow', 'description': 'снег', 'icon': '13d'},
            ]
            weather = random.choice(weather_types)

            forecast_list.append({
                'dt': int(forecast_date.timestamp()),
                'temp': {
                    'day': day_temp,
                    'min': night_temp,
                    'max': day_temp + random.uniform(0, 2),
                    'night': night_temp,
                    'eve': day_temp - random.uniform(1, 3),
                    'morn': day_temp - random.uniform(2, 4)
                },
                'pressure': random.randint(980, 1030),
                'humidity': random.randint(40, 90),
                'weather': [weather],
                'speed': round(random.uniform(1, 8), 1),
                'deg': random.randint(0, 360),
                'clouds': random.randint(0, 100),
                'pop': random.randint(0, 30)  # Вероятность осадков
            })

        return {
            'city': {
                'name': city_name,
                'country': country
            },
            'list': forecast_list,
            'cnt': 16,
            'source': 'simulation'
        }

    def get_weather_main(self, weather_code):
        """Определение основной категории погоды"""
        if weather_code in [1000, 1100]:
            return "Clear"
        elif weather_code in [1001, 1101, 1102]:
            return "Clouds"
        elif weather_code in [2000, 2100]:
            return "Fog"
        elif weather_code in [4000, 4001, 4200, 4201]:
            return "Rain"
        elif weather_code in [5000, 5001, 5100, 5101]:
            return "Snow"
        elif weather_code in [6000, 6001, 6200, 6201, 7000, 7101]:
            return "Snow"
        elif weather_code == 8000:
            return "Thunderstorm"
        else:
            return "Clear"

    def get_weather_description_ru(self, weather_code):
        """Конвертация кода погоды в русское описание"""
        weather_descriptions = {
            1000: "ясно",
            1100: "в основном ясно",
            1101: "переменная облачность",
            1102: "в основном облачно",
            1001: "облачно",
            2000: "туман",
            2100: "легкий туман",
            4000: "морось",
            4001: "дождь",
            4200: "легкий дождь",
            4201: "сильный дождь",
            5000: "снег",
            5001: "снежные заряды",
            5100: "легкий снег",
            5101: "сильный снег",
            6000: "ледяная морось",
            6001: "ледяной дождь",
            6200: "легкий ледяной дождь",
            6201: "сильный ледяной дождь",
            7000: "ледяная крупа",
            7101: "сильная ледяная крупа",
            8000: "гроза"
        }
        return weather_descriptions.get(weather_code, "ясно").capitalize()

    def get_weather_icon(self, weather_code):
        """Конвертация в иконки OpenWeather формата"""
        icon_map = {
            1000: '01d', 1100: '01d', 1101: '02d',
            1001: '04d', 1102: '03d', 2000: '50d',
            2100: '50d', 4000: '09d', 4001: '10d',
            4200: '10d', 4201: '09d', 5000: '13d',
            5001: '13d', 5100: '13d', 5101: '13d',
            6000: '13d', 6001: '13d', 6200: '13d',
            6201: '13d', 7000: '13d', 7101: '13d',
            8000: '11d'
        }
        return icon_map.get(weather_code, '01d')


# Создаем экземпляр сервиса Tomorrow.io
tomorrow_service = TomorrowWeatherService(TOMORROW_API_KEY)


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
                           "Например: <i>Москва</i>, <i>Лондон</i>, <i>Токио</i>",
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
                           "Например: <i>Москва</i>, <i>Париж</i>, <i>Токио</i>",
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