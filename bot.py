import sqlite3
import os
import re
from datetime import datetime, timedelta
from aiosplus import Bot, Dispatcher
from aiosplus.filters import Command
from aiosplus.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = 21027552
BUSINESS_NAME = "فروشگاه شما"

# --- دیتابیس ---
def init_db():
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS orders
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  customer_id INTEGER, username TEXT, name TEXT, phone TEXT,
                  address TEXT, product TEXT, product_code TEXT,
                  quantity INTEGER, total_price TEXT,
                  receipt TEXT, status TEXT DEFAULT 'pending',
                  tracking_code TEXT DEFAULT '',
                  created_at TEXT DEFAULT '')''')
    c.execute('''CREATE TABLE IF NOT EXISTS products
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  code TEXT UNIQUE, name TEXT, price TEXT,
                  stock INTEGER DEFAULT 1)''')
    c.execute('''CREATE TABLE IF NOT EXISTS user_states
                 (user_id INTEGER PRIMARY KEY,
                  step TEXT,
                  product_code TEXT,
                  product_name TEXT,
                  product_price TEXT,
                  stock INTEGER,
                  quantity INTEGER,
                  name TEXT,
                  phone TEXT,
                  address TEXT,
                  total_price TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS customers
                 (user_id INTEGER PRIMARY KEY,
                  name TEXT,
                  phone TEXT,
                  address TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS subscribers
                 (user_id INTEGER PRIMARY KEY,
                  expire_date TEXT,
                  is_active INTEGER DEFAULT 1)''')
    c.execute('''CREATE TABLE IF NOT EXISTS faq
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  question TEXT,
                  answer TEXT)''')
    conn.commit()
    conn.close()

def add_product(code, name, price, stock=1):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    try:
        c.execute("INSERT INTO products (code, name, price, stock) VALUES (?, ?, ?, ?)",
                  (code, name, price, stock))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def get_products():
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("SELECT code, name, price, stock FROM products WHERE stock > 0")
    rows = c.fetchall()
    conn.close()
    return rows

def get_all_products():
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("SELECT code, name, price, stock FROM products")
    rows = c.fetchall()
    conn.close()
    return rows

def get_product_by_code(code):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("SELECT code, name, price, stock FROM products WHERE code = ? AND stock > 0", (code,))
    row = c.fetchone()
    conn.close()
    return row

def delete_product(code):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("DELETE FROM products WHERE code = ?", (code,))
    conn.commit()
    conn.close()

def update_stock(code, new_stock):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("UPDATE products SET stock = ? WHERE code = ?", (new_stock, code))
    conn.commit()
    conn.close()

def decrease_stock(code, qty):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("UPDATE products SET stock = stock - ? WHERE code = ? AND stock >= ?", (qty, code, qty))
    conn.commit()
    conn.close()

def save_order(customer_id, username, name, phone, address, product_name, product_code, quantity, total_price, receipt):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    c.execute("""INSERT INTO orders 
                 (customer_id, username, name, phone, address, product, product_code, quantity, total_price, receipt, status, created_at)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)""",
              (customer_id, username, name, phone, address, product_name, product_code, quantity, total_price, receipt, created_at))
    order_id = c.lastrowid
    conn.commit()
    conn.close()
    return order_id

def update_order_status(order_id, status):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order_id))
    conn.commit()
    conn.close()

def update_tracking_code(order_id, tracking_code):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("UPDATE orders SET tracking_code = ? WHERE id = ?", (tracking_code, order_id))
    conn.commit()
    conn.close()

def get_order(order_id):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("SELECT id, customer_id, name, phone, address, product, product_code, quantity, total_price, status, tracking_code, created_at FROM orders WHERE id = ?", (order_id,))
    row = c.fetchone()
    conn.close()
    return row

def get_pending_orders():
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("SELECT id, name, phone, address, product, product_code, quantity, total_price, status, tracking_code, created_at FROM orders WHERE status = 'pending' ORDER BY id DESC")
    rows = c.fetchall()
    conn.close()
    return rows

def get_orders_by_date(date_str):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("SELECT id, name, phone, address, product, product_code, quantity, total_price, status, tracking_code, created_at FROM orders WHERE created_at LIKE ? ORDER BY id DESC", (f"{date_str}%",))
    rows = c.fetchall()
    conn.close()
    return rows

def get_orders_by_range(start_date, end_date):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("SELECT id, name, phone, address, product, product_code, quantity, total_price, status, tracking_code, created_at FROM orders WHERE substr(created_at,1,10) BETWEEN ? AND ? ORDER BY id DESC", (start_date, end_date))
    rows = c.fetchall()
    conn.close()
    return rows

def get_customer(user_id):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("SELECT name, phone, address FROM customers WHERE user_id = ?", (user_id,))
    row = c.fetchone()
    conn.close()
    return row

def save_customer(user_id, name, phone, address):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO customers (user_id, name, phone, address) VALUES (?, ?, ?, ?)", (user_id, name, phone, address))
    conn.commit()
    conn.close()

def add_faq(question, answer):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("INSERT INTO faq (question, answer) VALUES (?, ?)", (question, answer))
    conn.commit()
    conn.close()

def get_faqs():
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("SELECT id, question, answer FROM faq ORDER BY id")
    rows = c.fetchall()
    conn.close()
    return rows

def delete_faq(faq_id):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("DELETE FROM faq WHERE id = ?", (faq_id,))
    conn.commit()
    conn.close()

# --- حافظه کاربر ---
def save_user_state(user_id, data):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("""INSERT OR REPLACE INTO user_states 
                 (user_id, step, product_code, product_name, product_price, stock,
                  quantity, name, phone, address, total_price)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
              (user_id, data.get('step'), data.get('product_code'), data.get('product_name'),
               data.get('product_price'), data.get('stock'), data.get('quantity'),
               data.get('name'), data.get('phone'), data.get('address'), data.get('total_price')))
    conn.commit()
    conn.close()

def get_user_state(user_id):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("SELECT step, product_code, product_name, product_price, stock, quantity, name, phone, address, total_price FROM user_states WHERE user_id = ?", (user_id,))
    row = c.fetchone()
    conn.close()
    if not row:
        return None
    keys = ['step', 'product_code', 'product_name', 'product_price', 'stock',
            'quantity', 'name', 'phone', 'address', 'total_price']
    return dict(zip(keys, row))

def delete_user_state(user_id):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("DELETE FROM user_states WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()

# --- اشتراک ---
def get_admin_ids():
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("SELECT user_id FROM subscribers WHERE is_active = 1")
    rows = c.fetchall()
    conn.close()
    ids = [str(r[0]) for r in rows]
    if str(ADMIN_ID) not in ids:
        ids.append(str(ADMIN_ID))
    return ids

def add_subscriber(user_id, days):
    expire = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO subscribers (user_id, expire_date, is_active) VALUES (?, ?, 1)", (user_id, expire))
    conn.commit()
    conn.close()
    return expire

def check_subscription(user_id):
    if str(user_id) == str(ADMIN_ID):
        return True
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("SELECT expire_date FROM subscribers WHERE user_id = ? AND is_active = 1", (user_id,))
    row = c.fetchone()
    conn.close()
    if not row:
        return False
    return row[0] >= datetime.now().strftime("%Y-%m-%d")

def is_valid_phone(text):
    return bool(re.match(r'^09\d{9}$', text.strip()))

def parse_addproduct(text):
    text = text.replace('/addproduct', '').strip()
    # پشتیبانی از ویرگول (,) و خط تیره و | به عنوان جداکننده
    if ',' in text or '،' in text:
        parts = [p.strip() for p in re.split(r'[,،]', text)]
    else:
        parts = [p.strip() for p in text.split('|')]
    return parts

# --- ربات ---
bot = Bot(token=TOKEN.strip().replace("\n", "").replace("\r", "").replace(" ", ""))
dp = Dispatcher()

# --- دستور /start ---
@dp.message(Command("start"))
async def start_handler(message: Message):
    user_id = message.from_user.id
    if not check_subscription(user_id):
        await message.answer("اشتراک شما فعال نیست. لطفاً با مدیر تماس بگیرید.")
        return
    products = get_products()
    if not products:
        await message.answer(f"سلام! به ربات «{BUSINESS_NAME}» خوش آمدید. 👋\nفعلاً محصولی برای سفارش موجود نیست. لطفاً بعداً مراجعه کنید. 🙏")
        return
    save_user_state(user_id, {'step': 'waiting_for_product'})
    text = f"سلام! به ربات «{BUSINESS_NAME}» خوش آمدید. 👋\n\n"
    text += "لطفاً کد محصول مورد نظر را از لیست زیر بفرستید:\n\n"
    for code, name, price, stock in products:
        text += f"🔹 [{code}] {name} - {price} تومان (موجودی: {stock})\n"
    text += "\nبرای لغو، /cancel را بزنید. برای سوالات رایج /faq"
    await message.answer(text)

# --- دستور /cancel ---
@dp.message(Command("cancel"))
async def cancel_handler(message: Message):
    delete_user_state(message.from_user.id)
    await message.answer("سفارش لغو شد. برای شروع دوباره /start را بزنید.")

# --- FAQ ---
@dp.message(Command("faq"))
async def faq_handler(message: Message):
    faqs = get_faqs()
    if not faqs:
        await message.answer("فعلاً سوال رایجی ثبت نشده.")
        return
    text = "❓ سوالات رایج:\n\n"
    for fid, q, a in faqs:
        text += f"🔸 {q}\n↪ {a}\n\n"
    await message.answer(text)

@dp.message(Command("addfaq"))
async def addfaq_handler(message: Message):
    if str(message.from_user.id) not in get_admin_ids():
        await message.answer("شما دسترسی به این دستور ندارید.")
        return
    text = message.text.replace('/addfaq', '').strip()
    parts = [p.strip() for p in re.split(r'[,،]', text)]
    if len(parts) < 2:
        await message.answer("فرمت: /addfaq سوال, جواب\nمثال: /addfaq ارسال چقدر طول میکشد؟, ۳ روز کاری")
        return
    add_faq(parts[0], parts[1])
    await message.answer("✅ سوال/جواب اضافه شد.")

@dp.message(Command("delfaq"))
async def delfaq_handler(message: Message):
    if str(message.from_user.id) not in get_admin_ids():
        await message.answer("شما دسترسی به این دستور ندارید.")
        return
    faq_id = message.text.replace('/delfaq', '').strip()
    if not faq_id.isdigit():
        await message.answer("فرمت: /delfaq شماره_سوال\nبرای دیدن شماره‌ها /faq")
        return
    delete_faq(int(faq_id))
    await message.answer(f"✅ سوال شماره {faq_id} حذف شد.")

# --- راهنمای مدیر (همه دستورها + توضیح) ---
@dp.message(Command("helpadmin"))
async def helpadmin_handler(message: Message):
    if str(message.from_user.id) not in get_admin_ids():
        await message.answer("شما دسترسی به این دستور ندارید.")
        return
    text = (
        "📖 راهنمای کامل مدیر:\n\n"
        "🔹 /start — شروع فرآیند سفارش برای مشتری\n"
        "🔹 /cancel — لغو سفارش در حال انجام\n"
        "🔹 /faq — نمایش سوالات رایج (برای مشتری و مدیر)\n"
        "🔹 /addfaq سوال, جواب — افزودن سوال رایج جدید\n"
        "🔹 /delfaq شماره — حذف سوال رایج\n"
        "🔹 /addproduct کد, نام, قیمت, موجودی — افزودن محصول (با ویرگول)\n"
        "    مثال: /addproduct A1001, پیراهن, 250000, 5\n"
        "🔹 /products — لیست همه محصولات و موجودی\n"
        "🔹 /delproduct کد — حذف محصول\n"
        "🔹 /editstock کد, موجودی — تغییر موجودی محصول\n"
        "    مثال: /editstock A1001, 20\n"
        "🔹 /orders — ۲۰ سفارش اخیر\n"
        "🔹 /pending — سفارش‌های تایید نشده\n"
        "🔹 /orders_date YYYY-MM-DD — سفارش‌های یک تاریخ\n"
        "    مثال: /orders_date 1405-07-22\n"
        "🔹 /orders_range YYYY-MM-DD YYYY-MM-DD — سفارش‌های یک بازه\n"
        "    مثال: /orders_range 1405-07-01 1405-07-30\n"
        "🔹 /track شماره_سفارش — جستجوی یک سفارش (مشتری و مدیر)\n"
        "🔹 /addsub آیدی, روز — فعال‌سازی اشتراک برای مدیر جدید\n"
        "    مثال: /addsub 12345678, 30\n"
    )
    await message.answer(text)

# --- track ---
@dp.message(Command("track"))
async def track_handler(message: Message):
    text = message.text.replace('/track', '').strip()
    try:
        order_id = int(text)
    except ValueError:
        await message.answer("فرمت: /track شماره_سفارش")
        return
    order = get_order(order_id)
    if not order:
        await message.answer("سفارشی با این شماره پیدا نشد.")
        return
    status_map = {'pending': 'در انتظار تایید', 'approved': 'تایید شده', 'rejected': 'رد شده'}
    await message.answer(
        f"🆔 سفارش: {order[0]}\n"
        f"🛍 محصول: {order[5]} ({order[6]}) × {order[7]}\n"
        f"💰 مبلغ: {order[8]} تومان\n"
        f"📌 وضعیت: {status_map.get(order[9], order[9])}\n"
        f"📮 کد پیگیری: {order[10] or 'ثبت نشده'}\n"
        f"📅 تاریخ: {order[11]}"
    )

# --- orders ---
@dp.message(Command("orders"))
async def orders_handler(message: Message):
    if str(message.from_user.id) not in get_admin_ids():
        await message.answer("شما دسترسی به این دستور ندارید.")
        return
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("SELECT id, name, phone, address, product, product_code, quantity, total_price, status, tracking_code, created_at FROM orders ORDER BY id DESC LIMIT 20")
    orders_list = c.fetchall()
    conn.close()
    if not orders_list:
        await message.answer("هیچ سفارشی ثبت نشده.")
        return
    text = "📋 لیست سفارش‌های اخیر:\n\n"
    for o in orders_list:
        text += (f"🆔 {o[0]} | 👤 {o[1]} | 📞 {o[2]} | 📍 {o[3]}\n"
                 f"🛍 {o[4]} ({o[5]}) × {o[6]} | 💰 {o[7]} تومان | وضعیت: {o[8]}\n"
                 f"📮 کد پیگیری: {o[9] or 'ثبت نشده'} | 📅 {o[10]}\n\n")
    await message.answer(text)

# --- pending ---
@dp.message(Command("pending"))
async def pending_handler(message: Message):
    if str(message.from_user.id) not in get_admin_ids():
        await message.answer("شما دسترسی به این دستور ندارید.")
        return
    orders_list = get_pending_orders()
    if not orders_list:
        await message.answer("سفارش تایید نشده‌ای وجود ندارد.")
        return
    text = "⏳ سفارش‌های تایید نشده:\n\n"
    for o in orders_list:
        text += (f"🆔 {o[0]} | 👤 {o[1]} | 📞 {o[2]}\n"
                 f"🛍 {o[4]} ({o[5]}) × {o[6]} | 💰 {o[7]} تومان\n"
                 f"📮 کد پیگیری: {o[9] or 'ثبت نشده'} | 📅 {o[10]}\n\n")
    await message.answer(text)

# --- orders_date ---
@dp.message(Command("orders_date"))
async def orders_date_handler(message: Message):
    if str(message.from_user.id) not in get_admin_ids():
        await message.answer("شما دسترسی به این دستور ندارید.")
        return
    date_str = message.text.replace('/orders_date', '').strip()
    if not re.match(r'^\d{4}-\d{2}-\d{2}$', date_str):
        await message.answer("فرمت: /orders_date YYYY-MM-DD\nمثال: /orders_date 1405-07-22")
        return
    orders_list = get_orders_by_date(date_str)
    if not orders_list:
        await message.answer(f"سفارشی در تاریخ {date_str} ثبت نشده.")
        return
    text = f"📅 سفارش‌های تاریخ {date_str}:\n\n"
    for o in orders_list:
        text += (f"🆔 {o[0]} | 👤 {o[1]} | 📞 {o[2]}\n"
                 f"🛍 {o[4]} ({o[5]}) × {o[6]} | 💰 {o[7]} تومان | وضعیت: {o[8]}\n"
                 f"📮 کد پیگیری: {o[9] or 'ثبت نشده'}\n\n")
    await message.answer(text)

# --- orders_range ---
@dp.message(Command("orders_range"))
async def orders_range_handler(message: Message):
    if str(message.from_user.id) not in get_admin_ids():
        await message.answer("شما دسترسی به این دستور ندارید.")
        return
    text = message.text.replace('/orders_range', '').strip()
    parts = text.split()
    if len(parts) < 2 or not all(re.match(r'^\d{4}-\d{2}-\d{2}$', p) for p in parts[:2]):
        await message.answer("فرمت: /orders_range YYYY-MM-DD YYYY-MM-DD\nمثال: /orders_range 1405-07-01 1405-07-30")
        return
    orders_list = get_orders_by_range(parts[0], parts[1])
    if not orders_list:
        await message.answer(f"سفارشی در بازه {parts[0]} تا {parts[1]} ثبت نشده.")
        return
    text = f"📅 سفارش‌های {parts[0]} تا {parts[1]}:\n\n"
    for o in orders_list:
        text += (f"🆔 {o[0]} | 👤 {o[1]} | 📞 {o[2]}\n"
                 f"🛍 {o[4]} ({o[5]}) × {o[6]} | 💰 {o[7]} تومان | وضعیت: {o[8]}\n"
                 f"📮 کد پیگیری: {o[9] or 'ثبت نشده'} | 📅 {o[10]}\n\n")
    await message.answer(text)

# --- addproduct ---
@dp.message(Command("addproduct"))
async def addproduct_handler(message: Message):
    if str(message.from_user.id) not in get_admin_ids():
        await message.answer("شما دسترسی به این دستور ندارید.")
        return
    parts = parse_addproduct(message.text)
    if len(parts) < 3:
        await message.answer(
            "فرمت درست (با ویرگول):\n/addproduct کد, نام, قیمت, موجودی\n"
            "مثال: /addproduct A1001, پیراهن, 250000, 5"
        )
        return
    code, name, price = parts[0], parts[1], parts[2]
    try:
        stock = int(parts[3]) if len(parts) > 3 else 1
    except ValueError:
        stock = 1
    if add_product(code, name, price, stock):
        await message.answer(f"✅ محصول «{name}» با کد {code} اضافه شد.")
    else:
        await message.answer(f"❌ محصولی با کد {code} قبلاً ثبت شده.")

# --- products ---
@dp.message(Command("products"))
async def products_handler(message: Message):
    if str(message.from_user.id) not in get_admin_ids():
        await message.answer("شما دسترسی به این دستور ندارید.")
        return
    products = get_all_products()
    if not products:
        await message.answer("هیچ محصولی ثبت نشده.")
        return
    text = "📦 لیست محصولات:\n\n"
    for code, name, price, stock in products:
        text += f"🔹 [{code}] {name} | {price} تومان | موجودی: {stock}\n"
    await message.answer(text)

# --- delproduct ---
@dp.message(Command("delproduct"))
async def delproduct_handler(message: Message):
    if str(message.from_user.id) not in get_admin_ids():
        await message.answer("شما دسترسی به این دستور ندارید.")
        return
    code = message.text.replace('/delproduct', '').strip()
    if not code:
        await message.answer("فرمت: /delproduct کد_محصول")
        return
    delete_product(code)
    await message.answer(f"✅ محصول با کد {code} حذف شد.")

# --- editstock ---
@dp.message(Command("editstock"))
async def editstock_handler(message: Message):
    if str(message.from_user.id) not in get_admin_ids():
        await message.answer("شما دسترسی به این دستور ندارید.")
        return
    text = message.text.replace('/editstock', '').strip()
    parts = [p.strip() for p in re.split(r'[,،|]', text)]
    if len(parts) < 2:
        await message.answer("فرمت: /editstock کد_محصول, موجودی_جدید\nمثال: /editstock A1001, 20")
        return
    code, new_stock = parts[0], int(parts[1])
    update_stock(code, new_stock)
    await message.answer(f"✅ موجودی محصول {code} به {new_stock} تغییر یافت.")

# --- addsub ---
@dp.message(Command("addsub"))
async def addsub_handler(message: Message):
    if str(message.from_user.id) != str(ADMIN_ID):
        await message.answer("فقط مدیر اصلی می‌تواند اشتراک اضافه کند.")
        return
    text = message.text.replace('/addsub', '').strip()
    parts = [p.strip() for p in re.split(r'[,،|]', text)]
    if len(parts) < 2:
        await message.answer("فرمت: /addsub آیدی_عددی, تعداد_روز")
        return
    user_id, days = int(parts[0]), int(parts[1])
    expire = add_subscriber(user_id, days)
    await message.answer(f"✅ اشتراک کاربر {user_id} تا تاریخ {expire} فعال شد.")

# --- هندلر اصلی ---
@dp.message()
async def handle_message(message: Message):
    if not message.text:
        return
    user_id = message.from_user.id
    user_data = get_user_state(user_id)

    if user_data and str(user_data.get('step', '')).startswith('waiting_for_tracking_'):
        order_id = int(user_data['step'].split('_')[-1])
        tracking_code = message.text.strip()
        update_tracking_code(order_id, tracking_code)
        order = get_order(order_id)
        if order:
            await bot.send_message(
                chat_id=order[1],
                text=f"📮 کد پیگیری سفارش شما برای «{order[5]} (کد {order[6]})»: {tracking_code}"
            )
        await message.answer(f"✅ کد پیگیری {tracking_code} برای سفارش {order_id} ثبت و برای مشتری ارسال شد.")
        delete_user_state(user_id)
        return

    if not user_data:
        await message.answer("برای ثبت سفارش، لطفاً دستور /start را بزنید.")
        return
    step = user_data.get('step')
    text = message.text.strip()

    if step == 'waiting_for_product':
        product = get_product_by_code(text)
        if not product:
            await message.answer("❌ محصولی با این کد موجود نیست. لطفاً کد را از لیست دوباره بررسی کنید.")
            return
        pcode, name, price, stock = product
        user_data.update({'product_code': pcode, 'product_name': name, 'product_price': price, 'stock': stock, 'step': 'waiting_for_quantity'})
        save_user_state(user_id, user_data)
        await message.answer(f"شما «{name}» (کد {pcode}) را انتخاب کردید. ✅\n\nچند عدد می‌خواهید؟ (حداکثر {stock} عدد)")

    elif step == 'waiting_for_quantity':
        try:
            qty = int(text)
            if qty < 1 or qty > user_data['stock']:
                raise ValueError
        except ValueError:
            await message.answer(f"لطفاً یک عدد بین ۱ تا {user_data['stock']} بفرستید.")
            return
        total = int(user_data['product_price']) * qty
        user_data.update({'quantity': qty, 'total_price': str(total), 'step': 'waiting_for_name'})
        save_user_state(user_id, user_data)
        customer = get_customer(user_id)
        if customer:
            await message.answer(
                f"تعداد {qty} عدد ثبت شد. 💰 قیمت کل: {total} تومان\n\n"
                f"اطلاعات قبلی شما پیدا شد:\n👤 {customer[0]}\n📞 {customer[1]}\n📍 {customer[2]}\n\n"
                f"آیا از همین اطلاعات استفاده می‌کنید؟ (بله / خیر)"
            )
            user_data.update({'step': 'waiting_for_confirm_customer'})
            save_user_state(user_id, user_data)
        else:
            await message.answer(f"تعداد {qty} عدد ثبت شد. 💰 قیمت کل: {total} تومان\n\nلطفاً نام و نام خانوادگی خودتون رو بنویسید:")

    elif step == 'waiting_for_confirm_customer':
        if text.strip() in ('بله', 'yes', 'آره'):
            customer = get_customer(user_id)
            user_data.update({'name': customer[0], 'phone': customer[1], 'address': customer[2], 'step': 'waiting_for_receipt'})
            save_user_state(user_id, user_data)
            await message.answer("✅ اطلاعات تایید شد.\n\nحالا لطفاً *متن رسید واریز* خود را ارسال کنید. 📝")
        else:
            user_data.update({'step': 'waiting_for_name'})
            save_user_state(user_id, user_data)
            await message.answer("لطفاً نام و نام خانوادگی خودتون رو بنویسید:")

    elif step == 'waiting_for_name':
        user_data.update({'name': text, 'step': 'waiting_for_phone'})
        save_user_state(user_id, user_data)
        await message.answer("ممنون! حالا شماره موبایل خودتون رو بنویسید (مثال: 09123456789):")

    elif step == 'waiting_for_phone':
        if not is_valid_phone(text):
            await message.answer("❌ شماره موبایل نامعتبر است. لطفاً شماره را به شکل ۱۱ رقمی و با ۰۹ شروع کنید (مثال: 09123456789).")
            return
        user_data.update({'phone': text, 'step': 'waiting_for_address'})
        save_user_state(user_id, user_data)
        await message.answer("عالی! حالا آدرس دقیق خودتون رو بنویسید:")

    elif step == 'waiting_for_address':
        user_data.update({'address': text, 'step': 'waiting_for_receipt'})
        save_user_state(user_id, user_data)
        await message.answer("✅ اطلاعات ثبت شد.\n\nحالا لطفاً *متن رسید واریز* خود را ارسال کنید. 📝\n(مثلاً وضعیت، تاریخ، مبلغ، کد پیگیری و ...)")

    elif step == 'waiting_for_receipt':
        username = message.from_user.username or "ندارد"
        order_id = save_order(user_id, username, user_data['name'], user_data['phone'], user_data['address'], user_data['product_name'], user_data['product_code'], user_data['quantity'], user_data['total_price'], text)
        save_customer(user_id, user_data['name'], user_data['phone'], user_data['address'])
        decrease_stock(user_data['product_code'], user_data['quantity'])
        await message.answer(
            f"✅ سفارش شما با موفقیت ثبت شد!\n\n"
            f"🆔 شماره سفارش: {order_id}\n"
            f"🛍 محصول: {user_data['product_name']} (کد {user_data['product_code']}) × {user_data['quantity']}\n"
            f"💰 مبلغ کل: {user_data['total_price']} تومان\n"
            f"👤 نام: {user_data['name']}\n"
            f"📞 تلفن: {user_data['phone']}\n"
            f"📍 آدرس: {user_data['address']}\n\n"
            f"رسید شما دریافت شد و پس از بررسی، سفارش تایید می‌شود."
        )
        admin_msg = (
            f"🔔 سفارش جدید ثبت شد!\n\n"
            f"🆔 شماره: {order_id}\n"
            f"🛍 محصول: {user_data['product_name']} | {user_data['product_code']} × {user_data['quantity']}\n"
            f"💰 مبلغ کل: {user_data['total_price']} تومان\n"
            f"👤 نام: {user_data['name']}\n"
            f"📞 تلفن: {user_data['phone']}\n"
            f"📍 آدرس: {user_data['address']}\n"
            f"🆔 شناسه کاربر: {user_id}\n"
            f"👤 نام کاربری: @{username}\n\n"
            f"📝 متن رسید:\n{text}"
        )
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ تایید سفارش", callback_data=f"approve_{order_id}")],
            [InlineKeyboardButton(text="❌ رد سفارش", callback_data=f"reject_{order_id}")],
            [InlineKeyboardButton(text="📮 ثبت کد پیگیری", callback_data=f"tracking_{order_id}")]
        ])
        try:
            await bot.send_message(chat_id=ADMIN_ID, text=admin_msg, reply_markup=keyboard)
        except Exception as e:
            print("خطا در ارسال به مدیر:", e)
        delete_user_state(user_id)

# --- callback ها ---
@dp.callback_query()
async def callback_handler(callback: CallbackQuery):
    data = callback.data
    user_id = callback.from_user.id

    if data.startswith("approve_"):
        order_id = int(data.split("_")[1])
        update_order_status(order_id, "approved")
        order = get_order(order_id)
        if order:
            await bot.send_message(chat_id=order[1], text=f"✅ سفارش شما با شماره {order_id} تایید شد.")
        await callback.answer("سفارش تایید شد.")

    elif data.startswith("reject_"):
        order_id = int(data.split("_")[1])
        update_order_status(order_id, "rejected")
        order = get_order(order_id)
        if order:
            await bot.send_message(chat_id=order[1], text=f"❌ سفارش شما با شماره {order_id} رد شد.")
        await callback.answer("سفارش رد شد.")

    elif data.startswith("tracking_"):
        order_id = int(data.split("_")[1])
        await callback.answer()
        # پیام ساده در سربرگ برای مدیر
        await bot.send_message(
            chat_id=user_id,
            text=f"📮 لطفاً کد پیگیری سفارش {order_id} (محصول: {get_order(order_id)[5] if get_order(order_id) else '?'}) را وارد کنید:"
        )
        save_user_state(user_id, {'step': f'waiting_for_tracking_{order_id}'})

# --- اجرا ---
async def main():
    init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
