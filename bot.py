import os, json, asyncio, logging
from telegram import Update, InlineKeyboardButton as Btn, InlineKeyboardMarkup as Markup
from telegram.constants import ChatMemberStatus as S
from telegram.ext import (Application, CommandHandler, CallbackQueryHandler,
                          MessageHandler, filters, ContextTypes)

logging.basicConfig(level=logging.INFO)

# ===== সেটিংস =====
TOKEN = os.getenv("BOT_TOKEN", "এখানে_বট_টোকেন")        # @BotFather থেকে পাওয়া
OWNER_ID = int(os.getenv("OWNER_ID", "123456789"))       # আপনার Telegram ID
TAG = "➤𝒯𝐻™"                                              # নামে থাকতে হবে
DB_FILE = "data.json"

# ===== ডাটা সংরক্ষণ (JSON, সম্পূর্ণ ফ্রি) =====
def load():
    if os.path.exists(DB_FILE):
        with open(DB_FILE, encoding="utf-8") as f:
            return json.load(f)
    return {"admins": [OWNER_ID], "channels": [], "users": [], "verified": [], "map": {}}

def save():
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(D, f, ensure_ascii=False)

D = load()
if OWNER_ID not in D["admins"]:
    D["admins"].append(OWNER_ID)

def is_admin(uid): return uid in D["admins"]

# ===== ভেরিফিকেশন =====
async def missing_channels(bot, uid):
    miss = []
    for ch in D["channels"]:
        try:
            m = await bot.get_chat_member(ch, uid)
            if m.status not in (S.MEMBER, S.ADMINISTRATOR, S.OWNER):
                miss.append(ch)
        except Exception as e:
            logging.warning("চ্যানেল চেক ব্যর্থ %s: %s (বট কি চ্যানেলের অ্যাডমিন?)", ch, e)
    return miss

async def run_verification(update: Update, context: ContextTypes.DEFAULT_TYPE, via_button=False):
    user = update.effective_user
    msg = update.effective_message
    problems, buttons = [], []

    if TAG not in user.full_name:
        problems.append(f"❗ আপনার নামের সাথে <code>{TAG}</code> যোগ করুন।\n"
                        f"বর্তমান নাম: <b>{user.full_name}</b>")

    miss = await missing_channels(context.bot, user.id)
    if miss:
        problems.append("❗ নিচের চ্যানেলগুলোতে জয়েন করুন:")
        for ch in miss:
            buttons.append([Btn(f"📢 {ch}", url=f"https://t.me/{ch.lstrip('@')}")])

    if problems:
        buttons.append([Btn("✅ ভেরিফাই করুন", callback_data="verify")])
        text = "🔐 <b>ভেরিফিকেশন প্রয়োজন</b>\n\n" + "\n\n".join(problems)
        if via_button:
            await update.callback_query.answer("এখনও শর্ত পূরণ হয়নি!", show_alert=True)
            try:
                await msg.edit_text(text, parse_mode="HTML", reply_markup=Markup(buttons))
            except Exception:
                pass
        else:
            await msg.reply_text(text, parse_mode="HTML", reply_markup=Markup(buttons))
        return

    if user.id not in D["verified"]:
        D["verified"].append(user.id)
        save()
    text = (f"🎉 <b>স্বাগতম, {user.first_name}!</b>\n\n"
            "ভেরিফিকেশন সম্পন্ন হয়েছে। এখন যা লিখবেন সরাসরি অ্যাডমিনের কাছে যাবে।")
    if via_button:
        await update.callback_query.answer()
        await msg.edit_text(text, parse_mode="HTML")
    else:
        await msg.reply_text(text, parse_mode="HTML")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid not in D["users"]:
        D["users"].append(uid)
        save()
    if is_admin(uid):
        await update.message.reply_text("👑 অ্যাডমিন হিসেবে স্বাগতম! প্যানেল খুলতে /admin দিন।")
        return
    await run_verification(update, context)

# ===== অ্যাডমিন প্যানেল =====
def panel_markup():
    return Markup([
        [Btn("📢 ভেরিফিকেশন চ্যানেল ম্যানেজ", callback_data="ch_menu")],
        [Btn("📡 Broadcast", callback_data="bc")],
        [Btn("➕ নতুন অ্যাডমিন যোগ", callback_data="addadm")],
        [Btn("👥 পরিসংখ্যান", callback_data="stats")],
    ])

async def admin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    context.user_data.pop("state", None)
    await update.message.reply_text("🛠 <b>অ্যাডমিন প্যানেল</b>", parse_mode="HTML",
                                    reply_markup=panel_markup())

def channel_menu():
    rows = [[Btn(f"❌ {c}", callback_data=f"delch:{i}")] for i, c in enumerate(D["channels"])]
    rows.append([Btn("➕ চ্যানেল যোগ", callback_data="addch")])
    rows.append([Btn("🔙 ব্যাক", callback_data="back")])
    return Markup(rows)

