import sqlite3
import os
from soroush_bot import Application, CommandHandler, MessageHandler, filters

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = 21027552

# --- دیتابیس ---
def init_db():
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS orders
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  customer_id INTEGER, name TEXT, phone TEXT,
                  address TEXT, product TEXT, product_code TEXT,
                  status TEXT DEFAULT 'pending')''')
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

def decrease_stock(code):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("UPDATE products SET stock = stock - 1 WHERE code = ? AND stock > 0", (code,))
    conn.commit()
    conn.close()

def save_order(customer_id, name, phone, address, product_name, product_code):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("INSERT INTO orders (customer_id, name, phone, address, product, product_code) VALUES (?, ?, ?, ?, ?, ?)",
              (customer_id, name, phone, address, product_name, product_code))
    order_id = c.lastrowid
    conn.commit()
    conn.close()
    return order_id

def get_orders():
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("SELECT id, name, phone, address, product, product_code FROM orders ORDER BY id DESC LIMIT 20")
    rows = c.fetchall()
    conn.close()
    return rows

# --- حافظه ---
user_states = {}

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

# --- دستورها ---
async def start(update, context):
    user_id = get_user_id(update)
    products = get_products()
    
    if not products:
        await update.message.reply_text("سلام! فعلاً محصولی برای سفارش موجود نیست. لطفاً بعداً مراجعه کنید. 🙏")
        return
    
    user_states[user_id] = {'step': 'waiting_for_product'}
    
    text = "سلام! به ربات ثبت سفارش خوش آمدید. 👋\n\n"
    text += "لطفاً کد محصول مورد نظر را از لیست زیر بفرستید:\n\n"
    for code, name, price, stock in products:
        text += f"🔹 [{code}] {name} - {price} تومان (موجودی: {stock})\n"
    
    await update.message.reply_text(text)

async def cancel(update, context):
    user_id = get_user_id(update)
    user_states.pop(user_id, None)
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
        text += f"🆔 {o[0]} | 👤 {o[1]} | 📞 {o[2]} | 📍 {o[3]} | 🛍 {o[4]} ({o[5]})\n"
    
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

# --- هندلر پیام‌ها ---
async def handle_message(update, context):
    user_id = get_user_id(update)
    text = update.message.text
    user_data = user_states.get(user_id)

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
        user_data['product_code'] = pcode
        user_data['product_name'] = name
        user_data['product_price'] = price
        user_data['step'] = 'waiting_for_name'
        
        await update.message.reply_text(f"شما «{name}» (کد {pcode}) را انتخاب کردید. ✅\n\nلطفاً نام و نام خانوادگی خودتون رو بنویسید:")
    
    elif step == 'waiting_for_name':
        user_data['name'] = text
        user_data['step'] = 'waiting_for_phone'
        await update.message.reply_text("ممنون! حالا شماره تماس خودتون رو بنویسید:")
    
    elif step == 'waiting_for_phone':
        user_data['phone'] = text
        user_data['step'] = 'waiting_for_address'
        await update.message.reply_text("عالی! حالا آدرس دقیق خودتون رو بنویسید:")
    
    elif step == 'waiting_for_address':
        user_data['address'] = text
        
        decrease_stock(user_data['product_code'])
        
        order_id = save_order(user_id, user_data['name'], user_data['phone'],
                              user_data['address'], user_data['product_name'],
                              user_data['product_code'])
        
        await update.message.reply_text(
            f"✅ سفارش شما با موفقیت ثبت شد!\n\n"
            f"🛍 محصول: {user_data['product_name']} (کد {user_data['product_code']}) - {user_data['product_price']} تومان\n"
            f"👤 نام: {user_data['name']}\n"
            f"📞 تلفن: {user_data['phone']}\n"
            f"📍 آدرس: {user_data['address']}\n\n"
            f"همکاران ما به زودی با شما تماس می‌گیرند."
        )
        
        admin_msg = (
            f"🔔 سفارش جدید ثبت شد!\n\n"
            f"🆔 شماره: {order_id}\n"
            f"🛍 محصول: {user_data['product_name']} (کد {user_data['product_code']}) - {user_data['product_price']} تومان\n"
            f"👤 نام: {user_data['name']}\n"
            f"📞 تلفن: {user_data['phone']}\n"
            f"📍 آدرس: {user_data['address']}"
        )
        try:
            await context.bot.send_message(chat_id=ADMIN_ID, text=admin_msg)
        except Exception as e:
            print("خطا در ارسال به مدیر:", e)
        
        del user_states[user_id]

def main():
    init_db()
    app = Application(TOKEN)
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CommandHandler("orders", orders))
    app.add_handler(CommandHandler("addproduct", addproduct))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.run_polling()

if __name__ == "__main__":
    main()
