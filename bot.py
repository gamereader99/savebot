import asyncio, json, logging, os, re, shutil, signal, sqlite3, sys, tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandObject
from aiogram.types import (CallbackQuery, FSInputFile, InlineKeyboardButton as IB,
                           InlineKeyboardMarkup, KeyboardButton, Message, ReplyKeyboardMarkup)
import texts as T

BASE = Path(__file__).parent
TMP, CACHE = BASE / "tmp", BASE / "cache"
ADMIN = int(os.environ["ADMIN_ID"])
LIMIT = 50 * 1024 * 1024
SITES = {"tiktok.com": "tiktok", "youtube.com": "youtube", "youtu.be": "youtube",
         "instagram.com": "instagram", "pinterest.com": "pinterest", "pin.it": "pinterest",
         "x.com": "x", "twitter.com": "x"}

db = sqlite3.connect(BASE / "users.db", isolation_level=None)
db.execute("create table if not exists users(id integer primary key, name text default '',"
           "note text default '', paid integer default 0, used integer default 0)")
db.execute("create table if not exists downloads(uid integer, ts text)")
db.execute("create table if not exists meta(key text primary key, value text)")
MSK = timezone(timedelta(hours=3))
dp = Dispatcher()
tasks, pending = {}, {}
KB = ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=T.INFO_BUTTON)]], resize_keyboard=True)

def user(uid):
    db.execute("insert or ignore into users(id) values(?)", (uid,))
    return db.execute("select paid, used from users where id=?", (uid,)).fetchone()

def unlimited(uid):
    return uid == ADMIN or bool(user(uid)[0])

def allowed(uid):
    return unlimited(uid) or user(uid)[1] < T.FREE

def month_count(uid, month):
    return db.execute("select count(*) from downloads where uid=? and ts like ?",
                      (uid, month + "%")).fetchone()[0]

def status(uid):
    if unlimited(uid):
        return T.PAID
    left = T.FREE - user(uid)[1]
    return T.TRIAL.format(n=left) if left > 0 else T.UNPAID

async def monthly(bot):
    # 1-го числа после 12:00 мск рассылает итоги прошлого месяца
    while True:
        cur = (datetime.now(MSK) - timedelta(hours=12)).strftime("%Y-%m")
        row = db.execute("select value from meta where key='month'").fetchone()
        if not row:
            db.execute("insert into meta values('month', ?)", (cur,))
        elif row[0] < cur:
            db.execute("update meta set value=? where key='month'", (cur,))
            ids = db.execute("select distinct uid from downloads where ts like ?", (row[0] + "%",)).fetchall()
            for (uid,) in ids:
                try:
                    await bot.send_message(uid, T.MONTHLY.format(n=month_count(uid, row[0])))
                except Exception:
                    logging.warning("monthly report not sent to %s", uid)
                await asyncio.sleep(0.1)
        await asyncio.sleep(3600)

async def run(*cmd):
    p = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE, start_new_session=True)
    try:
        out, err = await asyncio.wait_for(p.communicate(), 600)
    except BaseException:
        if p.returncode is None:
            os.killpg(p.pid, signal.SIGKILL)
        raise
    if p.returncode:
        raise RuntimeError(err.decode(errors="ignore")[-1500:])
    return out

def ytdlp(*args):
    cmd = [sys.executable, "-m", "yt_dlp", "--no-playlist", "--no-warnings", "--cache-dir", str(CACHE)]
    if (BASE / "cookies.txt").exists():
        cmd += ["--cookies", str(BASE / "cookies.txt")]
    return run(*cmd, *args)

async def job(m, uid, site, work):
    if uid in tasks:
        return await m.answer(T.BUSY)
    tasks[uid] = asyncio.current_task()
    try:
        await work()
    except asyncio.CancelledError:
        pass
    except Exception:
        logging.exception("download failed")
        await m.answer(T.ERROR.format(T.NAMES[site]))
    finally:
        tasks.pop(uid, None)

async def download(m, uid, site, url, quality=None):
    await m.answer(T.WAIT)
    with tempfile.TemporaryDirectory(dir=TMP) as d:
        args = ["-I", "1", "--max-filesize", "500M", "-o", f"{d}/{site}_%(id)s.%(ext)s"]
        if quality == "mp3":
            args += ["-x", "--audio-format", "mp3"]
        else:
            res = f"res:{quality}," if quality else ""
            args += ["-f", "bv*+ba/b", "-S", res + "vcodec:h264,acodec:m4a", "--merge-output-format", "mp4"]
        await ytdlp(*args, url)
        file = max(Path(d).iterdir(), key=lambda f: f.stat().st_size)
        if file.stat().st_size > LIMIT:
            return await m.answer(T.TOO_BIG if site == "youtube" else T.ERROR.format("размера"))
        if quality == "mp3":
            await m.answer_audio(FSInputFile(file), request_timeout=300)
        else:
            await m.answer_video(FSInputFile(file), supports_streaming=True, request_timeout=300)
        db.execute("insert into downloads values(?, ?)", (uid, datetime.now(MSK).isoformat()))
        if not unlimited(uid):
            db.execute("update users set used=used+1 where id=?", (uid,))
        if not quality:
            mp3 = file.with_suffix(".mp3")
            try:
                await run("ffmpeg", "-y", "-i", str(file), "-vn", "-q:a", "2", str(mp3))
                await m.answer_audio(FSInputFile(mp3), request_timeout=300)
            except RuntimeError:
                logging.info("no audio track")

