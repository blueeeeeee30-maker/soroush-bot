import sqlite3
import os
import re
from aiosplus import Bot, Dispatcher
from aiosplus.filters import Command
from aiosplus.types import Message

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = 21027552

# --- دیتابیس ---
def init_db():
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS orders
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  customer_id INTEGER, username TEXT, name TEXT, phone TEXT,
                  address TEXT, product TEXT, product_code TEXT,
                  quantity INTEGER, total_price TEXT,
                  receipt TEXT, status TEXT DEFAULT 'pending')''')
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

def get_product_by_code(code):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("SELECT code, name, price, stock FROM products WHERE code = ? AND stock > 0", (code,))
    row = c.fetchone()
    conn.close()
    return row

def decrease_stock(code, qty):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("UPDATE products SET stock = stock - ? WHERE code = ? AND stock >= ?", (qty, code, qty))
    conn.commit()
    conn.close()

def save_order(customer_id, username, name, phone, address, product_name, product_code, quantity, total_price, receipt):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("""INSERT INTO orders 
                 (customer_id, username, name, phone, address, product, product_code, quantity, total_price, receipt, status)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')""",
              (customer_id, username, name, phone, address, product_name, product_code, quantity, total_price, receipt))
    order_id = c.lastrowid
    conn.commit()
    conn.close()
    return order_id

# --- حافظه کاربر (دیتابیس) ---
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

def is_valid_phone(text):
    return bool(re.match(r'^09\d{9}$', text.strip()))

# --- ربات و دیسپچر ---
bot = Bot(token=TOKEN.strip().replace("\n", "").replace("\r", "").replace(" ", ""))
dp = Dispatcher()

# --- دستور /start ---
@dp.message(Command("start"))
async def start_handler(message: Message):
    user_id = message.from_user.id
    products = get_products()
    if not products:
        await message.answer("سلام! فعلاً محصولی برای سفارش موجود نیست. لطفاً بعداً مراجعه کنید. 🙏")
        return
    
    save_user_state(user_id, {'step': 'waiting_for_product'})
    
    text = "سلام! به ربات ثبت سفارش خوش آمدید. 👋\n\n"
    text += "لطفاً کد محصول مورد نظر را از لیست زیر بفرستید:\n\n"
    for code, name, price, stock in products:
        text += f"🔹 [{code}] {name} - {price} تومان (موجودی: {stock})\n"
    
    await message.answer(text)

# --- دستور /cancel ---
@dp.message(Command("cancel"))
async def cancel_handler(message: Message):
    delete_user_state(message.from_user.id)
    await message.answer("سفارش لغو شد. برای شروع دوباره /start را بزنید.")

# --- دستور /orders ---
@dp.message(Command("orders"))
async def orders_handler(message: Message):
    if str(message.from_user.id) != str(ADMIN_ID):
        await message.answer("شما دسترسی به این دستور ندارید.")
        return
    
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("SELECT id, name, phone, address, product, product_code, quantity, total_price FROM orders ORDER BY id DESC LIMIT 20")
    orders_list = c.fetchall()
    conn.close()
    
    if not orders_list:
        await message.answer("هیچ سفارشی ثبت نشده.")
        return
    
    text = "📋 لیست سفارش‌های اخیر:\n\n"
    for o in orders_list:
        text += (f"🆔 {o[0]} | 👤 {o[1]} | 📞 {o[2]} | 📍 {o[3]}\n"
                 f"🛍 {o[4]} ({o[5]}) × {o[6]} | 💰 {o[7]} تومان\n\n")
    
    await message.answer(text)

# --- دستور /addproduct ---
@dp.message(Command("addproduct"))
async def addproduct_handler(message: Message):
    if str(message.from_user.id) != str(ADMIN_ID):
        await message.answer("شما دسترسی به این دستور ندارید.")
        return
    
    text = message.text.replace('/addproduct', '').strip()
    parts = [p.strip() for p in text.split('|')]
    
    if len(parts) < 3:
        await message.answer(
            "فرمت درست:\n/addproduct کد | نام | قیمت | موجودی\n"
            "مثال: /addproduct A1001 | پیراهن | 250000 | 5"
        )
        return
    
    code = parts[0]
    name = parts[1]
    price = parts[2]
    stock = int(parts[3]) if len(parts) > 3 else 1
    
    if add_product(code, name, price, stock):
        await message.answer(f"✅ محصول «{name}» با کد {code} اضافه شد.")
    else:
        await message.answer(f"❌ محصولی با کد {code} قبلاً ثبت شده.")

# --- هندلر اصلی پیام‌ها ---
@dp.message()
async def handle_message(message: Message):
    if not message.text:
        return
    
    user_id = message.from_user.id
    user_data = get_user_state(user_id)
    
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
        user_data.update({
            'product_code': pcode, 'product_name': name,
            'product_price': price, 'stock': stock,
            'step': 'waiting_for_quantity'
        })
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
        user_data.update({
            'quantity': qty, 'total_price': str(total),
            'step': 'waiting_for_name'
        })
        save_user_state(user_id, user_data)
        await message.answer(f"تعداد {qty} عدد ثبت شد. 💰 قیمت کل: {total} تومان\n\nلطفاً نام و نام خانوادگی خودتون رو بنویسید:")
    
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
        await message.answer(
            "✅ اطلاعات ثبت شد.\n\n"
            "حالا لطفاً *متن رسید واریز* خود را ارسال کنید. 📝\n"
            "(مثلاً وضعیت، تاریخ، مبلغ، کد پیگیری و ...)"
        )
    
    elif step == 'waiting_for_receipt':
        username = message.from_user.username or "ندارد"
        order_id = save_order(
            user_id, username, user_data['name'], user_data['phone'],
            user_data['address'], user_data['product_name'], user_data['product_code'],
            user_data['quantity'], user_data['total_price'], text
        )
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
            f"🛍 محصول: {user_data['product_name']} (کد {user_data['product_code']}) × {user_data['quantity']}\n"
            f"💰 مبلغ کل: {user_data['total_price']} تومان\n"
            f"👤 نام: {user_data['name']}\n"
            f"📞 تلفن: {user_data['phone']}\n"
            f"📍 آدرس: {user_data['address']}\n"
            f"🆔 شناسه کاربر: {user_id}\n"
            f"👤 نام کاربری: @{username}\n\n"
            f"📝 متن رسید:\n{text}"
        )
        try:
            await bot.send_message(chat_id=ADMIN_ID, text=admin_msg)
        except Exception as e:
            print("خطا در ارسال به مدیر:", e)
        
        delete_user_state(user_id)

# --- اجرا ---
async def main():
    init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
