
import os
import sqlite3
import shutil
from pathlib import Path
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    ContextTypes, filters
)

TOKEN = os.getenv("BOT_TOKEN")
DB_PATH = Path(os.getenv("DATABASE_PATH", "data/botfighter.db"))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
MAX_LEVEL = 10000

def connect():
    con = sqlite3.connect(DB_PATH, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    return con

def backup():
    if DB_PATH.exists():
        with connect() as source:
            with sqlite3.connect(str(DB_PATH) + ".bak") as target:
                source.backup(target)

def setup():
    with connect() as db:
        db.execute("""
        CREATE TABLE IF NOT EXISTS players (
            chat_id INTEGER,
            user_id INTEGER,
            name TEXT,
            kills INTEGER DEFAULT 0,
            level INTEGER DEFAULT 1,
            points INTEGER DEFAULT 0,
            coins INTEGER DEFAULT 100,
            power INTEGER DEFAULT 1,
            vitality INTEGER DEFAULT 0,
            dodge INTEGER DEFAULT 0,
            speed INTEGER DEFAULT 0,
            hp INTEGER DEFAULT 100,
            weapon TEXT DEFAULT 'مشت',
            armor TEXT DEFAULT 'لباس معمولی',
            potions INTEGER DEFAULT 1,
            defending INTEGER DEFAULT 0,
            PRIMARY KEY(chat_id, user_id)
        )
        """)

def player(chat_id, user_id, name):
    with connect() as db:
        db.execute("""
        INSERT OR IGNORE INTO players(chat_id,user_id,name)
        VALUES(?,?,?)
        """, (chat_id, user_id, name))
        db.execute("UPDATE players SET name=? WHERE chat_id=? AND user_id=?",
                   (name, chat_id, user_id))
        return db.execute(
            "SELECT * FROM players WHERE chat_id=? AND user_id=?",
            (chat_id, user_id)
        ).fetchone()

def save(chat_id, user_id, field, value):
    allowed = {"kills", "level", "points", "coins", "power",
               "vitality", "dodge", "speed", "hp", "weapon",
               "armor", "potions", "defending"}
    if field not in allowed:
        return
    with connect() as db:
        db.execute(
            f"UPDATE players SET {field}=? WHERE chat_id=? AND user_id=?",
            (value, chat_id, user_id)
        )
    backup()

def max_hp(p):
    return 100 + p["vitality"] * 20

WEAPONS = {
    "کاتانا": (300, 15),
    "تیغه افسانه‌ای": (1000, 35)
}
ARMORS = {
    "زره جنگی": (300, 5),
    "زره افسانه‌ای": (1000, 15)
}

def mention(p):
    return p["name"]

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    p = player(update.effective_chat.id, update.effective_user.id,
               update.effective_user.full_name)
    await update.message.reply_text(
        f"⚔️ به BOTFIGHTER خوش آمدی، {p['name']}!\n"
        "برای شروع بنویس: راهنما"
    )

async def help_cmd(update, context):
    await update.message.reply_text(
        "📜 راهنمای BOTFIGHTER\n\n"
        "برای مبارزه، روی پیام بازیکن موردنظر Reply کن و بنویس:\n"
        "برش یا حمله\n\n"
        "دفاع — کاهش آسیب حمله بعدی\n"
        "بازسازی — مصرف معجون و بازیابی سلامتی\n"
        "پروفایل — مشخصات بازیکن\n"
        "سلامتی — نمایش سلامتی\n"
        "ارتقا — نمایش ویژگی‌ها\n"
        "ارتقای قدرت / ارتقای سلامتی\n"
        "ارتقای مهارت جاخالی / ارتقای شتاب\n"
        "فروشگاه — دیدن فروشگاه\n"
        "خرید کاتانا / خرید تیغه افسانه‌ای\n"
        "خرید زره جنگی / خرید زره افسانه‌ای\n"
        "خرید معجون"
    )

async def profile(update, context):
    u = update.effective_user
    p = player(update.effective_chat.id, u.id, u.full_name)
    await update.message.reply_text(
        f"👤 پروفایل {p['name']}\n"
        f"⭐ سطح: {p['level']}/{MAX_LEVEL}\n"
        f"☠️ کیل: {p['kills']}\n"
        f"❤️ سلامتی: {p['hp']}/{max_hp(p)}\n"
        f"💪 قدرت: {p['power']}\n"
        f"🛡 سلامتی ارتقایافته: {p['vitality']}\n"
        f"💨 مهارت جاخالی: {p['dodge']}\n"
        f"⚡ شتاب: {p['speed']}\n"
        f"🪙 سکه: {p['coins']}\n"
        f"🔪 سلاح: {p['weapon']}\n"
        f"🛡 زره: {p['armor']}\n"
        f"🧪 معجون: {p['potions']}\n"
        f"✨ امتیاز ارتقا: {p['points']}"
    )

async def health(update, context):
    p = player(update.effective_chat.id, update.effective_user.id,
               update.effective_user.full_name)
    await update.message.reply_text(
        f"❤️ سلامتی: {p['hp']}/{max_hp(p)}"
    )

async def upgrades(update, context):
    p = player(update.effective_chat.id, update.effective_user.id,
               update.effective_user.full_name)
    await update.message.reply_text(
        f"✨ امتیاز ارتقا: {p['points']}\n"
        "برای خرج کردن امتیاز بنویس:\n"
        "ارتقای قدرت\nارتقای سلامتی\n"
        "ارتقای مهارت جاخالی\nارتقای شتاب"
    )

async def upgrade(update, context):
    choices = {
        "ارتقای قدرت": "power",
        "ارتقای سلامتی": "vitality",
        "ارتقای مهارت جاخالی": "dodge",
        "ارتقای شتاب": "speed"
    }
    text = update.message.text.strip()
    if text not in choices:
        return
    u = update.effective_user
    p = player(update.effective_chat.id, u.id, u.full_name)
    if p["points"] < 1:
        await update.message.reply_text("❌ امتیاز ارتقا نداری.")
        return
    field = choices[text]
    save(update.effective_chat.id, u.id, "points", p["points"] - 1)
    save(update.effective_chat.id, u.id, field, p[field] + 1)
    p = player(update.effective_chat.id, u.id, u.full_name)
    if field == "vitality":
        save(update.effective_chat.id, u.id, "hp", max_hp(p))
    await update.message.reply_text("✅ ویژگی با موفقیت ارتقا یافت!")

async def shop(update, context):
    await update.message.reply_text(
        "🏪 فروشگاه BOTFIGHTER\n\n"
        "🔪 کاتانا: 300 سکه\n"
        "⚔️ تیغه افسانه‌ای: 1000 سکه\n"
        "🛡 زره جنگی: 300 سکه\n"
        "🛡 زره افسانه‌ای: 1000 سکه\n"
        "🧪 معجون: 100 سکه\n\n"
        "برای خرید بنویس: خرید + نام وسیله"
    )

async def buy(update, context):
    text = update.message.text.strip()
    u = update.effective_user
    cid = update.effective_chat.id
    p = player(cid, u.id, u.full_name)

    if text == "خرید معجون":
        cost, field, value = 100, "potions", p["potions"] + 1
    elif text in ("خرید کاتانا", "خرید تیغه افسانه‌ای"):
        item = text.replace("خرید ", "")
        cost = WEAPONS[item][0]
        field, value = "weapon", item
    elif text in ("خرید زره جنگی", "خرید زره افسانه‌ای"):
        item = text.replace("خرید ", "")
        cost = ARMORS[item][0]
        field, value = "armor", item
    else:
        return

    if p["coins"] < cost:
        await update.message.reply_text("❌ سکه کافی نداری.")
        return
    save(cid, u.id, "coins", p["coins"] - cost)
    if field == "potions":
        save(cid, u.id, field, value)
    else:
        save(cid, u.id, field, value)
    await update.message.reply_text(f"✅ خرید {value} انجام شد!")

async def defend(update, context):
    u = update.effective_user
    p = player(update.effective_chat.id, u.id, u.full_name)
    save(update.effective_chat.id, u.id, "defending", 1)
    await update.message.reply_text("🛡 دفاع فعال شد؛ آسیب حمله بعدی کمتر می‌شود.")

async def heal(update, context):
    u = update.effective_user
    cid = update.effective_chat.id
    p = player(cid, u.id, u.full_name)
    if p["potions"] < 1:
        await update.message.reply_text("❌ معجون نداری. از فروشگاه بخر.")
        return
    if p["hp"] >= max_hp(p):
        await update.message.reply_text("❤️ سلامتی‌ات کامل است.")
        return
    save(cid, u.id, "potions", p["potions"] - 1)
    save(cid, u.id, "hp", max_hp(p))
    await update.message.reply_text("🧪 بازسازی انجام شد! سلامتی کامل شد.")

async def attack(update, context):
    msg = update.message
    if not msg.reply_to_message or not msg.reply_to_message.from_user:
        await msg.reply_text("برای برش، روی پیام بازیکن موردنظر Reply کن.")
        return

    attacker = update.effective_user
    target = msg.reply_to_message.from_user
    cid = update.effective_chat.id
    if attacker.id == target.id or target.is_bot:
        await msg.reply_text("❌ نمی‌توانی به خودت یا ربات حمله کنی.")
        return

    a = player(cid, attacker.id, attacker.full_name)
    e = player(cid, target.id, target.full_name)

    if a["hp"] <= 0:
        await msg.reply_text("❌ سلامتی تو تمام شده؛ از بازسازی استفاده کن.")
        return
    if e["hp"] <= 0:
        await msg.reply_text("این بازیکن فعلاً شکست خورده است.")
        return

    weapon_bonus = WEAPONS.get(a["weapon"], (0, 0))[1]
    armor_reduction = ARMORS.get(e["armor"], (0, 0))[1]
    damage = 15 + a["power"] * 2 + weapon_bonus

    if e["defending"]:
        damage = damage // 2
        save(cid, target.id, "defending", 0)

    damage = max(1, damage - armor_reduction - e["speed"])
    dodge_chance = min(45, e["dodge"] * 3)
    import random
    if random.randint(1, 100) <= dodge_chance:
        await msg.reply_text(f"💨 {e['name']} از حمله جاخالی داد!")
        return

    new_hp = max(0, e["hp"] - damage)
    save(cid, target.id, "hp", new_hp)

    if new_hp == 0:
        kills = a["kills"] + 1
        save(cid, attacker.id, "kills", kills)
        save(cid, attacker.id, "coins", a["coins"] + 50)
        result = f"\n☠️ {a['name']} برنده شد و ۵۰ سکه گرفت!"
        if kills % 3 == 0 and a["level"] < MAX_LEVEL:
            save(cid, attacker.id, "level", a["level"] + 1)
            save(cid, attacker.id, "points", a["points"] + 1)
            result += "\n⭐ یک سطح و یک امتیاز ارتقا گرفتی!"
        save(cid, target.id, "hp", max_hp(e))
        result += "\n❤️ سلامتی بازیکن شکست‌خورده بازیابی شد."
    else:
        result = ""

    await msg.reply_text(
        f"⚔️ {a['name']} به {e['name']} برش زد!\n"
        f"💥 آسیب: {damage}\n"
        f"❤️ سلامتی باقی‌مانده: {new_hp}/{max_hp(e)}{result}"
    )

async def unknown(update, context):
    text = update.message.text.strip()
    if text in ("پروفایل", "کیف پول"):
        await profile(update, context)
    elif text == "سلامتی":
        await health(update, context)
    elif text == "ارتقا":
        await upgrades(update, context)
    elif text.startswith("ارتقای "):
        await upgrade(update, context)
    elif text == "فروشگاه":
        await shop(update, context)
    elif text.startswith("خرید "):
        await buy(update, context)
    elif text == "دفاع":
        await defend(update, context)
    elif text == "بازسازی":
        await heal(update, context)
    elif text in ("برش", "حمله"):
        await attack(update, context)
    elif text == "راهنما":
        await help_cmd(update, context)

def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN is not set in server environment.")
    setup()
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND, unknown
    ))
    print("BOTFIGHTER is running!")
    app.run_polling()

if __name__ == "__main__":
    main()
