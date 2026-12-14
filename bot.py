import sqlite3
import os
import re
from soroush_bot import Application, CommandHandler, MessageHandler, filters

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

def save_order(customer_id, username, name, phone, address, product_name, product_code, quantity, total_price):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("""INSERT INTO orders 
                 (customer_id, username, name, phone, address, product, product_code, quantity, total_price, status)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')""",
              (customer_id, username, name, phone, address, product_name, product_code, quantity, total_price))
    order_id = c.lastrowid
    conn.commit()
    conn.close()
    return order_id

def update_receipt(order_id, file_id):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("UPDATE orders SET receipt = ? WHERE id = ?", (file_id, order_id))
    conn.commit()
    conn.close()

def get_orders():
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("SELECT id, name, phone, address, product, product_code, quantity, total_price FROM orders ORDER BY id DESC LIMIT 20")
    rows = c.fetchall()
    conn.close()
    return rows

# --- توابع حافظه کاربر (دیتابیس) ---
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

def get_user_id(update):
    if hasattr(update, 'effective_user') and update.effective_user:
        return update.effective_user.id
    elif hasattr(update, 'from_user') and update.from_user:
        return update.from_user.id
    elif hasattr(update, 'sender_id') and update.sender_id:
        return update.sender_id
    elif hasattr(update.message, 'from_user') and update.message.from_user:
        return update.message.from_user.id
    return str(update.message.message_id)

def get_username(update):
    if hasattr(update, 'from_user') and update.from_user and update.from_user.username:
        return update.from_user.username
    elif hasattr(update, 'effective_user') and update.effective_user and update.effective_user.username:
        return update.effective_user.username
    elif hasattr(update.message, 'from_user') and update.message.from_user and update.message.from_user.username:
        return update.message.from_user.username
    return "ندارد"

def is_valid_phone(text):
    return bool(re.match(r'^09\d{9}$', text.strip()))

# --- دستورها ---
async def start(update, context):
    user_id = get_user_id(update)
    products = get_products()
    
    if not products:
        await update.message.reply_text("سلام! فعلاً محصولی برای سفارش موجود نیست. لطفاً بعداً مراجعه کنید. 🙏")
        return
    
    save_user_state(user_id, {'step': 'waiting_for_product'})
    
    text = "سلام! به ربات ثبت سفارش خوش آمدید. 👋\n\n"
    text += "لطفاً کد محصول مورد نظر را از لیست زیر بفرستید:\n\n"
    for code, name, price, stock in products:
        text += f"🔹 [{code}] {name} - {price} تومان (موجودی: {stock})\n"
    
    await update.message.reply_text(text)

async def cancel(update, context):
    user_id = get_user_id(update)
    delete_user_state(user_id)
    await update.message.reply_text("سفارش لغو شد. برای شروع دوباره /start را بزنید.")

async def orders(update, context):
    user_id = get_user_id(update)
    if str(user_id) != str(ADMIN_ID):
        await update.message.reply_text("شما دسترسی به این دستور ندارید.")
        return
    
    orders_list = get_orders()
    if not orders_list:
        await update.message.reply_text("هیچ سفارشی ثبت نشده.")
        return
    
    text = "📋 لیست سفارش‌های اخیر:\n\n"
    for o in orders_list:
        text += (f"🆔 {o[0]} | 👤 {o[1]} | 📞 {o[2]} | 📍 {o[3]}\n"
                 f"🛍 {o[4]} ({o[5]}) × {o[6]} | 💰 {o[7]} تومان\n\n")
    
    await update.message.reply_text(text)

async def addproduct(update, context):
    user_id = get_user_id(update)
    if str(user_id) != str(ADMIN_ID):
        await update.message.reply_text("شما دسترسی به این دستور ندارید.")
        return
    
    text = update.message.text.replace('/addproduct', '').strip()
    parts = [p.strip() for p in text.split('|')]
    
    if len(parts) < 3:
        await update.message.reply_text(
            "فرمت درست:\n/addproduct کد | نام | قیمت | موجودی\n"
            "مثال: /addproduct A1001 | پیراهن | 250000 | 5"
        )
        return
    
    code = parts[0]
    name = parts[1]
    price = parts[2]
    stock = int(parts[3]) if len(parts) > 3 else 1
    
    if add_product(code, name, price, stock):
        await update.message.reply_text(f"✅ محصول «{name}» با کد {code} اضافه شد.")
    else:
        await update.message.reply_text(f"❌ محصولی با کد {code} قبلاً ثبت شده.")