async def callbacks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    uid = q.from_user.id
    data = q.data

    if data == "verify":
        await run_verification(update, context, via_button=True)
        return

    if not is_admin(uid):
        await q.answer("অনুমতি নেই", show_alert=True)
        return
    await q.answer()

    if data == "back":
        context.user_data.pop("state", None)
        await q.message.edit_text("🛠 <b>অ্যাডমিন প্যানেল</b>", parse_mode="HTML",
                                  reply_markup=panel_markup())
    elif data == "ch_menu":
        txt = "📢 <b>ভেরিফিকেশন চ্যানেল</b>\n(ডিলিট করতে ❌ চাপুন)\n\n"
        txt += "\n".join(D["channels"]) if D["channels"] else "কোনো চ্যানেল নেই।"
        await q.message.edit_text(txt, parse_mode="HTML", reply_markup=channel_menu())
    elif data == "addch":
        context.user_data["state"] = "addch"
        await q.message.reply_text("চ্যানেলের ইউজারনেম পাঠান (যেমন: @mychannel)\n"
                                   "⚠️ বটকে আগে ঐ চ্যানেলের অ্যাডমিন বানাতে হবে।")
    elif data.startswith("delch:"):
        i = int(data.split(":")[1])
        if i < len(D["channels"]):
            D["channels"].pop(i)
            save()
        await q.message.edit_text("📢 চ্যানেল মুছে ফেলা হয়েছে।", reply_markup=channel_menu())
    elif data == "bc":
        context.user_data["state"] = "bc"
        await q.message.reply_text("📡 যে মেসেজ (টেক্সট/ছবি/ভিডিও) সবাইকে পাঠাতে চান সেটি এখন পাঠান।\nবাতিল: /admin")
    elif data == "addadm":
        context.user_data["state"] = "addadm"
        await q.message.reply_text("নতুন অ্যাডমিনের Telegram User ID (সংখ্যা) পাঠান।\n"
                                   "(সে যেন বটে অন্তত একবার /start দিয়ে থাকে)")
    elif data == "stats":
        await q.message.reply_text(
            f"👥 মোট ইউজার: {len(D['users'])}\n✅ ভেরিফাইড: {len(D['verified'])}\n"
            f"👑 অ্যাডমিন: {len(D['admins'])}\n📢 চ্যানেল: {len(D['channels'])}")

# ===== মেসেজ হ্যান্ডলার =====
async def handle_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    state = context.user_data.pop("state", None)

    if state == "addch":
        ch = (msg.text or "").strip()
        if not ch.startswith("@"):
            ch = "@" + ch
        try:
            await context.bot.get_chat(ch)
        except Exception:
            await msg.reply_text("❌ চ্যানেল পাওয়া যায়নি। ইউজারনেম ঠিক আছে কি দেখুন।")
            return
        if ch not in D["channels"]:
            D["channels"].append(ch)
            save()
        await msg.reply_text(f"✅ {ch} যোগ হয়েছে।")
        return

    if state == "addadm":
        try:
            new_id = int((msg.text or "").strip())
        except ValueError:
            await msg.reply_text("❌ শুধু সংখ্যার আইডি দিন।")
            return
        if new_id not in D["admins"]:
            D["admins"].append(new_id)
            save()
        await msg.reply_text(f"✅ {new_id} এখন অ্যাডমিন।")
        try:
            await context.bot.send_message(new_id, "👑 আপনাকে অ্যাডমিন বানানো হয়েছে। /admin দিন।")
        except Exception:
            pass
        return

    if state == "bc":
        ok = fail = 0
        status = await msg.reply_text("⏳ পাঠানো হচ্ছে...")
        for u in list(D["users"]):
            try:
                await context.bot.copy_message(u, msg.chat_id, msg.message_id)
                ok += 1
            except Exception:
                fail += 1
            await asyncio.sleep(0.05)
        await status.edit_text(f"📡 Broadcast শেষ\n✅ সফল: {ok}\n❌ ব্যর্থ: {fail}")
        return

    # ইউজারের মেসেজে রিপ্লাই
    if msg.reply_to_message:
        key = f"{msg.chat_id}:{msg.reply_to_message.message_id}"
        target = D["map"].get(key)
        if target:
            try:
                await context.bot.copy_message(target, msg.chat_id, msg.message_id)
                await msg.reply_text("✅ রিপ্লাই পাঠানো হয়েছে।")
            except Exception:
                await msg.reply_text("❌ পাঠানো যায়নি (ইউজার বট ব্লক করেছে?)")
            return
    await msg.reply_text("ℹ️ ইউজারকে উত্তর দিতে তার মেসেজে Reply করুন। প্যানেল: /admin")

async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message
    user = update.effective_user
    if is_admin(user.id):
        await handle_admin(update, context)
        return

    if user.id not in D["users"]:
        D["users"].append(user.id)
        save()
    if user.id not in D["verified"]:
        await msg.reply_text("🔐 আগে /start দিয়ে ভেরিফিকেশন সম্পন্ন করুন।")
        return

    username = f"@{user.username}" if user.username else "নেই"
    info = (f"📩 <b>নতুন মেসেজ</b>\n👤 {user.full_name}\n"
            f"🔗 {username}\n🆔 <code>{user.id}</code>\n\n↩️ উত্তর দিতে Reply করুন")
    for a in D["admins"]:
        try:
            copied = await context.bot.copy_message(a, msg.chat_id, msg.message_id)
            note = await context.bot.send_message(a, info, parse_mode="HTML",
                                                  reply_to_message_id=copied.message_id)
            D["map"][f"{a}:{copied.message_id}"] = user.id
            D["map"][f"{a}:{note.message_id}"] = user.id
        except Exception as e:
            logging.warning("অ্যাডমিন %s কে পাঠানো যায়নি: %s", a, e)
    save()
    await msg.reply_text("✅ আপনার মেসেজ অ্যাডমিনের কাছে পাঠানো হয়েছে।")

def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start, filters.ChatType.PRIVATE))
    app.add_handler(CommandHandler("admin", admin_cmd, filters.ChatType.PRIVATE))
    app.add_handler(CallbackQueryHandler(callbacks))
    app.add_handler(MessageHandler(filters.ChatType.PRIVATE & ~filters.COMMAND, on_message))
    app.run_polling()

if __name__ == "__main__":
    main()
