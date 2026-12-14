import sqlite3
from soroush_bot import Application, CommandHandler, MessageHandler, filters

# ⚠️ توکن خودت رو اینجا بذار
TOKEN = "71625958:x38S-3nkNYZNexKwZvJes0ob5AoSo1qQKfo"
ADMIN_ID = 21027552  # آیدی عددی خودت

# --- بخش دیتابیس ---
def init_db():
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS orders
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  customer_id INTEGER,
                  name TEXT,
                  phone TEXT,
                  address TEXT,
                  status TEXT DEFAULT 'pending')''')
    conn.commit()
    conn.close()

def save_order(customer_id, name, phone, address):
    conn = sqlite3.connect('orders.db')
    c = conn.cursor()
    c.execute("INSERT INTO orders (customer_id, name, phone, address) VALUES (?, ?, ?, ?)",
              (customer_id, name, phone, address))
    order_id = c.lastrowid
    conn.commit()
    conn.close()
    return order_id

# --- بخش حافظه ربات ---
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
    else:
        return str(update.message.message_id)

# --- هندلرها ---
async def start(update, context):
    user_id = get_user_id(update)
    user_states[user_id] = {'step': 'waiting_for_name'}
    
    await update.message.reply_text(
        "سلام! به ربات ثبت سفارش خوش آمدید. 👋\n"
        "برای شروع، لطفاً نام و نام خانوادگی خودتون رو بنویسید:"
    )

async def handle_message(update, context):
    user_id = get_user_id(update)
    text = update.message.text
    user_data = user_states.get(user_id)

    if not user_data:
        await update.message.reply_text("برای ثبت سفارش، لطفاً دستور /start را بزنید.")
        return

    step = user_data.get('step')

    if step == 'waiting_for_name':
        user_data['name'] = text
        user_data['step'] = 'waiting_for_phone'
        await update.message.reply_text("ممنون! حالا شماره تماس خودتون رو بنویسید:")
        
    elif step == 'waiting_for_phone':
        user_data['phone'] = text
        user_data['step'] = 'waiting_for_address'
        await update.message.reply_text("عالی! حالا آدرس دقیق خودتون رو بنویسید:")
        
    elif step == 'waiting_for_address':
        user_data['address'] = text
        
        # ۱. ذخیره در دیتابیس
        order_id = save_order(user_id, user_data['name'], user_data['phone'], user_data['address'])
        
        # ۲. پیام تایید به مشتری
        await update.message.reply_text(
            f"✅ سفارش شما با موفقیت ثبت شد!\n\n"
            f"👤 نام: {user_data['name']}\n"
            f"📞 تلفن: {user_data['phone']}\n"
            f"📍 آدرس: {user_data['address']}\n\n"
            f"همکاران ما به زودی با شما تماس می‌گیرند."
        )
        
        # ۳. ارسال پیام به مدیر (خودت)
        admin_message = (
            f"🔔 **سفارش جدید ثبت شد!**\n\n"
            f"🆔 شماره سفارش: {order_id}\n"
            f"👤 نام: {user_data['name']}\n"
            f"📞 تلفن: {user_data['phone']}\n"
            f"📍 آدرس: {user_data['address']}\n"
        )
        try:
            await context.bot.send_message(chat_id=ADMIN_ID, text=admin_message)
        except Exception as e:
            print("خطا در ارسال پیام به مدیر:", e)

        del user_states[user_id]

def main():
    init_db()  # ساخت جدول دیتابیس موقع اجرا
    app = Application(TOKEN)
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.run_polling()

if __name__ == "__main__":
    main()