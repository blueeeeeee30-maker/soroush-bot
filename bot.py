import sqlite3
import os
import re
from aiosplus import Bot, Dispatcher, State, StatesGroup
from aiosplus.filters import Command, StateFilter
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

# --- FSM States ---
class OrderForm(StatesGroup):
    product = State()
    quantity = State()
    name = State()
    phone = State()
    address = State()
    receipt = State()

# --- ربات و دیسپچر ---
bot = Bot(token=TOKEN)
dp = Dispatcher()

def is_valid_phone(text):
    return bool(re.match(r'^09\d{9}$', text.strip()))

# --- دستور /start ---
@dp.message(Command("start"))
async def start_handler(message: Message):
    products = get_products()
    if not products:
        await message.answer("سلام! فعلاً محصولی برای سفارش موجود نیست. لطفاً بعداً مراجعه کنید. 🙏")
        return
    
    text = "سلام! به ربات ثبت سفارش خوش آمدید. 👋\n\n"
    text += "لطفاً کد محصول مورد نظر را از لیست زیر بفرستید:\n\n"
    for code, name, price, stock in products:
        text += f"🔹 [{code}] {name} - {price} تومان (موجودی: {stock})\n"
    
    await message.answer(text)
    await dp.fsm.set_state(message.from_user.id, OrderForm.product)

# --- دستور /cancel ---
@dp.message(Command("cancel"))
async def cancel_handler(message: Message):
    await dp.fsm.clear_state(message.from_user.id)
    await message.answer("سفارش لغو شد. برای شروع دوباره /start را بزنید.")

# --- دستور /orders (فقط مدیر) ---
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

# --- دستور /addproduct (فقط مدیر) ---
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

# --- مرحله انتخاب محصول ---
@dp.message(StateFilter(OrderForm.product))
async def product_handler(message: Message):
    code = message.text.strip()
    product = get_product_by_code(code)
    
    if not product:
        await message.answer("❌ محصولی با این کد موجود نیست. لطفاً کد را از لیست دوباره بررسی کنید.")
        return
    
    pcode, name, price, stock = product
    await dp.fsm.update_data(message.from_user.id, {
        'product_code': pcode, 'product_name': name,
        'product_price': price, 'stock': stock
    })
    
    await message.answer(f"شما «{name}» (کد {pcode}) را انتخاب کردید. ✅\n\nچند عدد می‌خواهید؟ (حداکثر {stock} عدد)")
    await dp.fsm.set_state(message.from_user.id, OrderForm.quantity)

# --- مرحله تعداد ---
@dp.message(StateFilter(OrderForm.quantity))
async def quantity_handler(message: Message):
    data = await dp.fsm.get_data(message.from_user.id)
    try:
        qty = int(message.text.strip())
        if qty < 1 or qty > data['stock']:
            raise ValueError
    except ValueError:
        await message.answer(f"لطفاً یک عدد بین ۱ تا {data['stock']} بفرستید.")
        return
    
    total = int(data['product_price']) * qty
    await dp.fsm.update_data(message.from_user.id, {'quantity': qty, 'total_price': str(total)})
    
    await message.answer(
        f"تعداد {qty} عدد ثبت شد. 💰 قیمت کل: {total} تومان\n\n"
        f"لطفاً نام و نام خانوادگی خودتون رو بنویسید:"
    )
    await dp.fsm.set_state(message.from_user.id, OrderForm.name)

# --- مرحله نام ---
@dp.message(StateFilter(OrderForm.name))
async def name_handler(message: Message):
    await dp.fsm.update_data(message.from_user.id, {'name': message.text})
    await message.answer("ممنون! حالا شماره موبایل خودتون رو بنویسید (مثال: 09123456789):")
    await dp.fsm.set_state(message.from_user.id, OrderForm.phone)

# --- مرحله شماره تلفن ---
@dp.message(StateFilter(OrderForm.phone))
async def phone_handler(message: Message):
    if not is_valid_phone(message.text):
        await message.answer("❌ شماره موبایل نامعتبر است. لطفاً شماره را به شکل ۱۱ رقمی و با ۰۹ شروع کنید (مثال: 09123456789).")
        return
    
    await dp.fsm.update_data(message.from_user.id, {'phone': message.text.strip()})
    await message.answer("عالی! حالا آدرس دقیق خودتون رو بنویسید:")
    await dp.fsm.set_state(message.from_user.id, OrderForm.address)

# --- مرحله آدرس ---
@dp.message(StateFilter(OrderForm.address))
async def address_handler(message: Message):
    await dp.fsm.update_data(message.from_user.id, {'address': message.text})
    await message.answer(
        "✅ اطلاعات ثبت شد.\n\n"
        "حالا لطفاً *متن رسید واریز* خود را ارسال کنید. 📝\n"
        "(مثلاً وضعیت، تاریخ، مبلغ، کد پیگیری و ...)"
    )
    await dp.fsm.set_state(message.from_user.id, OrderForm.receipt)

# --- مرحله رسید (متن) ---
@dp.message(StateFilter(OrderForm.receipt))
async def receipt_handler(message: Message):
    data = await dp.fsm.get_data(message.from_user.id)
    username = message.from_user.username or "ندارد"
    
    order_id = save_order(
        message.from_user.id, username, data['name'], data['phone'],
        data['address'], data['product_name'], data['product_code'],
        data['quantity'], data['total_price'], message.text
    )
    decrease_stock(data['product_code'], data['quantity'])
    
    await message.answer(
        f"✅ سفارش شما با موفقیت ثبت شد!\n\n"
        f"🆔 شماره سفارش: {order_id}\n"
        f"🛍 محصول: {data['product_name']} (کد {data['product_code']}) × {data['quantity']}\n"
        f"💰 مبلغ کل: {data['total_price']} تومان\n"
        f"👤 نام: {data['name']}\n"
        f"📞 تلفن: {data['phone']}\n"
        f"📍 آدرس: {data['address']}\n\n"
        f"رسید شما دریافت شد و پس از بررسی، سفارش تایید می‌شود."
    )
    
    admin_msg = (
        f"🔔 سفارش جدید ثبت شد!\n\n"
        f"🆔 شماره: {order_id}\n"
        f"🛍 محصول: {data['product_name']} (کد {data['product_code']}) × {data['quantity']}\n"
        f"💰 مبلغ کل: {data['total_price']} تومان\n"
        f"👤 نام: {data['name']}\n"
        f"📞 تلفن: {data['phone']}\n"
        f"📍 آدرس: {data['address']}\n"
        f"🆔 شناسه کاربر: {message.from_user.id}\n"
        f"👤 نام کاربری: @{username}\n\n"
        f"📝 متن رسید:\n{message.text}"
    )
    try:
        await bot.send_message(chat_id=ADMIN_ID, text=admin_msg)
    except Exception as e:
        print("خطا در ارسال به مدیر:", e)
    
    await dp.fsm.clear_state(message.from_user.id)

# --- اجرا ---
async def main():
    init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
