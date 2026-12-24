# все тексты бота. меняйте только то, что внутри кавычек.
# {id}, {status}, {n}, {name}, {} бот подставляет сам: не удаляйте их.

FREE = 4             # сколько бесплатных попыток
STICKER_START = "CAACAgIAAxkBAAIHDWss7dIqX5qlLfnLYf41I76NpKXOAAI9NwACuCCQSgkaeay6mr61PQQ"   # file_id стикера (пришлите стикер боту с админского аккаунта)
STICKER_TRIAL = "CAACAgIAAxkBAAIHDWss7dIqX5qlLfnLYf41I76NpKXOAAI9NwACuCCQSgkaeay6mr61PQQ"

# после /start: для оплаченного и для нового
START_PAID = """📢 привет, скидывай ссылку на видео"""
START_TRIAL = """привет, у тебя есть {n} видео, чтобы опробовать меня. кидай ссылку на видео. """

# кнопка информация
INFO_BUTTON = "ℹ️ информация"
INFO = """информация

/start - запустить
/cancel - отменить
/stat - статистика

твой id: {id}
статус : {status}"""

PAID = "оплачен ✍️"
TRIAL = "пробный, осталось {n}"
UNPAID = "не оплачен"

STAT = "📊 в этом месяце скачано ссылок: {n}"
MONTHLY = "📊 итоги месяца: скачано ссылок: {n}"

WAIT = "⏳ качаю..."
BUSY = "подожди, ещё качаю."
CHOOSE = "что скачать?"
CANCEL = "отменил."
UNKNOWN = "❌ такую ссылку не знаю."
ERROR = "❌ ошибка {}."
NAMES = {"youtube": "ютуба", "tiktok": "тиктока", "instagram": "инстаграма", "pinterest": "пинтереста", "x": "x"}
TOO_BIG = "❌ файл больше 50 мб, выбери качество пониже."
OVER = "⌛ пробные видео закончились.\nтвой id: <code>{id}</code>\nнапиши админу @t3mnov, чтобы оплатить."
ADDED = "✅ добавил {id} | {name}"
REMOVED = "убрал {id}."
USERS = "👥 пользователи:\n\n"
CLEANED = "🧹 вымел"
COOKIES = "🍪 куки обновил."
