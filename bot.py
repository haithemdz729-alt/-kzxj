import telebot
from telebot import types
import sqlite3
import random
import time
import datetime

# ================== الإعدادات ==================
BOT_TOKEN = "9267940985:AAHyTlKNLRuW70TBb6sZR0qbGXQCN9rkIN0"
OWNER_ID = 9162090295               # <--- حط آيديك هنا
# =================================================

bot = telebot.TeleBot(BOT_TOKEN)

# ================== قاعدة البيانات ==================
conn = sqlite3.connect('shop_bot.db', check_same_thread=False)
cursor = conn.cursor()
cursor.execute('''CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY, points INTEGER DEFAULT 0,
    last_gift INTEGER DEFAULT 0, is_banned INTEGER DEFAULT 0
)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, price INTEGER, quantity INTEGER
)''')
cursor.execute('''CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)''')
conn.commit()

# ================== دوال مساعدة ==================
def ensure_user(uid):
    cursor.execute("SELECT user_id FROM users WHERE user_id=?", (uid,))
    if not cursor.fetchone():
        cursor.execute("INSERT INTO users (user_id) VALUES (?)", (uid,))
        conn.commit()

def get_points(uid):
    ensure_user(uid)
    cursor.execute("SELECT points FROM users WHERE user_id=?", (uid,))
    return cursor.fetchone()[0]

def add_points(uid, amt):
    ensure_user(uid)
    cursor.execute("UPDATE users SET points = points + ? WHERE user_id=?", (amt, uid))
    conn.commit()

def get_setting(key, default=""):
    cursor.execute("SELECT value FROM settings WHERE key=?", (key,))
    row = cursor.fetchone()
    return row[0] if row else default

def set_setting(key, value):
    cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
    conn.commit()

# ================== الأزرار ==================
def main_menu(uid):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        types.KeyboardButton("👤 حسابي"),
        types.KeyboardButton("🛍️ المتجر"),
        types.KeyboardButton("⭐ نقاطي"),
        types.KeyboardButton("🎁 الهدية الأسبوعية"),
        types.KeyboardButton("💸 تحويل نقاط"),
        types.KeyboardButton("🏠 الرئيسية")
    )
    if uid == OWNER_ID:
        markup.add(types.KeyboardButton("⚙️ لوحة التحكم"))
    return markup

def back_btn():
    return types.InlineKeyboardMarkup().add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="home"))

# ================== أوامر البوت ==================
@bot.message_handler(commands=['start'])
def start(message):
    uid = message.from_user.id
    ensure_user(uid)
    bot.send_message(uid, "مرحبا بك في المتجر! اختر من القائمة:", reply_markup=main_menu(uid))

@bot.callback_query_handler(func=lambda c: c.data == "home")
def home(c):
    bot.send_message(c.from_user.id, "القائمة:", reply_markup=main_menu(c.from_user.id))

# ================== حسابي ==================
@bot.message_handler(func=lambda m: m.text == "👤 حسابي")
def my_account(m):
    uid = m.from_user.id
    pts = get_points(uid)
    bot.send_message(uid, f"👤 حسابك:\n🆔 {uid}\n⭐ النقاط: {pts}", reply_markup=back_btn())

# ================== نقاطي ==================
@bot.message_handler(func=lambda m: m.text == "⭐ نقاطي")
def my_points(m):
    bot.send_message(m.from_user.id, f"⭐ نقاطك: {get_points(m.from_user.id)}", reply_markup=back_btn())

# ================== الهدية الأسبوعية ==================
@bot.message_handler(func=lambda m: m.text == "🎁 الهدية الأسبوعية")
def gift(m):
    uid = m.from_user.id
    ensure_user(uid)
    cursor.execute("SELECT last_gift FROM users WHERE user_id=?", (uid,))
    last = cursor.fetchone()[0] or 0
    now = int(time.time())
    if now - last < 604800:
        rem = 604800 - (now - last)
        return bot.send_message(uid, f"⏳ عد بعد: {rem//86400} يوم و {(rem%86400)//3600} ساعة")
    pts = random.randint(1, 8)
    add_points(uid, pts)
    cursor.execute("UPDATE users SET last_gift=? WHERE user_id=?", (now, uid))
    conn.commit()
    bot.send_message(uid, f"🎉 ربحت: {pts} نقطة!", reply_markup=back_btn())

# ================== تحويل النقاط ==================
@bot.message_handler(func=lambda m: m.text == "💸 تحويل نقاط")
def transfer(m):
    bot.send_message(m.from_user.id, "أرسل: آيدي المستلم ثم المبلغ\nمثال: 123456789 5")
    bot.register_next_step_handler(m, transfer_do)

def transfer_do(m):
    try:
        parts = m.text.split()
        to_user = int(parts[0])
        amt = int(parts[1])
        if amt < 5 or amt > 10: return bot.send_message(m.from_user.id, "❌ المبلغ بين 5 و 10.")
        total = amt + 5
        if get_points(m.from_user.id) < total: return bot.send_message(m.from_user.id, "❌ رصيدك غير كافي.")
        add_points(m.from_user.id, -total)
        add_points(to_user, amt)
        bot.send_message(m.from_user.id, f"✅ حولت {amt} لـ {to_user}.")
    except: bot.send_message(m.from_user.id, "❌ صيغة خاطئة.")