@dp.message(Command("start"))
async def start(m: Message):
    uid = m.from_user.id
    if unlimited(uid):
        await m.answer(T.START_PAID, reply_markup=KB)
        sticker = T.STICKER_START
    elif allowed(uid):
        await m.answer(T.START_TRIAL.format(n=T.FREE - user(uid)[1]), reply_markup=KB)
        sticker = T.STICKER_TRIAL
    else:
        return await m.answer(T.OVER.format(id=uid), parse_mode="HTML")
    if sticker:
        await m.answer_sticker(sticker)

@dp.message(Command("cancel"))
async def cancel(m: Message):
    pending.pop(m.from_user.id, None)
    if t := tasks.get(m.from_user.id):
        t.cancel()
    await m.answer(T.CANCEL)

@dp.message(F.text == T.INFO_BUTTON)
async def info(m: Message):
    uid = m.from_user.id
    await m.answer(T.INFO.format(id=uid, status=status(uid)), reply_markup=KB)

@dp.message(Command("stat"))
async def stat(m: Message):
    await m.answer(T.STAT.format(n=month_count(m.from_user.id, datetime.now(MSK).strftime("%Y-%m"))))

admin = F.from_user.id == ADMIN

@dp.message(Command("add"), admin)
async def add(m: Message, command: CommandObject):
    a = (command.args or "").split(maxsplit=2)
    if not a or not a[0].isdigit():
        return await m.answer("/add id @ник до когда")
    name, note = (a + ["", ""])[1:3]
    user(int(a[0]))
    db.execute("update users set paid=1, name=?, note=? where id=?", (name, note, int(a[0])))
    await m.answer(T.ADDED.format(id=a[0], name=name))

@dp.message(Command("del"), admin)
async def delete(m: Message, command: CommandObject):
    if not (command.args or "").isdigit():
        return await m.answer("/del id")
    db.execute("update users set paid=0 where id=?", (int(command.args),))
    await m.answer(T.REMOVED.format(id=command.args))

@dp.message(Command("users"), admin)
async def users(m: Message):
    rows = db.execute("select id, name, note from users where paid=1").fetchall()
    lines = [" | ".join(x for x in (f"id: {i}", n, note) if x) for i, n, note in rows]
    text = T.USERS + ("\n".join(lines) or "пока пусто")
    for k in range(0, len(text), 4000):
        await m.answer(text[k:k + 4000])

@dp.message(Command("clean"), admin)
async def clean(m: Message):
    shutil.rmtree(CACHE, ignore_errors=True)
    if not tasks:
        shutil.rmtree(TMP, ignore_errors=True)
        TMP.mkdir(exist_ok=True)
    await m.answer(T.CLEANED)

@dp.message(F.sticker, admin)
async def sticker_id(m: Message):
    await m.answer(m.sticker.file_id)

@dp.message(F.document, admin)
async def cookies(m: Message, bot: Bot):
    if not (m.document.file_name or "").endswith(".txt"):
        return
    path = BASE / "cookies.txt"
    data = (await bot.download(m.document)).read()
    path.write_bytes(path.read_bytes() + b"\n" + data if path.exists() else data)
    path.chmod(0o600)
    await m.delete()
    await m.answer(T.COOKIES)

@dp.message(F.text)
async def link(m: Message):
    uid = m.from_user.id
    found = re.search(r"https?://\S+", m.text)
    host = (urlparse(found[0]).hostname or "") if found else ""
    site = next((s for d, s in SITES.items() if host == d or host.endswith("." + d)), None)
    if not site:
        return await m.answer(T.UNKNOWN)
    if not allowed(uid):
        return await m.answer(T.OVER.format(id=uid), parse_mode="HTML")
    url = found[0]
    if site != "youtube":
        return await job(m, uid, site, lambda: download(m, uid, site, url))

    async def choose():
        data = json.loads(await ytdlp("-J", url))
        res = [min(f["width"], f["height"]) for f in data.get("formats", [])
               if f.get("width") and f.get("height")]
        row = [IB(text="mp3", callback_data="q:mp3")]
        row += [IB(text=str(q), callback_data=f"q:{q}") for q in (360, 720, 1080) if max(res, default=0) >= q]
        pending[uid] = url
        await m.answer(T.CHOOSE, reply_markup=InlineKeyboardMarkup(inline_keyboard=[row]))
    await job(m, uid, site, choose)

@dp.callback_query(F.data.startswith("q:"))
async def picked(c: CallbackQuery):
    await c.answer()
    uid = c.from_user.id
    url = pending.get(uid)
    if not url:
        return
    if not allowed(uid):
        return await c.message.answer(T.OVER.format(id=uid), parse_mode="HTML")
    await job(c.message, uid, "youtube", lambda: download(c.message, uid, "youtube", url, c.data[2:]))

async def main():
    logging.basicConfig(level=logging.INFO)
    shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir()
    bot = Bot(os.environ["BOT_TOKEN"])
    report = asyncio.create_task(monthly(bot))
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
