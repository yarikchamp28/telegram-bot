import asyncio
import os
import random
from datetime import datetime, time, timedelta
from telegram import Update, ChatPermissions
from telegram.constants import ParseMode
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters
import aiohttp

# --- Отримання токенів з середовища ---
BOT_TOKEN = os.getenv("8176009265:AAHcmtQegR706jzd_4QrsWUQab9RZB2ygak")
OWM_API_KEY = os.getenv("38fedf5ad0d7ae2cb57be9a7c1281ca0")

# --- Координати Києва ---
KYIV_LAT = 50.45466
KYIV_LON = 30.5238

# --- Розклад ---
SCHEDULE = [
    ("1 пара", time(8, 30), time(10, 5)),
    ("2 пара", time(10, 25), time(12, 0)),
    ("3 пара", time(12, 20), time(13, 55)),
    ("4 пара", time(14, 15), time(15, 50)),
    ("5 пара", time(16, 10), time(17, 45)),
]

# --- Фрази ---
THREATS = [
    "Іди проспися — пар вже нема 😴",
    "Пари закінчилися, і пам'ятайте: Цибань красень 😎",
    "Робіть дз на завтра, а то відправитеся в підпростір 🚀",
    "Будете тикати на бота — натягну вам кон'юнкцію через імплікацію 🤯",
    "Хулі тикаєм в неробочий час",
    "Я вас не чую",
    "Що там зараз дітям в рот дають",
    "Свадьба хлопчика квадробєра і дівчинки хобіхорсєра"
]

# --- Змінні ---
last_called = {}
last_mama_response = None
seen_users = {}