# ================== المتجر ==================
@bot.message_handler(func=lambda m: m.text == "🛍️ المتجر")
def shop(m):
    uid = m.from_user.id
    cursor.execute("SELECT * FROM products WHERE quantity > 0")
    prods = cursor.fetchall()
    if not prods: return bot.send_message(uid, "📭 لا توجد منتجات.")
    markup = types.InlineKeyboardMarkup(row_width=1)
    for p in prods:
        markup.add(types.InlineKeyboardButton(f"🎁 {p[1]} | ⭐ {p[2]} | متوفر: {p[3]}", callback_data=f"buy_{p[0]}"))
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="home"))
    bot.send_message(uid, f"🛒 رصيدك: {get_points(uid)}\nاختر:", reply_markup=markup)

@bot.callback_query_handler(func=lambda c: c.data.startswith("buy_"))
def buy(c):
    pid = int(c.data.split("_")[1])
    cursor.execute("SELECT * FROM products WHERE id=?", (pid,))
    p = cursor.fetchone()
    if not p: return bot.answer_callback_query(c.id, "❌ غير موجود.", show_alert=True)
    if get_points(c.from_user.id) < p[2]: return bot.answer_callback_query(c.id, "❌ رصيدك غير كافي.", show_alert=True)
    if p[3] <= 0: return bot.answer_callback_query(c.id, "❌ نفدت.", show_alert=True)
    add_points(c.from_user.id, -p[2])
    cursor.execute("UPDATE products SET quantity = quantity - 1 WHERE id=?", (pid,))
    conn.commit()
    bot.send_message(OWNER_ID, f"🛒 طلب جديد: {p[1]} | المستخدم: {c.from_user.id}")
    bot.edit_message_text(f"✅ تم طلبك: {p[1]}", c.message.chat.id, c.message.message_id)

# ================== لوحة التحكم (للمالك فقط) ==================
@bot.message_handler(func=lambda m: m.text == "⚙️ لوحة التحكم" and m.from_user.id == OWNER_ID)
def admin(m):
    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("📦 السلع", callback_data="adm_products"),
        types.InlineKeyboardButton("➕ إضافة سلعة", callback_data="adm_add"),
        types.InlineKeyboardButton("📢 إذاعة", callback_data="adm_broadcast"),
        types.InlineKeyboardButton("📊 إحصائيات", callback_data="adm_stats"),
        types.InlineKeyboardButton("⬅️ رجوع", callback_data="home")
    )
    bot.send_message(m.chat.id, "⚙️ لوحة التحكم:", reply_markup=markup)

@bot.callback_query_handler(func=lambda c: c.data == "adm_products")
def adm_products(c):
    cursor.execute("SELECT * FROM products")
    prods = cursor.fetchall()
    text = "📦 السلع:\n\n"
    markup = types.InlineKeyboardMarkup(row_width=1)
    for p in prods:
        text += f"#{p[0]} - {p[1]} - {p[2]} - {p[3]}\n"
        markup.add(types.InlineKeyboardButton(f"🗑️ حذف {p[1]}", callback_data=f"del_{p[0]}"))
    markup.add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back"))
    bot.edit_message_text(text, c.message.chat.id, c.message.message_id, reply_markup=markup)

@bot.callback_query_handler(func=lambda c: c.data.startswith("del_"))
def del_prod(c):
    pid = int(c.data.split("_")[1])
    cursor.execute("DELETE FROM products WHERE id=?", (pid,))
    conn.commit()
    bot.answer_callback_query(c.id, "✅ تم الحذف!")
    adm_products(c)

@bot.callback_query_handler(func=lambda c: c.data == "adm_add")
def adm_add(c):
    msg = bot.send_message(c.message.chat.id, "أرسل اسم السلعة:")
    bot.register_next_step_handler(msg, add_name)

def add_name(m):
    name = m.text
    msg = bot.send_message(m.chat.id, "أرسل السعر:")
    bot.register_next_step_handler(msg, add_price, name)

def add_price(m, name):
    try: price = int(m.text)
    except: return bot.send_message(m.chat.id, "❌ أرسل رقم.")
    msg = bot.send_message(m.chat.id, "أرسل الكمية:")
    bot.register_next_step_handler(msg, add_qty, name, price)

def add_qty(m, name, price):
    try: qty = int(m.text)
    except: return bot.send_message(m.chat.id, "❌ أرسل رقم.")
    cursor.execute("INSERT INTO products (name, price, quantity) VALUES (?, ?, ?)", (name, price, qty))
    conn.commit()
    bot.send_message(m.chat.id, f"✅ أضيفت: {name}")

@bot.callback_query_handler(func=lambda c: c.data == "adm_broadcast")
def adm_broadcast(c):
    msg = bot.send_message(c.message.chat.id, "أرسل الرسالة للإذاعة:")
    bot.register_next_step_handler(msg, do_broadcast)

def do_broadcast(m):
    cursor.execute("SELECT user_id FROM users")
    users = cursor.fetchall()
    sent = 0
    for u in users:
        try: bot.send_message(u[0], m.text); sent += 1
        except: pass
        time.sleep(0.05)
    bot.send_message(m.chat.id, f"✅ أُرسلت لـ {sent} مستخدم.")

@bot.callback_query_handler(func=lambda c: c.data == "adm_stats")
def adm_stats(c):
    cursor.execute("SELECT COUNT(*) FROM users"); users = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM products"); prods = cursor.fetchone()[0]
    bot.edit_message_text(f"📊 المستخدمين: {users}\n📦 السلع: {prods}", c.message.chat.id, c.message.message_id, reply_markup=types.InlineKeyboardMarkup().add(types.InlineKeyboardButton("⬅️ رجوع", callback_data="admin_back")))

@bot.callback_query_handler(func=lambda c: c.data == "admin_back")
def admin_back(c):
    admin(c.message)

# ================== التشغيل ==================
print("✅ البوت يعمل...")
bot.infinity_polling()
