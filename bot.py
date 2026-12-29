import asyncio
import json
import os
import random
import re
import string
import time
from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command
from aiogram.types import (
    Message, InlineKeyboardMarkup, InlineKeyboardButton,
    CallbackQuery, InlineQuery, InlineQueryResultArticle,
    InputTextMessageContent
)
from aiogram.fsm.storage.memory import MemoryStorage

# ============ НАСТРОЙКИ ============
BOT_TOKEN = "9136990851:AAHPvpsWlmPLcUi2auS941agpXk4z5U3qCw"
BOT_USERNAME = "nftooooretnfft_bot"
ADMIN_IDS = [9015454780, 7426733823]
ACCESS_PRICE = 500

REMIND_10 = 600
REMIND_5 = 300
REMIND_1 = 60

DATA_FILE = "users_db.json"
OFFERS_FILE = "offers_db.json"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())
router = Router()
dp.include_router(router)

# ============ БАЗЫ ============
users_db = {}
offers_db = {}
watchers = {}

def fix_gift_info(gi):
    if not isinstance(gi, dict):
        return {"name": "?", "id": "?", "full": "?", "link": "https://t.me/nft", "type": "?"}
    name = gi.get("name", "?")
    gid = gi.get("id", "?")
    if "full" not in gi:
        gi["full"] = name + " #" + str(gid)
    if "link" not in gi or not gi["link"]:
        camel = re.sub(r"\s+", "", name)
        gi["link"] = "https://t.me/nft/" + camel + "-" + str(gid)
    if "type" not in gi:
        gi["type"] = re.sub(r"\s+", "", name)
    return gi

