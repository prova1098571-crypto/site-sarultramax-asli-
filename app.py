from flask import Flask, render_template_string, request, redirect, url_for, session
import psycopg2
import psycopg2.extras
import random
import string
import datetime
import requests
import threading
import time
import os

app = Flask(__name__)
app.secret_key = "sar_ultramax_secret_2025"

# ==========================================================
# 🔴 تنظیمات کلیدها
# ==========================================================
GROQ_API_KEY = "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"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

BALE_TOKEN = "1276267364:8PTOjkwSGOZaYmJ0yi1SL1AJLepAt16dDGk"
BALE_URL = f"https://tapi.bale.ai/bot{BALE_TOKEN}/"
ADMIN_CHAT_ID = "1433957299"

# ==========================================================
# 🔴 لینک اتصال به دیتابیس Neon (همونی که کپی کردی)
# ==========================================================
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://neondb_owner:npg_H0RNZ1VCytxB@ep-nameless-violet-bhm2gg92-pooler.c-10.eu-central-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require")

# ==========================================
# ساخت دیتابیس (PostgreSQL)
# ==========================================
def init_db():
    conn = psycopg2.connect(DATABASE_URL, sslmode='require')
    cursor = conn.cursor()
    
    # جدول کاربران
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            name TEXT, family TEXT, phone TEXT UNIQUE,
            username TEXT UNIQUE, password TEXT,
            balance INTEGER DEFAULT 0,
            is_admin BOOLEAN DEFAULT FALSE
        )
    ''')
    
    # جدول سفارش‌ها
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id SERIAL PRIMARY KEY,
            track_code TEXT UNIQUE, plan TEXT, username TEXT,
            status TEXT DEFAULT 'در انتظار پرداخت', final_price INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            rating INTEGER DEFAULT 0
        )
    ''')
    
    # جدول کدهای تخفیف
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS discounts (
            code TEXT PRIMARY KEY, percentage INTEGER
        )
    ''')
    
    # جدول چت‌ها
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS chats (
            id SERIAL PRIMARY KEY,
            username TEXT, sender TEXT, message TEXT, 
            topic TEXT DEFAULT 'عمومی',
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # جدول اعلان‌ها
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS notifications (
            id SERIAL PRIMARY KEY,
            username TEXT, message TEXT, is_read INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # جدول تراکنش‌ها
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id SERIAL PRIMARY KEY,
            username TEXT, amount INTEGER, type TEXT, 
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # جدول درخواست‌های شارژ
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS charge_requests (
            id SERIAL PRIMARY KEY,
            username TEXT, phone TEXT, amount INTEGER, status TEXT DEFAULT 'در انتظار تایید',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    conn.commit()
    cursor.close()
    conn.close()

try:
    init_db()
    print("✅ اتصال به دیتابیس Neon برقرار شد و جدول‌ها ساخته شدند.")
except Exception as e:
    print(f"❌ خطا در اتصال به دیتابیس: {e}")

# ==========================================
# تابع ارسال پیام به بله
# ==========================================
def send_bale_notification(text):
    if ADMIN_CHAT_ID == "آیدی_چت_خودت_رو_اینجا_بذار" or ADMIN_CHAT_ID == "":
        return
    url = f"{BALE_URL}sendMessage"
    payload = {"chat_id": ADMIN_CHAT_ID, "text": text}
    try:
        requests.post(url, json=payload)
    except Exception as e:
        print(f"خطا در ارسال پیام بله: {e}")

# ==========================================
# قالب اصلی
# ==========================================
def render_page(content):
    return render_template_string(f"""
    <!DOCTYPE html>
    <html lang="fa" dir="rtl">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>سارالترامکس | SarUltraMax</title>
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Vazirmatn:wght@300;400;700&display=swap');
            :root {{ --bg: #0f2027; --text: #fff; --card: rgba(255,255,255,0.05); }}
            body {{ font-family: 'Vazirmatn', Tahoma, sans-serif; background: linear-gradient(135deg, #0f2027, #203a43, #2c5364); color: var(--text); margin: 0; padding: 0; min-height: 100vh; display: flex; flex-direction: column; align-items: center; }}
            .container {{ background: var(--card); backdrop-filter: blur(15px); border-radius: 25px; padding: 35px; margin: 40px auto; width: 90%; max-width: 800px; box-shadow: 0 10px 40px rgba(0,0,0,0.6); border: 1px solid rgba(255,255,255,0.1); text-align: center; }}
            h1 {{ color: #00e5ff; text-shadow: 0 0 15px rgba(0,229,255,0.6); font-size: 36px; margin-bottom: 5px; }}
            h2 {{ color: #b388ff; }}
            h3 {{ color: #80d8ff; }}
            .btn {{ display: inline-block; padding: 10px 20px; margin: 5px; border-radius: 30px; text-decoration: none; color: #fff; font-weight: bold; transition: all 0.3s ease; border: none; cursor: pointer; box-shadow: 0 4px 15px rgba(0,0,0,0.4); }}
            .btn:hover {{ transform: translateY(-3px) scale(1.05); }}
            .btn-primary {{ background: linear-gradient(45deg, #00b0ff, #00e5ff); color: #000; }}
            .btn-success {{ background: linear-gradient(45deg, #00b09b, #96c93d); }}
            .btn-danger {{ background: linear-gradient(45deg, #cb2d3e, #ef473a); }}
            .btn-info {{ background: linear-gradient(45deg, #8e2de2, #4a00e0); }}
            .btn-warning {{ background: linear-gradient(45deg, #f12711, #f5af19); }}
            input[type="text"], input[type="password"], input[type="number"], textarea, select {{ width: 80%; padding: 12px; margin: 8px 0; border-radius: 12px; border: 1px solid rgba(255,255,255,0.1); background: rgba(0,0,0,0.4); color: #fff; font-family: inherit; outline: none; transition: 0.3s; }}
            input:focus {{ border-color: #00e5ff; box-shadow: 0 0 10px rgba(0,229,255,0.3); }}
            .card-box {{ background: rgba(0,0,0,0.6); padding: 20px; border-radius: 15px; margin: 15px 0; border: 1px dashed #00e5ff; text-align: right; }}
            .item-box {{ background: rgba(0,0,0,0.4); padding: 18px; border-radius: 15px; margin-bottom: 12px; text-align: right; border-right: 5px solid #00e5ff; position: relative; }}
            .badge {{ background: #ff1744; color: white; border-radius: 50%; padding: 2px 8px; font-size: 12px; position: absolute; top: 10px; left: 10px; }}
            .chat-box {{ background: rgba(0,0,0,0.3); border-radius: 15px; padding: 15px; max-height: 300px; overflow-y: auto; text-align: right; margin-bottom: 15px; }}
            .msg-user {{ background: #2193b0; padding: 10px 15px; border-radius: 15px 15px 0 15px; margin: 8px 0; display: inline-block; max-width: 80%; }}
            .msg-admin {{ background: #11998e; padding: 10px 15px; border-radius: 15px 15px 15px 0; margin: 8px 0; display: inline-block; max-width: 80%; float: left; clear: both; }}
            .msg-ai {{ background: #8e2de2; padding: 10px 15px; border-radius: 15px 15px 15px 0; margin: 8px 0; display: inline-block; max-width: 80%; float: left; clear: both; }}
            .shop-grid {{ display: flex; flex-wrap: wrap; justify-content: center; gap: 20px; margin-top: 30px; }}
            .shop-card {{ background: linear-gradient(145deg, rgba(255,255,255,0.05), rgba(0,0,0,0.3)); border: 1px solid rgba(0,229,255,0.2); border-radius: 20px; padding: 25px 15px; width: 220px; text-align: center; }}
            .shop-price {{ font-size: 22px; color: #00e676; font-weight: bold; margin: 10px 0; }}
            table {{ width: 100%; border-collapse: collapse; margin-top: 15px; background: rgba(0,0,0,0.3); border-radius: 10px; overflow: hidden; }}
            th, td {{ padding: 12px; text-align: right; border-bottom: 1px solid rgba(255,255,255,0.1); font-size: 14px; }}
            th {{ background: rgba(0, 229, 255, 0.2); color: #00e5ff; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">
                <h1>سارالترامکس</h1>
                <div>
                    {{% if session.get('username') %}}
                        <span style="color:#00e5ff;">{{{{ session['username'] }}}}</span>
                        <a href="/dashboard" class="btn btn-info" style="padding: 5px 10px; font-size: 12px;">داشبورد</a>
                        <a href="/logout" class="btn btn-danger" style="padding: 5px 10px; font-size: 12px;">خروج</a>
                    {{% else %}}
                        <a href="/login" class="btn btn-primary" style="padding: 5px 10px; font-size: 12px;">ورود</a>
                        <a href="/register" class="btn btn-success" style="padding: 5px 10px; font-size: 12px;">ثبت‌نام</a>
                    {{% endif %}}
                </div>
            </div>
            {content}
        </div>
    </body>
    </html>
    """)

# ==========================================
# مسیرهای سایت (دقیقاً مثل قبل، فقط با %s)
# ==========================================
@app.route("/")
def index():
    return render_page("""
    <p>به سیستم فوق پیشرفته سارالترامکس خوش آمدید.</p>
    <div style="margin-top: 30px;">
        <a href="/buy" class="btn btn-primary" style="width: 200px;">🛍️ خرید کانفیگ</a>
        <a href="/wallet" class="btn btn-info" style="width: 200px;">💳 کیف پول</a>
        <br>
        <a href="/track" class="btn btn-warning" style="width: 200px;">🔍 پیگیری سفارش</a>
        <a href="/about" class="btn btn-success" style="width: 200px;">📞 درباره ما</a>
        <br>
        <a href="/ai_chat" class="btn btn-info" style="width: 400px; background: linear-gradient(45deg, #e040fb, #7c4dff);">🤖 چت با هوش مصنوعی</a>
    </div>
    """)

@app.route("/ai_chat", methods=["GET", "POST"])
def ai_chat():
    if "username" not in session: return redirect("/login")
    if request.method == "POST":
        user_msg = request.form.get("message")
        headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
        payload = {"model": "openai/gpt-oss-120b", "messages": [{"role": "user", "content": user_msg}], "temperature": 0.7}
        try:
            res = requests.post(GROQ_URL, headers=headers, json=payload)
            ai_reply = res.json()['choices'][0]['message']['content']
        except:
            ai_reply = "متاسفانه در حال حاضر نمی‌توانم پاسخ دهم."
        return render_page(f"""
        <h2>🤖 چت با هوش مصنوعی</h2>
        <div class="chat-box">
            <div class="msg-user"><b>شما:</b> {user_msg}</div><br>
            <div class="msg-ai"><b>هوش مصنوعی:</b> {ai_reply}</div><br>
        </div>
        <a href="/ai_chat" class="btn btn-primary">سوال جدید</a>
        <a href="/" class="btn btn-danger">بازگشت</a>
        """)
    return render_page("""
    <h2>🤖 چت با هوش مصنوعی</h2>
    <form method="POST">
        <input type="text" name="message" placeholder="سوال خود را بنویسید..." required style="width: 80%;">
        <button type="submit" class="btn btn-info">ارسال به هوش مصنوعی</button>
    </form>
    <a href="/" class="btn btn-danger">بازگشت</a>
    """)

@app.route("/buy")
def buy():
    return render_page("""
    <h2>انتخاب بسته کانفیگ</h2>
    <div class="shop-grid">
        <div class="shop-card"><h3>۱۰ گیگ</h3><p>زمان نامحدود</p><p class="shop-price">۱۵۰,۰۰۰ تومان</p><a href="/pay?plan=۱۰ گیگ&price=150000" class="btn btn-primary">خرید</a></div>
        <div class="shop-card"><h3>۲۰ گیگ</h3><p>زمان نامحدود</p><p class="shop-price">۲۵۰,۰۰۰ تومان</p><a href="/pay?plan=۲۰ گیگ&price=250000" class="btn btn-primary">خرید</a></div>
        <div class="shop-card"><h3>۳۰ گیگ</h3><p>زمان نامحدود</p><p class="shop-price">۳۵۰,۰۰۰ تومان</p><a href="/pay?plan=۳۰ گیگ&price=350000" class="btn btn-primary">خرید</a></div>
        <div class="shop-card"><h3>۵۰ گیگ</h3><p>زمان نامحدود</p><p class="shop-price">۵۵۰,۰۰۰ تومان</p><a href="/pay?plan=۵۰ گیگ&price=550000" class="btn btn-primary">خرید</a></div>
        <div class="shop-card"><h3>۱۰۰ گیگ</h3><p>۱ ماهه</p><p class="shop-price">۶۵۰,۰۰۰ تومان</p><a href="/pay?plan=۱۰۰ گیگ&price=650000" class="btn btn-primary">خرید</a></div>
        <div class="shop-card"><h3>۲۰۰ گیگ</h3><p>۲ ماهه</p><p class="shop-price">۸۵۰,۰۰۰ تومان</p><a href="/pay?plan=۲۰۰ گیگ&price=850000" class="btn btn-primary">خرید</a></div>
    </div>
    <br><a href="/" class="btn btn-danger">بازگشت</a>
    """)

@app.route("/pay")
def pay():
    plan = request.args.get("plan")
    price = int(request.args.get("price"))
    return render_page(f"""
    <h2>🧾 فاکتور خرید</h2>
    <p>بسته: <strong>{plan}</strong></p>
    <p>مبلغ کل: <strong>{price:,} تومان</strong></p>
    <form action="/apply_discount" method="POST">
        <input type="hidden" name="plan" value="{plan}">
        <input type="hidden" name="price" value="{price}">
        <input type="text" name="discount" placeholder="کد تخفیف را وارد کنید">
        <button type="submit" class="btn btn-info">اعمال تخفیف</button>
    </form>
    <hr style="border-color: rgba(255,255,255,0.1);">
    <a href="/choose_payment?plan={plan}&price={price}" class="btn btn-success">تایید و انتخاب روش پرداخت</a>
    <a href="/buy" class="btn btn-danger">لغو</a>
    """)

@app.route("/apply_discount", methods=["POST"])
def apply_discount():
    plan = request.form.get("plan")
    price = int(request.form.get("price"))
    code = request.form.get("discount").upper()
    
    conn = psycopg2.connect(DATABASE_URL, sslmode='require')
    cursor = conn.cursor()
    cursor.execute("SELECT percentage FROM discounts WHERE code=%s", (code,))
    result = cursor.fetchone()
    conn.close()
    
    new_price = price
    msg = "کد تخفیف نامعتبر است."
    if result:
        percentage = result[0]
        new_price = int(price - (price * percentage / 100))
        msg = f"کد تخفیف {percentage}٪ اعمال شد! مبلغ جدید: {new_price:,} تومان"
    return render_page(f"""
    <h2>🧾 فاکتور خرید</h2>
    <p style="color:#00e676;">{msg}</p>
    <p>بسته: <strong>{plan}</strong></p>
    <p>مبلغ نهایی: <strong>{new_price:,} تومان</strong></p>
    <a href="/choose_payment?plan={plan}&price={new_price}" class="btn btn-success">تایید و انتخاب روش پرداخت</a>
    <a href="/buy" class="btn btn-danger">بازگشت</a>
    """)

@app.route("/choose_payment")
def choose_payment():
    plan = request.args.get("plan")
    price = int(request.args.get("price"))
    return render_page(f"""
    <h2>💳 انتخاب روش پرداخت</h2>
    <p>مبلغ نهایی: <strong>{price:,} تومان</strong></p>
    <div style="margin-top:20px;">
        <a href="/pay_wallet?plan={plan}&price={price}" class="btn btn-success" style="width: 200px;">پرداخت با کیف پول</a>
        <br>
        <a href="/pay_card?plan={plan}&price={price}" class="btn btn-info" style="width: 200px;">کارت به کارت</a>
    </div>
    <br><a href="/buy" class="btn btn-danger">بازگشت</a>
    """)

@app.route("/pay_wallet")
def pay_wallet():
    if "username" not in session: return redirect("/login")
    plan = request.args.get("plan")
    price = int(request.args.get("price"))
    username = session['username']
    
    conn = psycopg2.connect(DATABASE_URL, sslmode='require')
    cursor = conn.cursor()
    cursor.execute("SELECT balance FROM users WHERE username=%s", (username,))
    balance = cursor.fetchone()[0]
    
    if balance >= price:
        new_balance = balance - price
        cursor.execute("UPDATE users SET balance=%s WHERE username=%s", (new_balance, username))
        track_code = ''.join(random.choices(string.digits, k=6))
        cursor.execute("INSERT INTO orders (track_code, plan, username, final_price, status) VALUES (%s, %s, %s, %s, 'تحویل شده')", (track_code, plan, username, price))
        cursor.execute("INSERT INTO transactions (username, amount, type) VALUES (%s, %s, 'خرید')", (username, price))
        cursor.execute("INSERT INTO notifications (username, message) VALUES (%s, %s)", (username, f"سفارش شما با کد {track_code} از کیف پول پرداخت و تحویل شد!"))
        conn.commit()
        conn.close()
        return render_page(f"""
        <h2>✅ پرداخت موفق</h2>
        <p>سفارش شما با کد <strong>{track_code}</strong> از موجودی کیف پول پرداخت و ثبت شد.</p>
        <div class="card-box">موجودی جدید شما: {new_balance:,} تومان</div>
        <a href="/dashboard" class="btn btn-primary">مشاهده در داشبورد</a>
        """)
    else:
        conn.close()
        return render_page(f"""
        <h2>💳 پرداخت</h2>
        <p style="color:#ef473a;">موجودی کیف پول شما کافی نیست (موجودی: {balance:,} تومان).</p>
        <p>مبلغ مورد نیاز: {price:,} تومان</p>
        <a href="/wallet/charge" class="btn btn-success">شارژ کیف پول</a>
        <a href="/pay_card?plan={plan}&price={price}" class="btn btn-info">پرداخت با کارت به کارت</a>
        """)

@app.route("/pay_card")
def pay_card():
    plan = request.args.get("plan")
    price = int(request.args.get("price"))
    track_code = ''.join(random.choices(string.digits, k=6))
    
    if "username" in session:
        conn = psycopg2.connect(DATABASE_URL, sslmode='require')
        cursor = conn.cursor()
        cursor.execute("INSERT INTO orders (track_code, plan, username, final_price) VALUES (%s, %s, %s, %s)", 
                       (track_code, plan, session['username'], price))
        conn.commit()
        conn.close()
        
        send_bale_notification(f"🔔 سفارش جدید (کارت به کارت):\nکاربر: {session['username']}\nبسته: {plan}\nمبلغ: {price:,} تومان\nکد پیگیری: {track_code}")
        
    return render_page(f"""
    <h2>💳 کارت به کارت</h2>
    <p>سفارش شما با کد <strong>{track_code}</strong> ثبت شد.</p>
    <p>مبلغ: <strong>{price:,} تومان</strong></p>
    <div class="card-box" style="font-size: 24px;">5022291516329594</div>
    <p>به نام: اعظم باقری</p>
    <p>لطفاً مبلغ را واریز کنید و منتظر تایید ادمین بمانید.</p>
    <a href="/dashboard" class="btn btn-primary">پیگیری در داشبورد</a>
    """)

@app.route("/track", methods=["GET", "POST"])
def track():
    if request.method == "POST":
        code = request.form.get("code")
        conn = psycopg2.connect(DATABASE_URL, sslmode='require')
        cursor = conn.cursor()
        cursor.execute("SELECT plan, status, final_price FROM orders WHERE track_code=%s", (code,))
        order = cursor.fetchone()
        conn.close()
        if order:
            color = "#00e676" if order[1] == "تحویل شده" else "#ffb347"
            return render_page(f"""
            <h2>🔍 نتیجه پیگیری</h2>
            <div class="item-box">
                <p><strong>بسته:</strong> {order[0]}</p>
                <p><strong>وضعیت:</strong> <span style="color:{color};">{order[1]}</span></p>
                <p><strong>مبلغ:</strong> {order[2]:,} تومان</p>
            </div>
            <a href="/track" class="btn btn-primary">بازگشت</a>
            """)
        return render_page("<h2>❌ خطا</h2><p>کد پیگیری یافت نشد.</p><a href='/track' class='btn btn-danger'>تلاش مجدد</a>")
    return render_page("""
    <h2>🔍 پیگیری سفارش</h2>
    <form method="POST">
        <input type="text" name="code" placeholder="کد پیگیری ۶ رقمی" required><br>
        <button type="submit" class="btn btn-warning">جستجو</button>
    </form>
    <a href="/" class="btn btn-danger">بازگشت</a>
    """)

@app.route("/wallet")
def wallet():
    if "username" not in session: return redirect("/login")
    conn = psycopg2.connect(DATABASE_URL, sslmode='require')
    cursor = conn.cursor()
    cursor.execute("SELECT balance FROM users WHERE username=%s", (session['username'],))
    balance = cursor.fetchone()[0]
    cursor.execute("SELECT amount, type, created_at FROM transactions WHERE username=%s ORDER BY id DESC LIMIT 10", (session['username'],))
    transactions = cursor.fetchall()
    conn.close()
    trans_html = ""
    for t in transactions:
        color = "#00e676" if t[1] == "شارژ" else "#ef473a"
        trans_html += f"<p style='color:{color};'> {t[1]} : {t[0]:,} تومان - {t[2]}</p>"
    return render_page(f"""
    <h2>💳 کیف پول</h2>
    <div class="card-box" style="text-align: center;">
        <h3>موجودی فعلی: <span style="color:#00e676;">{balance:,} تومان</span></h3>
    </div>
    <a href="/wallet/charge" class="btn btn-success">➕ شارژ کیف پول</a>
    <hr style="border-color: rgba(255,255,255,0.1);">
    <h3>📜 تاریخچه تراکنش‌ها</h3>
    {trans_html if trans_html else "<p>تراکنشی ندارید.</p>"}
    <br><a href="/" class="btn btn-danger">بازگشت</a>
    """)

@app.route("/wallet/charge", methods=["GET", "POST"])
def wallet_charge():
    if "username" not in session: return redirect("/login")
    if request.method == "POST":
        amount = int(request.form.get("amount", 0))
        username = session['username']
        conn = psycopg2.connect(DATABASE_URL, sslmode='require')
        cursor = conn.cursor()
        cursor.execute("SELECT phone FROM users WHERE username=%s", (username,))
        phone = cursor.fetchone()[0]
        cursor.execute("INSERT INTO charge_requests (username, phone, amount) VALUES (%s, %s, %s) RETURNING id", (username, phone, amount))
        req_id = cursor.fetchone()[0]
        conn.commit()
        conn.close()
        
        send_bale_notification(f"🔔 درخواست شارژ جدید:\nکاربر: {username}\nشماره: {phone}\nمبلغ: {amount:,} تومان\nآیدی درخواست: {req_id}")
        
        return render_page(f"""
        <h2>💳 شارژ کیف پول</h2>
        <p>مبلغ درخواستی: <strong>{amount:,} تومان</strong></p>
        <div class="card-box">5022291516329594</div>
        <p>به نام: اعظم باقری</p>
        <p style="color:#ffb347;">لطفاً مبلغ را واریز کنید و منتظر تایید ادمین باشید.</p>
        <a href="/dashboard" class="btn btn-primary">بازگشت به داشبورد</a>
        """)
    return render_page("""
    <h2>➕ شارژ کیف پول</h2>
    <form method="POST">
        <input type="number" name="amount" placeholder="مبلغ به تومان" required><br>
        <button type="submit" class="btn btn-success">تایید</button>
    </form>
    <a href="/wallet" class="btn btn-danger">بازگشت</a>
    """)

@app.route("/about")
def about():
    return render_page("""
    <h2>📞 درباره سارالترامکس</h2>
    <div class="item-box">
        <p><strong>شماره تماس:</strong> ۰۹۳۷۲۹۳۴۱۶۱</p>
        <p><strong>مدیریت:</strong> محمد مهدی فاضلی</p>
        <p><strong>آدرس:</strong> مشهد - مدرس ۸</p>
    </div>
    <div class="item-box" style="border-right-color: #8e2de2;">
        <h3>قوانین سایت:</h3>
        <p>۱. مسئولیت استفاده از کانفیگ‌ها بر عهده خریدار است.</p>
        <p>۲. در صورت بروز مشکل فنی، از طریق داشبورد با پشتیبانی در ارتباط باشید.</p>
        <p>۳. بازگشت وجه پس از تحویل کانفیگ امکان‌پذیر نیست.</p>
    </div>
    <a href="/" class="btn btn-primary">بازگشت</a>
    """)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name")
        family = request.form.get("family")
        phone = request.form.get("phone")
        username = request.form.get("username")
        password = request.form.get("password")
        
        conn = psycopg2.connect(DATABASE_URL, sslmode='require')
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO users (name, family, phone, username, password) VALUES (%s, %s, %s, %s, %s)", (name, family, phone, username, password))
            conn.commit()
            send_bale_notification(f"👤 کاربر جدید ثبت‌نام کرد:\nنام: {name} {family}\nشماره: {phone}\nنام کاربری: {username}")
            return render_page("<h2>✅ ثبت نام موفق</h2><p>حالا وارد شوید.</p><a href='/login' class='btn btn-primary'>ورود</a>")
        except psycopg2.IntegrityError:
            conn.rollback()
            return render_page("<h2>❌ خطا</h2><p>نام کاربری یا شماره تکراری است.</p><a href='/register' class='btn btn-danger'>تلاش مجدد</a>")
        finally:
            conn.close()
    return render_page("""
    <h2>📝 ثبت نام</h2>
    <form method="POST">
        <input type="text" name="name" placeholder="نام" required><br>
        <input type="text" name="family" placeholder="نام خانوادگی" required><br>
        <input type="text" name="phone" placeholder="شماره تماس" required><br>
        <input type="text" name="username" placeholder="نام کاربری" required><br>
        <input type="password" name="password" placeholder="رمز عبور" required><br>
        <button type="submit" class="btn btn-success">ثبت نام</button>
    </form>
    <a href="/" class="btn btn-danger">بازگشت</a>
    """)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        
        conn = psycopg2.connect(DATABASE_URL, sslmode='require')
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE username=%s AND password=%s", (username, password))
        user = cursor.fetchone()
        conn.close()
        
        if user:
            session['username'] = username
            return redirect("/")
        else:
            return render_page("<h2>❌ خطا</h2><p>نام کاربری یا رمز اشتباه است.</p><a href='/login' class='btn btn-danger'>تلاش مجدد</a>")
    return render_page("""
    <h2>🔐 ورود به سارالترامکس</h2>
    <form method="POST">
        <input type="text" name="username" placeholder="نام کاربری" required><br>
        <input type="password" name="password" placeholder="رمز عبور" required><br>
        <button type="submit" class="btn btn-success">ورود</button>
    </form>
    <a href="/" class="btn btn-danger">بازگشت</a>
    """)

@app.route("/logout")
def logout():
    session.pop('username', None)
    return redirect("/")

@app.route("/dashboard", methods=["GET", "POST"])
def dashboard():
    if "username" not in session: return redirect("/login")
    username = session['username']
    conn = psycopg2.connect(DATABASE_URL, sslmode='require')
    cursor = conn.cursor()
    
    if request.method == "POST" and "rate_order" in request.form:
        track = request.form.get("track_code")
        rating = request.form.get("rating")
        cursor.execute("UPDATE orders SET rating=%s WHERE track_code=%s", (rating, track))
        conn.commit()
        conn.close()
        return redirect("/dashboard")
        
    if request.method == "POST" and "message" in request.form:
        msg = request.form.get("message")
        topic = request.form.get("topic", "عمومی")
        cursor.execute("INSERT INTO chats (username, sender, message, topic) VALUES (%s, 'user', %s, %s)", (username, msg, topic))
        conn.commit()
        conn.close()
        return redirect("/dashboard")
        
    cursor.execute("UPDATE notifications SET is_read=1 WHERE username=%s", (username,))
    conn.commit()
    cursor.execute("SELECT track_code, plan, status, final_price, rating FROM orders WHERE username=%s ORDER BY id DESC", (username,))
    orders = cursor.fetchall()
    cursor.execute("SELECT sender, message, topic FROM chats WHERE username=%s ORDER BY id ASC", (username,))
    chats = cursor.fetchall()
    cursor.execute("SELECT COUNT(*) FROM notifications WHERE username=%s AND is_read=0", (username,))
    unread = cursor.fetchone()[0]
    conn.close()
    
    orders_html = ""
    for o in orders:
        color = "#00e676" if o[2] == "تحویل شده" else "#ffb347"
        rate_btn = ""
        if o[2] == "تحویل شده" and o[4] == 0:
            rate_btn = f"""
            <form method="POST" style="margin-top:10px;">
                <input type="hidden" name="rate_order" value="1">
                <input type="hidden" name="track_code" value="{o[0]}">
                <select name="rating">
                    <option value="5">⭐⭐⭐⭐⭐ (عالی)</option>
                    <option value="4">⭐⭐⭐⭐ (خوب)</option>
                    <option value="3">⭐⭐⭐ (متوسط)</option>
                    <option value="2">⭐⭐ (ضعیف)</option>
                    <option value="1">⭐ (خیلی بد)</option>
                </select>
                <button type="submit" class="btn btn-info" style="padding: 5px 10px; font-size:12px;">ثبت امتیاز</button>
            </form>
            """
        orders_html += f"""
        <div class="item-box">
            <p><strong>کد:</strong> {o[0]} | <strong>بسته:</strong> {o[1]}</p>
            <p><strong>مبلغ:</strong> {o[3]:,} تومان | <strong>وضعیت:</strong> <span style="color:{color};">{o[2]}</span></p>
            {rate_btn}
        </div>
        """
    chat_html = ""
    for c in chats:
        if c[0] == 'user':
            chat_html += f"<div class='msg-user'><b>شما ({c[2]}):</b> {c[1]}</div><br>"
        else:
            chat_html += f"<div class='msg-admin'><b>پشتیبانی:</b> {c[1]}</div><br>"
    return render_page(f"""
    <h2>📋 داشبورد {username}</h2>
    <a href="/" class="btn btn-danger" style="margin-bottom: 15px; display: inline-block;">🔙 خروج از داشبورد</a>
    {"<div class='badge'>🔔 شما اعلان جدید دارید</div>" if unread > 0 else ""}
    <hr style="border-color: rgba(255,255,255,0.1);">
    <h3>📦 سفارشات شما</h3>
    {orders_html if orders_html else "<p>سفارشی ندارید.</p>"}
    <hr style="border-color: rgba(255,255,255,0.1);">
    <h3>💬 چت با پشتیبانی</h3>
    <div class="chat-box">{chat_html if chat_html else "<p>هنوز پیامی نیست.</p>"}</div>
    <form method="POST">
        <select name="topic" style="width: 30%;">
            <option value="عمومی">عمومی</option>
            <option value="مالی">مالی</option>
            <option value="فنی">فنی</option>
        </select>
        <input type="text" name="message" placeholder="پیام شما..." required style="width: 55%;">
        <button type="submit" class="btn btn-success">ارسال</button>
    </form>
    """)

@app.route("/admin", methods=["GET", "POST"])
def admin():
    if request.method == "POST" and "password" in request.form:
        if request.form.get("password") == "140513929885":
            session['admin'] = True
            return redirect("/admin")
    if not session.get('admin'):
        return render_page("""
        <h2>🔐 ورود به مدیریت سارالترامکس</h2>
        <form method="POST">
            <input type="password" name="password" placeholder="رمز" required><br>
            <button type="submit" class="btn btn-success">ورود</button>
        </form>
        """)
        
    conn = psycopg2.connect(DATABASE_URL, sslmode='require')
    cursor = conn.cursor()
    
    if request.method == "POST" and "new_code" in request.form:
        new_code = request.form.get("new_code").upper()
        percentage = request.form.get("percentage")
        cursor.execute("INSERT INTO discounts (code, percentage) VALUES (%s, %s) ON CONFLICT (code) DO UPDATE SET percentage=EXCLUDED.percentage", (new_code, percentage))
        conn.commit()
        
    if request.method == "POST" and "reply_user" in request.form:
        username = request.form.get("reply_user")
        msg = request.form.get("admin_msg")
        cursor.execute("INSERT INTO chats (username, sender, message) VALUES (%s, 'admin', %s)", (username, msg))
        conn.commit()
        
    if request.method == "POST" and "notify_user" in request.form:
        user = request.form.get("notify_user")
        msg = request.form.get("notify_msg")
        cursor.execute("INSERT INTO notifications (username, message) VALUES (%s, %s)", (user, msg))
        conn.commit()

    cursor.execute("SELECT COUNT(*), SUM(final_price) FROM orders WHERE status='تحویل شده'")
    stats = cursor.fetchone()
    total_orders = stats[0] if stats[0] else 0
    total_sales = stats[1] if stats[1] else 0

    cursor.execute('''SELECT o.track_code, o.plan, o.username, u.phone, o.status, o.final_price FROM orders o JOIN users u ON o.username = u.username ORDER BY o.id DESC''')
    orders = cursor.fetchall()
    
    cursor.execute("SELECT id, username, phone, amount FROM charge_requests WHERE status='در انتظار تایید' ORDER BY id DESC")
    charge_reqs = cursor.fetchall()
    
    cursor.execute("SELECT DISTINCT username FROM chats")
    active_users = [row[0] for row in cursor.fetchall()]
    conn.close()
    
    orders_html = ""
    for o in orders:
        color = "#00e676" if o[4] == "تحویل شده" else "#ffb347"
        orders_html += f"""
        <div class="item-box">
            <p><strong>کد:</strong> {o[0]} | <strong>بسته:</strong> {o[1]} | <strong>مبلغ:</strong> {o[5]:,}</p>
            <p><strong>مشتری:</strong> {o[2]} | <strong>شماره:</strong> <span style="color:#00e5ff;">{o[3]}</span></p>
            <p><strong>وضعیت:</strong> <span style="color:{color};">{o[4]}</span></p>
            <div style="display:flex; gap:10px; margin-top:10px;">
                <form action="/admin/deliver/{o[0]}" method="POST" style="flex:1;"><button class="btn btn-success" style="width:100%;">تحویل</button></form>
                <form action="/admin/delete/{o[0]}" method="POST" style="flex:1;"><button class="btn btn-danger" style="width:100%;">حذف</button></form>
            </div>
        </div>
        """
        
    charge_html = ""
    for c in charge_reqs:
        charge_html += f"""
        <div class="item-box" style="border-right-color: #f12711;">
            <p><strong>آیدی درخواست:</strong> {c[0]}</p>
            <p><strong>کاربر:</strong> {c[1]} | <strong>شماره:</strong> {c[2]}</p>
            <p><strong>مبلغ درخواستی:</strong> {c[3]:,} تومان</p>
            <form action="/admin/approve_charge/{c[0]}" method="POST">
                <button class="btn btn-success" style="width:100%;">تایید و شارژ حساب</button>
            </form>
        </div>
        """
        
    chats_html = ""
    for u in active_users:
        conn = psycopg2.connect(DATABASE_URL, sslmode='require')
        cursor = conn.cursor()
        cursor.execute("SELECT sender, message FROM chats WHERE username=%s ORDER BY id ASC", (u,))
        msgs = cursor.fetchall()
        conn.close()
        m_html = ""
        for m in msgs:
            if m[0] == 'user': m_html += f"<div class='msg-user'><b>{u}:</b> {m[1]}</div><br>"
            else: m_html += f"<div class='msg-admin'><b>شما:</b> {m[1]}</div><br>"
        chats_html += f"""
        <div class="item-box" style="border-right-color: #8e2de2;">
            <h4>چت با {u}</h4>
            <div class="chat-box">{m_html}</div>
            <form method="POST">
                <input type="hidden" name="reply_user" value="{u}">
                <input type="text" name="admin_msg" placeholder="پاسخ..." required style="width:70%;">
                <button type="submit" class="btn btn-info" style="padding:5px;">ارسال</button>
            </form>
        </div>
        """
        
    return render_page(f"""
    <h2>👨‍💻 پنل مدیریت سارالترامکس</h2>
    <a href="/admin/logout" class="btn btn-danger">خروج</a>
    
    <div class="card-box" style="display:flex; justify-content:space-around; background: rgba(0,229,255,0.1);">
        <div><h4>تعداد فروش:</h4><h2>{total_orders}</h2></div>
        <div><h4>درآمد کل:</h4><h2>{total_sales:,} ت</h2></div>
    </div>
    
    <hr style="border-color: rgba(255,255,255,0.1);">
    <h3>📊 مشاهده اطلاعات</h3>
    <a href="/etelaat" class="btn btn-success">📋 اطلاعات همه مشتریان</a>
    <a href="/sefareshat" class="btn btn-info">📦 لیست همه سفارشات</a>
    
    <hr style="border-color: rgba(255,255,255,0.1);">
    <h3>🎫 کد تخفیف</h3>
    <form method="POST">
        <input type="text" name="new_code" placeholder="کد" required style="width:40%;">
        <input type="number" name="percentage" placeholder="درصد" required style="width:20%;">
        <button type="submit" class="btn btn-success">ساخت</button>
    </form>

    <hr style="border-color: rgba(255,255,255,0.1);">
    <h3>🔔 ارسال اعلان به کاربر</h3>
    <form method="POST">
        <input type="text" name="notify_user" placeholder="نام کاربری" required style="width:40%;">
        <input type="text" name="notify_msg" placeholder="متن اعلان" required style="width:40%;">
        <button type="submit" class="btn btn-warning">ارسال</button>
    </form>
    
    <hr style="border-color: rgba(255,255,255,0.1);">
    <h3 style="color:#f12711;">✅ تایید شارژ کیف پول (مردم)</h3>
    {charge_html if charge_html else "<p>درخواست شارژی وجود ندارد.</p>"}

    <hr style="border-color: rgba(255,255,255,0.1);">
    <h3>📦 سفارشات (با شماره تماس)</h3>
    {orders_html if orders_html else "<p>سفارشی نیست.</p>"}
    
    <hr style="border-color: rgba(255,255,255,0.1);">
    <h3>💬 چت‌ها</h3>
    {chats_html if chats_html else "<p>پیامی نیست.</p>"}
    """)

@app.route("/etelaat")
def etelaat():
    if not session.get('admin'): return redirect("/admin")
    conn = psycopg2.connect(DATABASE_URL, sslmode='require')
    cursor = conn.cursor()
    cursor.execute("SELECT name, family, phone, username, password, balance FROM users")
    users = cursor.fetchall()
    conn.close()
    
    rows = ""
    for u in users:
        rows += f"<tr><td>{u[0]}</td><td>{u[1]}</td><td>{u[2]}</td><td>{u[3]}</td><td>{u[4]}</td><td>{u[5]:,}</td></tr>"
        
    return render_page(f"""
    <h2>📋 اطلاعات همه مشتریان</h2>
    <table>
        <tr><th>نام</th><th>نام خانوادگی</th><th>شماره تماس</th><th>نام کاربری</th><th>پسورد</th><th>موجودی</th></tr>
        {rows if rows else "<tr><td colspan='6'>هیچ کاربری وجود ندارد.</td></tr>"}
    </table>
    <br><a href="/admin" class="btn btn-primary">بازگشت به پنل ادمین</a>
    """)

@app.route("/sefareshat")
def sefareshat():
    if not session.get('admin'): return redirect("/admin")
    conn = psycopg2.connect(DATABASE_URL, sslmode='require')
    cursor = conn.cursor()
    cursor.execute('''SELECT o.track_code, o.plan, o.username, u.phone, o.status, o.final_price FROM orders o JOIN users u ON o.username = u.username ORDER BY o.id DESC''')
    orders = cursor.fetchall()
    conn.close()
    
    rows = ""
    for o in orders:
        rows += f"<tr><td>{o[0]}</td><td>{o[1]}</td><td>{o[2]}</td><td>{o[3]}</td><td>{o[4]}</td><td>{o[5]:,}</td></tr>"
        
    return render_page(f"""
    <h2>📦 لیست همه سفارشات</h2>
    <table>
        <tr><th>کد پیگیری</th><th>بسته</th><th>نام کاربری</th><th>شماره تماس</th><th>وضعیت</th><th>مبلغ</th></tr>
        {rows if rows else "<tr><td colspan='6'>هیچ سفارشی وجود ندارد.</td></tr>"}
    </table>
    <br><a href="/admin" class="btn btn-primary">بازگشت به پنل ادمین</a>
    """)

@app.route("/admin/approve_charge/<int:req_id>", methods=["POST"])
def admin_approve_charge(req_id):
    if not session.get("admin"): return redirect("/admin")
    conn = psycopg2.connect(DATABASE_URL, sslmode='require')
    cursor = conn.cursor()
    cursor.execute("SELECT username, amount FROM charge_requests WHERE id=%s", (req_id,))
    req = cursor.fetchone()
    if req:
        username, amount = req
        cursor.execute("UPDATE users SET balance = balance + %s WHERE username=%s", (amount, username))
        cursor.execute("UPDATE charge_requests SET status='تایید شده' WHERE id=%s", (req_id,))
        cursor.execute("INSERT INTO transactions (username, amount, type) VALUES (%s, %s, 'شارژ')", (username, amount))
        cursor.execute("INSERT INTO notifications (username, message) VALUES (%s, %s)", (username, f"کیف پول شما به مبلغ {amount:,} تومان شارژ شد!"))
        conn.commit()
    conn.close()
    return redirect("/admin")

@app.route("/admin/deliver/<track>", methods=["POST"])
def admin_deliver(track):
    if not session.get("admin"): return redirect("/admin")
    conn = psycopg2.connect(DATABASE_URL, sslmode='require')
    cursor = conn.cursor()
    cursor.execute("UPDATE orders SET status='تحویل شده' WHERE track_code=%s", (track,))
    cursor.execute("SELECT username FROM orders WHERE track_code=%s", (track,))
    user = cursor.fetchone()[0]
    cursor.execute("INSERT INTO notifications (username, message) VALUES (%s, %s)", (user, f"سفارش شما با کد {track} تحویل داده شد!"))
    conn.commit()
    conn.close()
    return redirect("/admin")

@app.route("/admin/delete/<track>", methods=["POST"])
def admin_delete(track):
    if not session.get("admin"): return redirect("/admin")
    conn = psycopg2.connect(DATABASE_URL, sslmode='require')
    cursor = conn.cursor()
    cursor.execute("DELETE FROM orders WHERE track_code=%s", (track,))
    conn.commit()
    conn.close()
    return redirect("/admin")

@app.route("/admin/logout")
def admin_logout():
    session.pop("admin", None)
    return redirect("/admin")

if __name__ == "__main__":
    print("=========================================")
    print("سایت سارالترامکس (SarUltraMax) روشن شد...")
    print("ورود ادمین: http://127.0.0.1:5000/admin (رمز 140513929885)")
    print("=========================================")
    app.run(debug=True)