# --- هندلر اصلی پیام‌ها (متن + عکس) ---
async def handle_message(update, context):
    user_id = get_user_id(update)
    
    # بررسی اینکه آیا پیام عکس دارد یا نه
    has_photo = False
    file_id = None
    
    if hasattr(update.message, 'photo') and update.message.photo:
        has_photo = True
        try:
            file_id = update.message.photo[-1].file_id
        except:
            try:
                file_id = update.message.photo.file_id
            except:
                file_id = None
    elif hasattr(update.message, 'document') and update.message.document:
        has_photo = True
        file_id = getattr(update.message.document, 'file_id', None)
    
    user_data = get_user_state(user_id)
    
    # اگر عکس بود و توی مرحله انتظار رسید بودیم
    if has_photo and user_data and user_data.get('step') == 'waiting_for_receipt':
        if not file_id:
            await update.message.reply_text("عکس دریافت شد اما قابل پردازش نیست. لطفاً دوباره بفرستید.")
            return
        
        username = get_username(update)
        order_id = save_order(
            user_id, username, user_data['name'], user_data['phone'],
            user_data['address'], user_data['product_name'], user_data['product_code'],
            user_data['quantity'], user_data['total_price']
        )
        update_receipt(order_id, file_id)
        decrease_stock(user_data['product_code'], user_data['quantity'])
        
        await update.message.reply_text(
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
            f"👤 نام کاربری: @{username if username != 'ندارد' else 'ندارد'}"
        )
        try:
            await context.bot.send_message(chat_id=ADMIN_ID, text=admin_msg)
            await context.bot.send_photo(chat_id=ADMIN_ID, photo=file_id, caption="📸 رسید واریز")
        except Exception as e:
            print("خطا در ارسال به مدیر:", e)
        
        delete_user_state(user_id)
        return
    
    # اگر عکس بود ولی مرحله‌ش درست نبود
    if has_photo:
        await update.message.reply_text("عکس دریافت شد، اما در این مرحله نیازی به عکس نیست.")
        return
    
    # از اینجا به بعد فقط پیام متنی است
    text = getattr(update.message, 'text', None)
    if not text:
        return
    
    if not user_data:
        await update.message.reply_text("برای ثبت سفارش، لطفاً دستور /start را بزنید.")
        return

    step = user_data.get('step')

    if step == 'waiting_for_product':
        code = text.strip()
        product = get_product_by_code(code)
        if not product:
            await update.message.reply_text("❌ محصولی با این کد موجود نیست. لطفاً کد را از لیست دوباره بررسی کنید.")
            return
        pcode, name, price, stock = product
        user_data.update({
            'product_code': pcode, 'product_name': name,
            'product_price': price, 'stock': stock,
            'step': 'waiting_for_quantity'
        })
        save_user_state(user_id, user_data)
        await update.message.reply_text(f"شما «{name}» (کد {pcode}) را انتخاب کردید. ✅\n\nچند عدد می‌خواهید؟ (حداکثر {stock} عدد)")
    
    elif step == 'waiting_for_quantity':
        try:
            qty = int(text.strip())
            if qty < 1 or qty > user_data['stock']:
                raise ValueError
        except ValueError:
            await update.message.reply_text(f"لطفاً یک عدد بین ۱ تا {user_data['stock']} بفرستید.")
            return
        total = int(user_data['product_price']) * qty
        user_data.update({
            'quantity': qty, 'total_price': str(total),
            'step': 'waiting_for_name'
        })
        save_user_state(user_id, user_data)
        await update.message.reply_text(f"تعداد {qty} عدد ثبت شد. 💰 قیمت کل: {total} تومان\n\nلطفاً نام و نام خانوادگی خودتون رو بنویسید:")
    
    elif step == 'waiting_for_name':
        user_data.update({'name': text, 'step': 'waiting_for_phone'})
        save_user_state(user_id, user_data)
        await update.message.reply_text("ممنون! حالا شماره موبایل خودتون رو بنویسید (مثال: 09123456789):")
    
    elif step == 'waiting_for_phone':
        if not is_valid_phone(text):
            await update.message.reply_text("❌ شماره موبایل نامعتبر است. لطفاً شماره را به شکل ۱۱ رقمی و با ۰۹ شروع کنید (مثال: 09123456789).")
            return
        user_data.update({'phone': text.strip(), 'step': 'waiting_for_address'})
        save_user_state(user_id, user_data)
        await update.message.reply_text("عالی! حالا آدرس دقیق خودتون رو بنویسید:")
    
    elif step == 'waiting_for_address':
        user_data.update({'address': text, 'step': 'waiting_for_receipt'})
        save_user_state(user_id, user_data)
        await update.message.reply_text("✅ اطلاعات ثبت شد.\n\nحالا لطفاً عکس رسید واریز خود را ارسال کنید. 📸")

def main():
    init_db()
    app = Application(TOKEN)
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CommandHandler("orders", orders))
    app.add_handler(CommandHandler("addproduct", addproduct))
    # هندلر عمومی بدون فیلتر - همه پیام‌ها رو می‌گیره
    app.add_handler(MessageHandler(handle_message))
    app.run_polling()

if __name__ == "__main__":
    main()