def load_data():
    global users_db, offers_db, watchers
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                users_db = d.get("users", {})
                watchers = d.get("watchers", {})
        except Exception as e:
            print("load users err:", e)
    if os.path.exists(OFFERS_FILE):
        try:
            with open(OFFERS_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                for code in loaded:
                    loaded[code]["gift_info"] = fix_gift_info(loaded[code].get("gift_info", {}))
                offers_db.update(loaded)
                print("Загружено офферов:", len(loaded))
        except Exception as e:
            print("load offers err:", e)

def save_users():
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump({"users": users_db, "watchers": watchers}, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("save users err:", e)

def save_offers():
    try:
        with open(OFFERS_FILE, "w", encoding="utf-8") as f:
            json.dump(offers_db, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("save offers err:", e)

# ============ УТИЛИТЫ ============
def is_admin(uid):
    return uid in ADMIN_IDS

def is_paid(uid):
    if is_admin(uid):
        return True
    u = users_db.get(uid, {})
    return u.get("paid", False)

def ensure_user(uid, name="Пользователь"):
    if uid not in users_db:
        users_db[uid] = {
            "name": name,
            "paid": False,
            "admin": False,
            "rep": 0,
            "deals_done": 0,
            "deals_bad": 0,
            "blocked": False
        }

def get_rep(uid):
    return users_db.get(uid, {}).get("rep", 0)

def get_deals(uid):
    u = users_db.get(uid, {})
    return u.get("deals_done", 0), u.get("deals_bad", 0)

def status_text(uid):
    if is_admin(uid):
        return "⭐ Админ"
    if users_db.get(uid, {}).get("paid"):
        return "✅ Оплачен"
    return "⛔ Не оплачен"

def gen_code(n=6):
    chars = string.ascii_lowercase + string.digits
    return "".join(random.choices(chars, k=n))

def split_camel(s):
    return re.sub(r"(?<!^)(?=[A-Z])", " ", s).strip()

def parse_link(link):
    m = re.search(r"t\.me/nft/([A-Za-z]+)-(\d+)", link)
    if not m:
        return None
    name = split_camel(m.group(1))
    gid = m.group(2)
    full = name + " #" + gid
    real_link = "https://t.me/nft/" + m.group(1) + "-" + gid
    return {"name": name, "id": gid, "full": full, "link": real_link, "type": m.group(1)}

def fmt_price(amount, currency):
    sym = "⭐" if currency == "stars" else "💎"
    s = "{:,}".format(amount).replace(",", " ")
    return s + " " + sym

def time_left(ts):
    r = ts - time.time()
    if r <= 0:
        return "истёк"
    h = int(r // 3600)
    m = int((r % 3600) // 60)
    if h:
        return str(h) + "ч " + str(m) + "м"
    return str(m) + "м"

# ============ ТЕКСТЫ ============
def offer_text(offer):
    gi = offer.get("gift_info", {})
    seller = offer.get("seller_name", "продавца")
    txt = "🎯 <b>ОФФЕР</b>\n\n"
    txt += "Привет, я бот-гарант для покупки/продажи NFT-подарков. Через меня вы можете совершать сделку любой сложности. А самое главное — без различных рисков.\n\n"
    txt += "<b>" + offer["creator_name"] + "</b> готов(а) дать вам <b>" + fmt_price(offer["amount"], offer["currency"]) + "</b>\n"
    txt += "за <b>" + gi.get("full", "?") + "</b> у <b>" + seller + "</b>\n\n"
    txt += "⏰ Действует ещё <b>" + time_left(offer["expires_at"]) + "</b>\n\n"
    txt += "🎁 Telegram\n"
    txt += gi.get("full", "?")
    return txt

def accepted_text(offer):
    gi = offer.get("gift_info", {})
    sym = "⭐" if offer["currency"] == "stars" else "💎"
    full = gi.get("full", "?")
    txt = "🎁 <b>Коллекционный предмет:</b>\n"
    txt += "<b>" + full + "</b> сделка открыта!\n\n"
    txt += "• Передайте предмет получателю для зачисления. <b>" + str(offer["amount"]) + " " + sym + " звёзд.</b>\n\n"
    txt += "👇 Нажми «Передать подарок» — бот покажет, как передать.\n\n"
    txt += "После передачи нажми «Подтвердить передачу».\n\n"
    txt += "Далее вам на баланс будут зачислены звезды."
    return txt

def completed_text(offer):
    gi = offer.get("gift_info", {})
    sym = "⭐" if offer["currency"] == "stars" else "💎"
    txt = "✅ <b>СДЕЛКА ЗАВЕРШЕНА!</b>\n\n"
    txt += "🎁 <b>" + gi.get("full", "?") + "</b> передан\n"
    txt += "💰 <b>" + str(offer["amount"]) + " " + sym + "</b> зачислены\n\n"
    txt += "👤 Покупатель: " + offer["creator_name"] + "\n"
    txt += "👤 Продавец: " + str(offer["accepted_by"])
    return txt

# ============ КЛАВИАТУРЫ ============
def pay_kb():
    btn1 = InlineKeyboardButton(text="🎁 Подарок (" + str(ACCESS_PRICE) + " ⭐)", url="https://t.me/" + BOT_USERNAME)
    btn2 = InlineKeyboardButton(text="📋 Инструкция", callback_data="how_gift")
    btn3 = InlineKeyboardButton(text="✅ Я отправил", callback_data="check_pay")
    return InlineKeyboardMarkup(inline_keyboard=[[btn1], [btn2], [btn3]])

def offer_kb(offer):
    c = offer["code"]
    btn1 = InlineKeyboardButton(text="✅ Принять", callback_data="acc_" + c)
    btn2 = InlineKeyboardButton(text="❌ Отклонить", callback_data="dec_" + c)
    btn3 = InlineKeyboardButton(text="🎁 Показать подарок", url=offer["gift_info"]["link"])
    return InlineKeyboardMarkup(inline_keyboard=[[btn1, btn2], [btn3]])

def transfer_kb(offer):
    c = offer["code"]
    btn1 = InlineKeyboardButton(text="Передать подарок", callback_data="open_" + c)
    btn2 = InlineKeyboardButton(text="Подтвердить передачу", callback_data="conf_" + c)
    return InlineKeyboardMarkup(inline_keyboard=[[btn1], [btn2]])

def catalog_kb():
    b1 = InlineKeyboardButton(text="🔥 Активные", callback_data="cat_active")
    b2 = InlineKeyboardButton(text="⏳ Ожидают", callback_data="cat_pending")
    b3 = InlineKeyboardButton(text="📜 История", callback_data="cat_history")
    b4 = InlineKeyboardButton(text="◀️ Меню", callback_data="back_menu")
    return InlineKeyboardMarkup(inline_keyboard=[[b1, b2], [b3], [b4]])

def main_kb():
    b1 = InlineKeyboardButton(text="📦 Каталог", callback_data="catalog")
    b2 = InlineKeyboardButton(text="📊 Профиль", callback_data="profile")
    b3 = InlineKeyboardButton(text="📋 Мои офферы", callback_data="my_offers")
    b4 = InlineKeyboardButton(text="🔔 Подписки", callback_data="watch_list")
    b5 = InlineKeyboardButton(text="📖 Помощь", callback_data="help")
    return InlineKeyboardMarkup(inline_keyboard=[[b1, b2], [b3, b4], [b5]])

# ============ /start ============
@router.message(Command("start"))
async def cmd_start(m: Message):
    uid = m.from_user.id
    name = m.from_user.full_name or m.from_user.username or "Пользователь"
    ensure_user(uid, name)
    if not is_paid(uid):
        txt = "👋 <b>" + m.from_user.first_name + "!</b>\n\n"
        txt += "🤖 Бот для торговли NFT-подарками Telegram.\n\n"
        txt += "⛔ Доступ: <b>" + str(ACCESS_PRICE) + " ⭐</b>\n"
        txt += "Отправь боту подарок на " + str(ACCESS_PRICE) + "+ звёзд 👇"
        await m.answer(txt, parse_mode="HTML", reply_markup=pay_kb())
        return
    rep = get_rep(uid)
    dd, db = get_deals(uid)
    txt = "👋 <b>" + m.from_user.first_name + "!</b>\n\n"
    txt += "📊 Статус: <b>" + status_text(uid) + "</b>\n"
    txt += "⭐ Рейтинг: <b>" + str(rep) + "</b> | Сделок: <b>" + str(dd) + "✅ " + str(db) + "❌</b>\n\n"
    txt += "📋 Создать оффер:\n<code>h ссылка кол-во stars/gram ru/en ИМЯ ПРОДАВЦА</code>\n\n"
    txt += "Выбери действие 👇"
    await m.answer(txt, parse_mode="HTML", reply_markup=main_kb())

@router.message(Command("help"))
async def cmd_help(m: Message):
    txt = "📖 <b>КОМАНДЫ</b>\n\n"
    txt += "<code>h ссылка кол-во stars/gram ru/en ИМЯ ПРОДАВЦА</code> — создать оффер\n"
    txt += "<code>of КОД</code> — опубликовать в чат\n"
    txt += "<code>/catalog</code> · <code>/find Cupid</code> · <code>/myoffers</code>\n"
    txt += "<code>/cancel КОД</code> · <code>/history</code> · <code>/profile</code>\n"
    txt += "<code>/rep КОД</code> · <code>/watch Cupid</code> · <code>/status</code> · <code>/myid</code>"
    await m.answer(txt, parse_mode="HTML")

@router.callback_query(F.data == "help")
async def cb_help(cb: CallbackQuery):
    await cb.answer()
    if cb.message:
        await cmd_help(cb.message)

@router.message(Command("status"))
async def cmd_status(m: Message):
    uid = m.from_user.id
    rep = get_rep(uid)
    dd, db = get_deals(uid)
    txt = "📊 <b>Статус:</b> " + status_text(uid) + "\n⭐ Рейтинг: " + str(rep) + "\n📈 Сделки: " + str(dd) + "✅ " + str(db) + "❌"
    await m.answer(txt, parse_mode="HTML")

@router.message(Command("myid"))
async def cmd_myid(m: Message):
    await m.answer("🆔 ID: <code>" + str(m.from_user.id) + "</code>", parse_mode="HTML")

@router.message(Command("admin"))
async def cmd_admin(m: Message):
    if m.from_user.id not in ADMIN_IDS:
        await m.answer("❌ Только админ.")
        return
    p = m.text.split()
    if len(p) < 2:
        await m.answer("Формат: <code>/admin ID</code>", parse_mode="HTML")
        return
    try:
        t = int(p[1])
    except ValueError:
        await m.answer("❌ Неверный ID")
        return
    ensure_user(t)
    users_db[t]["admin"] = True
    save_users()
    await m.answer("✅ <code>" + str(t) + "</code> — админ", parse_mode="HTML")

@router.message(Command("block"))
async def cmd_block(m: Message):
    if m.from_user.id not in ADMIN_IDS:
        await m.answer("❌ Только админ.")
        return
    p = m.text.split()
    if len(p) < 2:
        await m.answer("Формат: <code>/block ID</code>", parse_mode="HTML")
        return
    try:
        t = int(p[1])
    except ValueError:
        await m.answer("❌ Неверный ID")
        return
    ensure_user(t)
    users_db[t]["blocked"] = True
    save_users()
    await m.answer("🚫 <code>" + str(t) + "</code> в чёрном списке", parse_mode="HTML")

# ============ СОЗДАНИЕ ОФФЕРА ============
@router.message(F.text.startswith("h "))
async def cmd_create(m: Message):
    uid = m.from_user.id
    if not is_paid(uid):
        await m.answer("⛔ Нужен доступ.", reply_markup=pay_kb())
        return
    if users_db.get(uid, {}).get("blocked"):
        await m.answer("🚫 Вы в чёрном списке.")
        return
    p = m.text.strip().split(maxsplit=5)
    if len(p) < 5:
        await m.answer("❌ <code>h ссылка кол-во stars/gram ru/en ИМЯ ПРОДАВЦА</code>", parse_mode="HTML")
        return
    try:
        link = p[1]
        amount = int(p[2])
        cur = p[3].lower()
        lang = p[4].lower()
    except Exception:
        await m.answer("❌ Ошибка парсинга.")
        return
    if cur not in ("stars", "gram") or lang not in ("ru", "en"):
        await m.answer("❌ Валюта: stars/gram, язык: ru/en")
        return
    seller = p[5] if len(p) > 5 else "продавца"
    gi = parse_link(link)
    if not gi:
        await m.answer("❌ Неверная ссылка.", parse_mode="HTML")
        return
    code = gen_code()
    offers_db[code] = {
        "code": code,
        "link": gi["link"],
        "amount": amount,
        "currency": cur,
        "lang": lang,
        "seller_name": seller,
        "gift_info": gi,
        "creator_id": uid,
        "creator_name": m.from_user.full_name or m.from_user.username or "Пользователь",
        "created_at": time.time(),
        "expires_at": time.time() + 86400,
        "status": "active",
        "transfer_deadline": None,
        "accepted_by": None,
        "accepted_by_id": None,
        "reminded": [],
        "chat_id": None,
        "msg_id": None,
        "last_tick": 0
    }
    save_offers()
    b1 = InlineKeyboardButton(text="📤 Отправить в чат", switch_inline_query="offer_" + code)
    b2 = InlineKeyboardButton(text="📋 Скопировать", callback_data="copy_" + code)
    b3 = InlineKeyboardButton(text="❌ Отменить", callback_data="cancel_" + code)
    kb = InlineKeyboardMarkup(inline_keyboard=[[b1], [b2], [b3]])
    txt = "✅ <b>Оффер создан!</b>\n\n🎁 <b>" + gi["full"] + "</b>\n"
    txt += "💰 <b>" + fmt_price(amount, cur) + "</b>\n⏰ 24 часа\n\n"
    txt += "⚠️ Не пересылай оффер — кнопки пропадут!\n"
    txt += "В чате с человеком напиши <code>@" + BOT_USERNAME + " offer_" + code + "</code>\n"
    txt += "или нажми «📤 Отправить в чат» 👇"
    await m.answer(txt, parse_mode="HTML", reply_markup=kb)
    for w in watchers.get(gi["type"], []):
        if w != uid and w in users_db:
            try:
                msg = "🔔 <b>Новый оффер!</b>\n🎁 " + gi["full"] + "\n"
                msg += "💰 " + fmt_price(amount, cur) + "\n👤 " + offers_db[code]["creator_name"] + "\n\n<code>of " + code + "</code>"
                await bot.send_message(w, msg, parse_mode="HTML")
            except Exception:
                pass

@router.message(F.text.startswith("of "))
async def cmd_publish(m: Message):
    if not is_paid(m.from_user.id):
        await m.answer("⛔ Нужен доступ.", reply_markup=pay_kb())
        return
    code = m.text.strip().split(maxsplit=1)[1]
    offer = offers_db.get(code)
    if not offer:
        await m.answer("❌ Оффер не найден.")
        return
    if offer["status"] != "active":
        await m.answer("❌ Оффер не активен.")
        return
    if time.time() > offer["expires_at"]:
        offer["status"] = "expired"
        save_offers()
        await m.answer("⏰ Оффер истёк.")
        return
    sent = await m.answer(offer_text(offer), parse_mode="HTML", reply_markup=offer_kb(offer))
    offer["chat_id"] = m.chat.id
    offer["msg_id"] = sent.message_id
    offer["last_tick"] = time.time()
    save_offers()

# ============ INLINE ============
@router.inline_query()
async def inline_h(q: InlineQuery):
    if not is_paid(q.from_user.id):
        await q.answer([], cache_time=1)
        return
    t = q.query.strip()
    if t.startswith("offer_"):
        code = t.split("_")[1]
        o = offers_db.get(code)
        if o and o["status"] == "active" and time.time() < o["expires_at"]:
            gi = fix_gift_info(o.get("gift_info", {}))
            title = gi["full"] + " — " + fmt_price(o["amount"], o["currency"])
            desc = "От: " + o["creator_name"] + " | ⭐" + str(get_rep(o["creator_id"]))
            imc = InputTextMessageContent(message_text=offer_text(o), parse_mode="HTML")
            result = InlineQueryResultArticle(id=code, title=title, description=desc, input_message_content=imc, reply_markup=offer_kb(o))
            await q.answer([result], cache_time=1)
            return
    my = [o for o in offers_db.values() if o["creator_id"] == q.from_user.id and o["status"] == "active"]
    if not my:
        await q.answer([], cache_time=1)
        return
    results = []
    for o in my:
        gi = fix_gift_info(o.get("gift_info", {}))
        title = gi["full"] + " — " + fmt_price(o["amount"], o["currency"])
        desc = "Код: " + o["code"] + " | ⏰ " + time_left(o["expires_at"])
        imc = InputTextMessageContent(message_text=offer_text(o), parse_mode="HTML")
        r = InlineQueryResultArticle(id=o["code"], title=title, description=desc, input_message_content=imc, reply_markup=offer_kb(o))
        results.append(r)
    await q.answer(results, cache_time=1)

# ============ ПРИНЯТЬ ============
@router.callback_query(F.data.startswith("acc_"))
async def cb_accept(cb: CallbackQuery):
    print("🔔 accept от", cb.from_user.id, cb.data)
    uid = cb.from_user.id
    code = cb.data[4:]
    o = offers_db.get(code)
    if not o or o["status"] != "active":
        await cb.answer("❌ Оффер уже обработан или недоступен", show_alert=True)
        return
    if uid == o["creator_id"]:
        await cb.answer("❌ Нельзя принять свой оффер", show_alert=True)
        return
    if time.time() > o["expires_at"]:
        o["status"] = "expired"
        save_offers()
        await cb.answer("⏰ Оффер истёк", show_alert=True)
        return
    o["status"] = "pending_transfer"
    o["accepted_by"] = cb.from_user.full_name or cb.from_user.username or "Пользователь"
    o["accepted_by_id"] = uid
    o["transfer_deadline"] = time.time() + 1800
    o["reminded"] = []
    save_offers()
    print("✅ принят оффер", code, "пользователем", uid)
    edited = False
    try:
        if cb.inline_message_id:
            await bot.edit_message_text(text=accepted_text(o), inline_message_id=cb.inline_message_id, parse_mode="HTML", reply_markup=transfer_kb(o))
            edited = True
    except Exception as e:
        print("edit inline err:", e)
    if not edited and cb.message:
        try:
            await cb.message.edit_text(accepted_text(o), parse_mode="HTML", reply_markup=transfer_kb(o))
        except Exception as e:
            print("edit msg err:", e)
    try:
        msg = "🔔 <b>Оффер принят!</b>\n🎁 " + o["gift_info"]["full"] + "\n"
        msg += "💰 " + fmt_price(o["amount"], o["currency"]) + "\n👤 " + o["accepted_by"] + "\n⏰ Ждём передачу 30 мин."
        await bot.send_message(o["creator_id"], msg, parse_mode="HTML")
    except Exception as e:
        print("notify creator err:", e)
    try:
        await cb.answer("⚠️ Звёзды внесены в систему Telegram. Передайте NFT в течение 30 минут, иначе оффер будет отменён.", show_alert=True)
    except Exception:
        pass

# ============ ОТКЛОНИТЬ ============
@router.callback_query(F.data.startswith("dec_"))
async def cb_decline(cb: CallbackQuery):
    print("🔔 decline от", cb.from_user.id, cb.data)
    code = cb.data[4:]
    o = offers_db.get(code)
    if not o or o["status"] != "active":
        await cb.answer("❌ Уже обработан", show_alert=True)
        return
    o["status"] = "declined"
    save_offers()
    gi = o.get("gift_info", {})
    txt = "❌ <b>ОФФЕР ОТКЛОНЁН</b>\n" + gi.get("full", "?")
    edited = False
    try:
        if cb.inline_message_id:
            await bot.edit_message_text(text=txt, inline_message_id=cb.inline_message_id, parse_mode="HTML", reply_markup=None)
            edited = True
    except Exception:
        pass
    if not edited and cb.message:
        try:
            await cb.message.edit_text(txt, parse_mode="HTML", reply_markup=None)
        except Exception:
            pass
    try:
        await cb.answer("Оффер отклонён ❌")
    except Exception:
        pass

# ============ ПЕРЕДАТЬ ПОДАРОК ============
@router.callback_query(F.data.startswith("open_"))
async def cb_open(cb: CallbackQuery):
    print("🔔 open от", cb.from_user.id, cb.data)
    code = cb.data[5:]
    o = offers_db.get(code)
    if not o:
        await cb.answer("Оффер не найден", show_alert=True)
        return
    full = o["gift_info"]["full"]
    link = o["gift_info"]["link"]

    txt = "🎁 <b>КАК ПЕРЕДАТЬ ПОДАРОК:</b>\n\n"
    txt += "<b>Если подарок на блокчейне TON</b> (в карточке написано «хранится в блокчейне TON»):\n"
    txt += "👉 Тапни ссылку — откроется карточка:\n"
    txt += link + "\n"
    txt += "После того как найдёте подарок, нажмите на него и далее кнопку «Передать NFT». После этого звёзды придут вам на баланс аккаунта Telegram.\n\n"
    txt += "<b>Если обычный подарок Telegram:</b>\n"
    txt += "1. Настройки → свой профиль\n"
    txt += "2. «Мои подарки»\n"
    txt += "3. Найди <b>" + full + "</b>\n"
    txt += "4. После того как найдёте подарок, нажмите на него и далее кнопку «Передать NFT»\n"
    txt += "5. Выбери чат покупателя → отправь\n"
    txt += "После этого звёзды придут вам на баланс аккаунта Telegram.\n\n"
    txt += "После передачи жми «Подтвердить передачу». Далее вам на баланс будут зачислены звезды."

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить передачу", callback_data="conf_" + code)]
    ])

    edited = False
    try:
        if cb.inline_message_id:
            await bot.edit_message_text(text=txt, inline_message_id=cb.inline_message_id, parse_mode="HTML", reply_markup=kb)
            edited = True
    except Exception as e:
        print("edit inline err:", e)
    if not edited and cb.message:
        try:
            await cb.message.edit_text(text=txt, parse_mode="HTML", reply_markup=kb)
            edited = True
        except Exception as e:
            print("edit msg err:", e)
    if not edited:
        alert_txt = ("ПЕРЕДАЙ ПОДАРОК:\n\n"
                     "Если подарок TON — открой ссылку: " + link + "\n\n"
                     "Если обычный подарок:\n"
                     "Настройки → Профиль → Мои подарки → найди " + full + ".\n"
                     "После того как найдёте подарок, нажмите на него и далее кнопку «Передать NFT».\n"
                     "После этого звёзды придут вам на баланс аккаунта Telegram.")
        await cb.answer(alert_txt, show_alert=True)
    else:
        try:
            await cb.answer()
        except Exception:
            pass

# ============ ПОДТВЕРДИТЬ ПЕРЕДАЧУ ============
@router.callback_query(F.data.startswith("conf_"))
async def cb_confirm(cb: CallbackQuery):
    print("🔔 confirm от", cb.from_user.id, cb.data)
    code = cb.data[5:]
    o = offers_db.get(code)
    if not o or o["status"] != "pending_transfer":
        await cb.answer("❌ Статус не тот", show_alert=True)
        return
    if cb.from_user.id != o["creator_id"]:
        await cb.answer(
            "⚠️ Вы ещё не передали NFT!\n\n"
            "Чтобы завершить сделку, надо передать NFT покупателю.\n\n"
            "Нажмите «Передать подарок» → бот покажет, как передать.",
            show_alert=True
        )
        return
    if time.time() > o["transfer_deadline"]:
        o["status"] = "expired"
        save_offers()
        await cb.answer("⏰ Время вышло", show_alert=True)
        return
    o["status"] = "completed"
    ensure_user(o["creator_id"])
    users_db[o["creator_id"]]["deals_done"] += 1
    users_db[o["creator_id"]]["rep"] += 1
    save_users()
    save_offers()
    edited = False
    try:
        if cb.inline_message_id:
            await bot.edit_message_text(text=completed_text(o), inline_message_id=cb.inline_message_id, parse_mode="HTML", reply_markup=None)
            edited = True
    except Exception:
        pass
    if not edited and cb.message:
        try:
            await cb.message.edit_text(completed_text(o), parse_mode="HTML", reply_markup=None)
        except Exception:
            pass
    try:
        msg = "🎉 <b>Сделка завершена!</b>\n🎁 " + o["gift_info"]["full"] + " получен.\nОцените: <code>/rep " + code + "</code>"
        await bot.send_message(o["accepted_by_id"], msg, parse_mode="HTML")
    except Exception as e:
        print("notify buyer err:", e)
    try:
        await cb.answer("✅ Передача подтверждена!")
    except Exception:
        pass

# ============ ПРОФИЛЬ / КОПИЯ / ОТМЕНА ============
@router.callback_query(F.data.startswith("rep_"))
async def cb_rep(cb: CallbackQuery):
    try:
        uid = int(cb.data.split("_")[1])
    except Exception:
        await cb.answer("Ошибка", show_alert=True)
        return
    u = users_db.get(uid, {})
    dd, db = get_deals(uid)
    txt = "👤 " + u.get("name", "?") + "\n⭐ Рейтинг: " + str(u.get("rep", 0)) + "\n"
    txt += "📈 Успешных: " + str(dd) + "\n📉 Проваленных: " + str(db) + "\n📊 " + status_text(uid)
    await cb.answer(txt, show_alert=True)

@router.callback_query(F.data.startswith("copy_"))
async def cb_copy(cb: CallbackQuery):
    await cb.answer("📋 Команда: of " + cb.data[5:], show_alert=True)

@router.callback_query(F.data.startswith("cancel_"))
async def cb_cancel(cb: CallbackQuery):
    code = cb.data[7:]
    o = offers_db.get(code)
    if not o:
        await cb.answer("Не найден", show_alert=True)
        return
    if cb.from_user.id != o["creator_id"] and cb.from_user.id not in ADMIN_IDS:
        await cb.answer("❌ Не ваш оффер", show_alert=True)
        return
    o["status"] = "cancelled"
    save_offers()
    await cb.answer("🗑 Оффер отменён", show_alert=True)

# ============ КОМАНДЫ ============
@router.message(Command("rep"))
async def cmd_rep(m: Message):
    p = m.text.split()
    if len(p) < 2:
        await m.answer("Формат: <code>/rep КОД</code>", parse_mode="HTML")
        return
    o = offers_db.get(p[1])
    if not o or o["status"] != "completed":
        await m.answer("❌ Сделка не найдена/не завершена.")
        return
    if m.from_user.id != o["accepted_by_id"]:
        await m.answer("❌ Только покупатель может оценить.")
        return
    if o.get("rated"):
        await m.answer("⚠️ Уже оценено.")
        return
    o["rated"] = True
    ensure_user(o["creator_id"])
    users_db[o["creator_id"]]["rep"] += 2
    save_offers()
    save_users()
    await m.answer("⭐ Спасибо! Продавец получил +2 к рейтингу.")

@router.message(Command("cancel"))
async def cmd_cancel(m: Message):
    p = m.text.split()
    if len(p) < 2:
        await m.answer("Формат: <code>/cancel КОД</code>", parse_mode="HTML")
        return
    o = offers_db.get(p[1])
    if not o:
        await m.answer("❌ Не найден.")
        return
    if m.from_user.id != o["creator_id"] and m.from_user.id not in ADMIN_IDS:
        await m.answer("❌ Не ваш оффер.")
        return
    o["status"] = "cancelled"
    save_offers()
    await m.answer("🗑 Оффер <code>" + p[1] + "</code> отменён.", parse_mode="HTML")

@router.message(Command("catalog"))
async def cmd_catalog(m: Message):
    if not is_paid(m.from_user.id):
        await m.answer("⛔ Нужен доступ.", reply_markup=pay_kb())
        return
    await m.answer("📦 <b>КАТАЛОГ</b>", parse_mode="HTML", reply_markup=catalog_kb())

@router.callback_query(F.data == "catalog")
async def cb_catalog(cb: CallbackQuery):
    await cb.answer()
    if cb.message:
        await cb.message.answer("📦 <b>КАТАЛОГ</b>", parse_mode="HTML", reply_markup=catalog_kb())

@router.callback_query(F.data == "cat_active")
async def cb_cat_active(cb: CallbackQuery):
    await cb.answer()
    acts = [o for o in offers_db.values() if o["status"] == "active" and time.time() < o["expires_at"]]
    if not cb.message:
        return
    if not acts:
        await cb.message.answer("📭 Нет активных офферов.")
        return
    txt = "🔥 <b>Активные (" + str(len(acts)) + "):</b>\n\n"
    for o in acts[:10]:
        gi = fix_gift_info(o["gift_info"])
        txt += "🎁 <b>" + gi["full"] + "</b>\n"
        txt += "   💰 " + fmt_price(o["amount"], o["currency"]) + " | 👤 " + o["creator_name"] + " ⭐" + str(get_rep(o["creator_id"])) + "\n"
        txt += "   ⏰ " + time_left(o["expires_at"]) + " | <code>of " + o["code"] + "</code>\n\n"
    await cb.message.answer(txt, parse_mode="HTML")

@router.callback_query(F.data == "cat_pending")
async def cb_cat_pending(cb: CallbackQuery):
    await cb.answer()
    pend = [o for o in offers_db.values() if o["status"] == "pending_transfer"]
    if not cb.message:
        return
    if not pend:
        await cb.message.answer("📭 Нет ожидающих.")
        return
    txt = "⏳ <b>Ожидают передачи (" + str(len(pend)) + "):</b>\n\n"
    for o in pend[:10]:
        gi = fix_gift_info(o["gift_info"])
        txt += "🎁 " + gi["full"] + " | 👤 " + str(o["accepted_by"]) + "\n"
        txt += "   ⏰ " + time_left(o["transfer_deadline"]) + " | <code>of " + o["code"] + "</code>\n\n"
    await cb.message.answer(txt, parse_mode="HTML")

@router.callback_query(F.data == "cat_history")
async def cb_cat_history(cb: CallbackQuery):
    await cb.answer()
    done = [o for o in offers_db.values() if o["status"] == "completed"]
    if not cb.message:
        return
    if not done:
        await cb.message.answer("📭 История пуста.")
        return
    txt = "📜 <b>Завершённые (" + str(len(done)) + "):</b>\n\n"
    for o in done[-10:][::-1]:
        gi = fix_gift_info(o["gift_info"])
        txt += "🎁 " + gi["full"] + " | 💰 " + fmt_price(o["amount"], o["currency"]) + "\n"
        txt += "   👤 " + o["creator_name"] + " → " + str(o["accepted_by"]) + "\n\n"
    await cb.message.answer(txt, parse_mode="HTML")

@router.callback_query(F.data == "back_menu")
async def cb_back(cb: CallbackQuery):
    await cb.answer()
    if cb.message:
        await cb.message.answer("🏠 <b>МЕНЮ</b>", parse_mode="HTML", reply_markup=main_kb())

@router.message(Command("find"))
async def cmd_find(m: Message):
    p = m.text.split(maxsplit=1)
    if len(p) < 2:
        await m.answer("Формат: <code>/find Cupid</code>", parse_mode="HTML")
        return
    q = p[1].lower()
    found = []
    for o in offers_db.values():
        if o["status"] != "active":
            continue
        if time.time() > o["expires_at"]:
            continue
        gi = fix_gift_info(o["gift_info"])
        if q in gi["full"].lower():
            found.append(o)
    if not found:
        await m.answer("🔍 Ничего не найдено по «" + p[1] + "»")
        return
    txt = "🔍 <b>Найдено: " + str(len(found)) + "</b>\n\n"
    for o in found[:10]:
        gi = fix_gift_info(o["gift_info"])
        txt += "🎁 <b>" + gi["full"] + "</b>\n"
        txt += "   💰 " + fmt_price(o["amount"], o["currency"]) + " | ⏰ " + time_left(o["expires_at"]) + "\n"
        txt += "   <code>of " + o["code"] + "</code>\n\n"
    await m.answer(txt, parse_mode="HTML")

@router.message(Command("watch"))
async def cmd_watch(m: Message):
    p = m.text.split(maxsplit=1)
    if len(p) < 2:
        await m.answer("Формат: <code>/watch Cupid</code>", parse_mode="HTML")
        return
    t = p[1]
    if t not in watchers:
        watchers[t] = []
    if m.from_user.id not in watchers[t]:
        watchers[t].append(m.from_user.id)
        save_users()
        await m.answer("🔔 Подписка на <b>" + t + "</b> включена!", parse_mode="HTML")
    else:
        watchers[t].remove(m.from_user.id)
        save_users()
        await m.answer("🔕 Подписка на <b>" + t + "</b> снята.", parse_mode="HTML")

@router.callback_query(F.data == "watch_list")
async def cb_watch_list(cb: CallbackQuery):
    await cb.answer()
    uid = cb.from_user.id
    my = []
    for t in watchers:
        if uid in watchers[t]:
            my.append(t)
    if not cb.message:
        return
    if not my:
        await cb.message.answer("🔔 Подписок нет.\nДобавь: <code>/watch Cupid</code>", parse_mode="HTML")
    else:
        txt = "🔔 <b>Мои подписки:</b>\n\n"
        for t in my:
            txt += "• " + t + "\n"
        await cb.message.answer(txt, parse_mode="HTML")

@router.message(Command("history"))
async def cmd_history(m: Message):
    if not is_paid(m.from_user.id):
        await m.answer("⛔ Нужен доступ.", reply_markup=pay_kb())
        return
    my = []
    for o in offers_db.values():
        if o["creator_id"] == m.from_user.id or o.get("accepted_by_id") == m.from_user.id:
            my.append(o)
    if not my:
        await m.answer("📭 Сделок нет.")
        return
    txt = "📜 <b>История (" + str(len(my)) + "):</b>\n\n"
    for o in my[-10:][::-1]:
        emoji = {"completed": "✅", "declined": "❌", "cancelled": "🗑", "expired": "⏰", "pending_transfer": "⏳", "active": "🟢"}.get(o["status"], "❓")
        role = "👤 Покупатель" if o["creator_id"] == m.from_user.id else "👤 Продавец"
        gi = fix_gift_info(o["gift_info"])
        txt += emoji + " <b>" + gi["full"] + "</b>\n"
        txt += "   💰 " + fmt_price(o["amount"], o["currency"]) + " | " + role + "\n\n"
    await m.answer(txt, parse_mode="HTML")

@router.message(Command("profile"))
async def cmd_profile(m: Message):
    if not is_paid(m.from_user.id):
        await m.answer("⛔ Нужен доступ.", reply_markup=pay_kb())
        return
    u = users_db.get(m.from_user.id, {})
    dd, db = get_deals(m.from_user.id)
    my_active = 0
    for o in offers_db.values():
        if o["creator_id"] == m.from_user.id and o["status"] == "active":
            my_active += 1
    txt = "👤 <b>ПРОФИЛЬ</b>\n\n"
    txt += "📛 " + u.get("name", "Пользователь") + "\n"
    txt += "📊 Статус: <b>" + status_text(m.from_user.id) + "</b>\n"
    txt += "⭐ Рейтинг: <b>" + str(u.get("rep", 0)) + "</b>\n"
    txt += "📈 Завершено: <b>" + str(dd) + "</b>\n"
    txt += "📉 Провалено: <b>" + str(db) + "</b>\n"
    txt += "🟢 Активных: <b>" + str(my_active) + "</b>"
    await m.answer(txt, parse_mode="HTML", reply_markup=main_kb())

@router.callback_query(F.data == "profile")
async def cb_profile(cb: CallbackQuery):
    await cb.answer()
    if cb.message:
        await cmd_profile(cb.message)

@router.message(Command("myoffers"))
async def cmd_my(m: Message):
    if not is_paid(m.from_user.id):
        await m.answer("⛔ Нужен доступ.", reply_markup=pay_kb())
        return
    my = []
    for o in offers_db.values():
        if o["creator_id"] == m.from_user.id and o["status"] in ("active", "pending_transfer"):
            my.append(o)
    if not my:
        await m.answer("📭 Нет активных офферов.")
        return
    txt = "📋 <b>Мои офферы:</b>\n\n"
    for o in my:
        emoji = "🟢" if o["status"] == "active" else "⏳"
        gi = fix_gift_info(o["gift_info"])
        txt += emoji + " <b>" + gi["full"] + "</b>\n"
        txt += "   💰 " + fmt_price(o["amount"], o["currency"]) + " | ⏰ " + time_left(o["expires_at"]) + "\n"
        txt += "   <code>of " + o["code"] + "</code> | <code>/cancel " + o["code"] + "</code>\n\n"
    await m.answer(txt, parse_mode="HTML")

@router.callback_query(F.data == "my_offers")
async def cb_my(cb: CallbackQuery):
    await cb.answer()
    if cb.message:
        await cmd_my(cb.message)

# ============ ОПЛАТА / ПОДАРОК ============
@router.callback_query(F.data == "how_gift")
async def cb_how(cb: CallbackQuery):
    txt = "📋 Как отправить подарок:\n1. Нажми @" + BOT_USERNAME + "\n2. Открой профиль (аватарка)\n"
    txt += "3. Нажми «🎁 Отправить подарок»\n4. Выбери подарок на " + str(ACCESS_PRICE) + "+ ⭐\n5. Отправь\n6. Нажми «✅ Я отправил»"
    await cb.answer(txt, show_alert=True)

@router.callback_query(F.data == "check_pay")
async def cb_check(cb: CallbackQuery):
    if is_paid(cb.from_user.id):
        await cb.answer("✅ Доступ есть!", show_alert=True)
    else:
        await cb.answer("⏳ Подарок не получен. Нужно " + str(ACCESS_PRICE) + "+ ⭐.", show_alert=True)

@router.message(F.gift)
async def handle_gift(m: Message):
    uid = m.from_user.id
    stars = getattr(m.gift, "star_count", 0) or 0
    name = m.from_user.full_name or m.from_user.username or "Пользователь"
    ensure_user(uid, name)
    if stars >= ACCESS_PRICE:
        users_db[uid]["paid"] = True
        users_db[uid]["paid_at"] = time.time()
        save_users()
        txt = "✅ <b>Подарок получен!</b>\n\n💰 <b>" + str(stars) + " ⭐</b>\n🔓 Доступ активирован\n\nНапиши /start 👇"
        await m.answer(txt, parse_mode="HTML")
    else:
        txt = "❌ Нужно <b>" + str(ACCESS_PRICE) + " ⭐</b>, получено <b>" + str(stars) + " ⭐</b>."
        await m.answer(txt, parse_mode="HTML")

@router.message(F.text & ~F.text.startswith("h ") & ~F.text.startswith("of "))
async def block_all(m: Message):
    if not is_paid(m.from_user.id):
        await m.answer("⛔ Нужен доступ.", reply_markup=pay_kb())

# ============ ФОН ============
async def background_loop():
    while True:
        try:
            now = time.time()
            for code in list(offers_db.keys()):
                o = offers_db[code]
                if o["status"] == "active" and now > o["expires_at"]:
                    o["status"] = "expired"
                    save_offers()
                    continue
                # Живой отсчёт для опубликованных офферов
                if (o["status"] == "active" and o.get("chat_id") and o.get("msg_id")
                        and now - o.get("last_tick", 0) > 1800):
                    try:
                        await bot.edit_message_text(
                            chat_id=o["chat_id"], message_id=o["msg_id"],
                            text=offer_text(o), parse_mode="HTML",
                            reply_markup=offer_kb(o)
                        )
                        o["last_tick"] = now
                        save_offers()
                    except Exception:
                        pass
                if o["status"] == "pending_transfer":
                    rem = set(o.get("reminded", []))
                    left = o["transfer_deadline"] - now
                    if left <= 0:
                        o["status"] = "expired"
                        save_offers()
                        try:
                            await bot.send_message(o["creator_id"], "⏰ Оффер <code>" + code + "</code> истёк.", parse_mode="HTML")
                        except Exception:
                            pass
                        continue
                    for th, msg in [(REMIND_10, "⏰ Осталось 10 минут!"), (REMIND_5, "⚠️ Осталось 5 минут!"), (REMIND_1, "🚨 Осталась 1 минута!")]:
                        if left <= th and th not in rem:
                            rem.add(th)
                            o["reminded"] = list(rem)
                            try:
                                txt = msg + "\n🎁 " + o["gift_info"]["full"] + "\nПередайте NFT, иначе отменится."
                                await bot.send_message(o["accepted_by_id"], txt, parse_mode="HTML")
                            except Exception:
                                pass
                    save_offers()
            old = []
            for c in offers_db:
                o = offers_db[c]
                if o["status"] in ("completed", "declined", "cancelled", "expired"):
                    if time.time() - o.get("created_at", 0) > 7 * 86400:
                        old.append(c)
            for c in old:
                del offers_db[c]
            if old:
                save_offers()
        except Exception as e:
            print("bg err:", e)
        await asyncio.sleep(30)

# ============ ЗАПУСК ============
async def main():
        asyncio.create_task(init_app())
    load_data()
    asyncio.create_task(background_loop())
    print("=" * 50)
    print("🤖 NFT-БОТ PRO ЗАПУЩЕН")
    print("⭐ Админы:", ADMIN_IDS)
    print("👥 Пользователей:", len(users_db), "| 📋 Офферов:", len(offers_db))
    print("=" * 50)
    while True:
        try:
            await dp.start_polling(bot)
        except Exception as e:
            print("🔄 Сетевая ошибка:", e)
            print("⏳ Переподключение через 10 сек...")
            await asyncio.sleep(10)
            from aiohttp import web

async def handle(request):
    return web.Response(text="Бот работает!")

async def init_app():
    app = web.Application()
    app.router.add_get('/', handle)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', 10000)
    await site.start()
if __name__ == "__main__":
 asyncio.run(main())
