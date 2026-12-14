import sqlite3
import os
from soroush_bot import Application, CommandHandler, MessageHandler, filters

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = 21027552

# --- دیتابیس ---
def init_db():
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    # جدول سفارش‌ها
    c.execute('''CREATE TABLE IF NOT EXISTS orders
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  customer_id INTEGER, name TEXT, phone TEXT,
                  address TEXT, product TEXT, status TEXT DEFAULT 'pending')''')
    # جدول محصولات
    c.execute('''CREATE TABLE IF NOT EXISTS products
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT, price TEXT, stock INTEGER DEFAULT 1)''')
    conn.commit()
    conn.close()

def add_product(name, price, stock=1):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("INSERT INTO products (name, price, stock) VALUES (?, ?, ?)", (name, price, stock))
    conn.commit()
    conn.close()

def get_products():
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("SELECT id, name, price, stock FROM products WHERE stock > 0")
    rows = c.fetchall()
    conn.close()
    return rows

def decrease_stock(product_id):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("UPDATE products SET stock = stock - 1 WHERE id = ? AND stock > 0", (product_id,))
    conn.commit()
    conn.close()

def save_order(customer_id, name, phone, address, product):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("INSERT INTO orders (customer_id, name, phone, address, product) VALUES (?, ?, ?, ?, ?)",
              (customer_id, name, phone, address, product))
    order_id = c.lastrowid
    conn.commit()
    conn.close()
    return order_id

def get_orders():
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("SELECT id, name, phone, address, product FROM orders ORDER BY id DESC LIMIT 20")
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
    
    # ساخت لیست محصولات
    text = "سلام! به ربات ثبت سفارش خوش آمدید. 👋\n\n"
    text += "لطفاً محصول مورد نظر خود را از لیست زیر انتخاب کنید (شماره‌اش را بفرستید):\n\n"
    for i, (pid, name, price, stock) in enumerate(products, 1):
        text += f"{i}. {name} - {price} تومان (موجودی: {stock})\n"
    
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
        text += f"🆔 {o[0]} | 👤 {o[1]} | 📞 {o[2]} | 📍 {o[3]} | 🛍 {o[4]}\n"
    
    await update.message.reply_text(text)

async def addproduct(update, context):
    user_id = get_user_id(update)
    if str(user_id) != str(ADMIN_ID):
        await update.message.reply_text("شما دسترسی به این دستور ندارید.")
        return
    
    # فرمت: /addproduct اسم محصول | قیمت | موجودی
    text = update.message.text.replace('/addproduct', '').strip()
    parts = [p.strip() for p in text.split('|')]
    
    if len(parts) < 2:
        await update.message.reply_text("فرمت درست:\n/addproduct نام محصول | قیمت | موجودی\nمثال: /addproduct پیراهن | 250000 | 5")
        return
    
    name = parts[0]
    price = parts[1]
    stock = int(parts[2]) if len(parts) > 2 else 1
    
    add_product(name, price, stock)
    await update.message.reply_text(f"✅ محصول «{name}» با قیمت {price} و موجودی {stock} اضافه شد.")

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
        products = get_products()
        try:
            choice = int(text) - 1
            if choice < 0 or choice >= len(products):
                raise ValueError
        except ValueError:
            await update.message.reply_text("لطفاً فقط شماره محصول را از لیست بفرستید.")
            return
        
        pid, name, price, stock = products[choice]
        user_data['product_id'] = pid
        user_data['product_name'] = name
        user_data['product_price'] = price
        user_data['step'] = 'waiting_for_name'
        
        await update.message.reply_text(f"شما «{name}» را انتخاب کردید. ✅\n\nلطفاً نام و نام خانوادگی خودتون رو بنویسید:")
    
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
        
        # کم کردن موجودی
        decrease_stock(user_data['product_id'])
        
        # ذخیره سفارش
        order_id = save_order(user_id, user_data['name'], user_data['phone'],
                              user_data['address'], user_data['product_name'])
        
        # پیام تایید به مشتری
        await update.message.reply_text(
            f"✅ سفارش شما با موفقیت ثبت شد!\n\n"
            f"🛍 محصول: {user_data['product_name']} ({user_data['product_price']} تومان)\n"
            f"👤 نام: {user_data['name']}\n"
            f"📞 تلفن: {user_data['phone']}\n"
            f"📍 آدرس: {user_data['address']}\n\n"
            f"همکاران ما به زودی با شما تماس می‌گیرند."
        )
        
        # پیام به مدیر
        admin_msg = (
            f"🔔 سفارش جدید ثبت شد!\n\n"
            f"🆔 شماره: {order_id}\n"
            f"🛍 محصول: {user_data['product_name']} ({user_data['product_price']} تومان)\n"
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