# --- Час до пар ---
def get_time_left():
    now_dt = datetime.now()
    now = now_dt.time()

    for i, (name, start, end) in enumerate(SCHEDULE):
        if start <= now <= end:
            remaining = datetime.combine(now_dt.date(), end) - now_dt
            minutes = int(remaining.total_seconds() // 60)
            return f"До кінця {name} залишилось {minutes} хв ⏳"
        if now < start:
            remaining = datetime.combine(now_dt.date(), start) - now_dt
            minutes = int(remaining.total_seconds() // 60)
            prev = SCHEDULE[i - 1][0] if i > 0 else None
            if prev:
                return f"Перерва після {prev}! До {name} залишилось {minutes} хв"
            else:
                return f"До 1 пари залишилось: {minutes} хв"

    threat = random.choice(THREATS)
    return f"{threat}\nПар на сьогодні вже немає 🎉"

# --- Мут ---
async def silent_mute(update, context, seconds: int):
    await context.bot.restrict_chat_member(
        chat_id=update.message.chat.id,
        user_id=update.message.from_user.id,
        permissions=ChatPermissions(can_send_messages=False),
        until_date=datetime.utcnow() + timedelta(seconds=seconds)
    )

# --- Захист від спаму ---
async def check_rate_limit(update, context, command_name):
    user_id = update.message.from_user.id
    now = datetime.now()
    if user_id in last_called:
        last_command, last_time = last_called[user_id]
        if last_command == command_name and (now - last_time).total_seconds() < 60:
            await silent_mute(update, context, 60)
            return False
    last_called[user_id] = (command_name, now)
    return True

# --- Команди ---
async def time_left(update, context):
    if not await check_rate_limit(update, context, "time_left"):
        return
    await update.message.reply_text(get_time_left())

async def mama(update, context):
    global last_mama_response
    if not await check_rate_limit(update, context, "mama"):
        return
    responses = [
        "Боже храни мать нашу, дай здоров'я Лєрі 🙏",
        "Мама сказала — всі на пару!",
        "Не злите маму, а то буде залікова відплата 😤",
        "Мама — легенда. Ми просто статисти у її серіалі 🎬",
        "Мама бачить усе. Навіть у чаті без звуку 👀"
    ]
    choice = random.choice([r for r in responses if r != last_mama_response])
    last_mama_response = choice
    await update.message.reply_text(choice)

async def mamapidor(update, context):
    if not await check_rate_limit(update, context, "mamapidor"):
        return
    await update.message.reply_text("Сам ти підр, мама легенда 😏")

async def tsybanpidor(update, context):
    if not await check_rate_limit(update, context, "tsybanpidor"):
        return
    await update.message.reply_text("Тільки факти, тільки так")

async def schedule(update, context):
    if not await check_rate_limit(update, context, "schedule"):
        return
    text = "📚 Розклад дзвінків:\n\n"
    for name, start, end in SCHEDULE:
        text += f"{name}: {start.strftime('%H:%M')} - {end.strftime('%H:%M')}\n"
    await update.message.reply_text(text)

async def dota(update, context):
    if not await check_rate_limit(update, context, "dota"):
        return
    number = random.randint(1, 5)
    file_path = f"dota{number}.jpg"
    if os.path.exists(file_path):
        with open(file_path, "rb") as photo:
            await update.message.reply_photo(photo)
    else:
        await update.message.reply_text("😢 Не знайшов жодної картинки з дотки!")

async def genius_mute(update, context):
    until = datetime.utcnow() + timedelta(minutes=10)
    await context.bot.restrict_chat_member(
        update.message.chat.id,
        update.message.from_user.id,
        ChatPermissions(can_send_messages=False),
        until
    )
    await update.message.reply_text("Геній")

async def starostapidr(update, context):
    until = datetime.utcnow() + timedelta(minutes=90)
    await context.bot.restrict_chat_member(
        update.message.chat.id,
        update.message.from_user.id,
        ChatPermissions(can_send_messages=False),
        until
    )
    await update.message.reply_text("Оце лишнє було")

async def geoguessr(update, context):
    if not await check_rate_limit(update, context, "geoguessr"):
        return
    await update.message.reply_text("Який нахуй гєагєсер, лаби дєлай чмоня")

# --- Погода ---
async def get_weather_kyiv():
    url = (
        f"https://api.openweathermap.org/data/2.5/weather?"
        f"lat={KYIV_LAT}&lon={KYIV_LON}&units=metric&lang=uk&appid={OWM_API_KEY}"
    )
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as resp:
            if resp.status != 200:
                return None
            return await resp.json()

async def weather_command(update, context):
    if not await check_rate_limit(update, context, "weather"):
        return
    weather = await get_weather_kyiv()
    if not weather:
        await update.message.reply_text("Не вдалося отримати погоду 😢")
        return
    temp = weather["main"]["temp"]
    desc = weather["weather"][0]["description"].capitalize()
    await update.message.reply_text(
        f"🌦 Погода в Києві зараз:\nТемпература: {temp:.1f} °C\n{desc}"
    )

# --- Збір користувачів для /call ---
async def track_users(update, context):
    if not update.message or update.message.from_user.is_bot:
        return
    chat_id = update.message.chat.id
    user = update.message.from_user
    seen_users.setdefault(chat_id, {})[user.id] = user.full_name

# --- /call для адмінів ---
async def call_command(update, context):
    if not await check_rate_limit(update, context, "call"):
        return
    chat_id = update.message.chat.id
    caller_id = update.message.from_user.id

    member = await context.bot.get_chat_member(chat_id, caller_id)
    if member.status not in ("administrator", "creator"):
        await update.message.reply_text("❌ Команду /call можуть використовувати лише адміни.")
        return

    chat_users = seen_users.get(chat_id, {})
    if not chat_users:
        await update.message.reply_text("Ще немає користувачів, які писали після запуску бота.")
        return

    mentions = [f'<a href="tg://user?id={uid}">{name}</a>' for uid, name in chat_users.items()]
    text_prefix = " ".join(context.args) if context.args else "📢 Увага всім!"

    for i in range(0, len(mentions), 5):
        chunk = " ".join(mentions[i:i + 5])
        await update.message.reply_text(f"{text_prefix}\n{chunk}", parse_mode=ParseMode.HTML)
        await asyncio.sleep(0.3)

# --- Меню ---
async def main_menu(update, context):
    await update.message.reply_text(
        "📌 Команди:\n"
        "/time_left\n/schedule\n/mama\n/mamapidor\n/tsybanpidor\n"
        "/starostapidr\n/dota\n/mute\n/weather\n/call\n/main"
    )

# --- Запуск ---
if __name__ == "__main__":
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("time_left", time_left))
    app.add_handler(CommandHandler("mama", mama))
    app.add_handler(CommandHandler("mamapidor", mamapidor))
    app.add_handler(CommandHandler("tsybanpidor", tsybanpidor))
    app.add_handler(CommandHandler("geoguessr", geoguessr))
    app.add_handler(CommandHandler("schedule", schedule))
    app.add_handler(CommandHandler("dota", dota))
    app.add_handler(CommandHandler("mute", genius_mute))
    app.add_handler(CommandHandler("starostapidr", starostapidr))
    app.add_handler(CommandHandler("weather", weather_command))
    app.add_handler(CommandHandler("main", main_menu))
    app.add_handler(CommandHandler("call", call_command))
    app.add_handler(MessageHandler(filters.ALL & ~filters.COMMAND, track_users))

    print("✅ Бот запущений і працює...")
    app.run_polling()
