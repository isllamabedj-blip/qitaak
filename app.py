import streamlit as st
import sqlite3, hashlib, secrets, os, uuid
from datetime import datetime
from pathlib import Path

APP_DIR = Path(__file__).parent
DB_PATH = APP_DIR / "qataak.db"
UPLOAD_DIR = APP_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

st.set_page_config(page_title="قطعك | سوق قطع غيار السيارات", page_icon="🚗", layout="wide")

def db():
    con = sqlite3.connect(DB_PATH, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    con = db()
    cur = con.cursor()
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS users(
      id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
      phone TEXT, password TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'buyer',
      verified INTEGER NOT NULL DEFAULT 0, verification_status TEXT NOT NULL DEFAULT 'none',
      created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS verification_docs(
      id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, doc_type TEXT,
      file_path TEXT, status TEXT DEFAULT 'pending', created_at TEXT,
      FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS products(
      id INTEGER PRIMARY KEY AUTOINCREMENT, seller_id INTEGER NOT NULL, title TEXT NOT NULL,
      category TEXT, brand TEXT, car_make TEXT, car_model TEXT, car_year TEXT,
      part_number TEXT, condition TEXT, price REAL, wilaya TEXT, description TEXT,
      image_path TEXT, available INTEGER DEFAULT 1, created_at TEXT,
      FOREIGN KEY(seller_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS orders(
      id INTEGER PRIMARY KEY AUTOINCREMENT, product_id INTEGER NOT NULL, buyer_id INTEGER NOT NULL,
      seller_id INTEGER NOT NULL, quantity INTEGER DEFAULT 1, total REAL, status TEXT DEFAULT 'pending',
      payment_method TEXT, payment_proof TEXT, created_at TEXT, updated_at TEXT
    );
    CREATE TABLE IF NOT EXISTS messages(
      id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER, sender_id INTEGER NOT NULL,
      receiver_id INTEGER NOT NULL, body TEXT NOT NULL, created_at TEXT
    );
    CREATE TABLE IF NOT EXISTS disputes(
      id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
      reason TEXT NOT NULL, details TEXT, status TEXT DEFAULT 'open', created_at TEXT
    );
    """)
    # Admin account: admin@qataak.dz / Admin123!
    admin = cur.execute("SELECT id FROM users WHERE email=?", ("admin@qataak.dz",)).fetchone()
    if not admin:
        cur.execute("""INSERT INTO users(name,email,phone,password,role,verified,verification_status,created_at)
                       VALUES(?,?,?,?,?,?,?,?)""",
                    ("مدير قطعك","admin@qataak.dz","0000000000",pw_hash("Admin123!"),"admin",1,"approved",now()))
    con.commit()
    con.close()

def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def pw_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 150000).hex()
    return f"{salt}${digest}"

def check_pw(password, stored):
    try:
        salt, digest = stored.split("$",1)
        return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 150000).hex() == digest
    except Exception:
        return False

def save_upload(upload, prefix):
    if not upload:
        return None
    ext = Path(upload.name).suffix.lower()
    safe = f"{prefix}_{uuid.uuid4().hex}{ext}"
    path = UPLOAD_DIR / safe
    path.write_bytes(upload.getbuffer())
    return str(path.relative_to(APP_DIR))

def user_by_id(uid):
    with db() as con:
        return con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()

def money(v):
    return f"{float(v or 0):,.0f} دج"

init_db()

# Arabic RTL styling
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], button, input, textarea {font-family:'Cairo',sans-serif!important}
.stApp {direction:rtl}
section[data-testid="stSidebar"] {direction:rtl}
div[data-testid="stMarkdownContainer"] {text-align:right}
h1,h2,h3,h4,p,label {text-align:right}
div[data-testid="stForm"] {direction:rtl}
.qataak-hero {background:linear-gradient(120deg,#092b55,#1262a3);padding:26px;border-radius:18px;color:white;margin-bottom:18px}
.qataak-hero h1,.qataak-hero p {color:white;text-align:right}
.small-muted {color:#7a8795;font-size:13px}
.product-card {border:1px solid #e6eaf0;border-radius:14px;padding:12px;margin-bottom:10px}
</style>
""", unsafe_allow_html=True)

if "uid" not in st.session_state:
    st.session_state.uid = None
if "page" not in st.session_state:
    st.session_state.page = "الرئيسية"

def current_user():
    return user_by_id(st.session_state.uid) if st.session_state.uid else None

def require_login():
    if not current_user():
        st.warning("سجّل الدخول أولاً للوصول إلى هذه الخدمة.")
        return False
    return True

def header():
    st.markdown("""
    <div class="qataak-hero">
      <h1>🚗 قطعك</h1>
      <p>سوق رقمي ذكي لقطع غيار السيارات — ابحث، قارن، تواصل، واطلب بثقة.</p>
    </div>""", unsafe_allow_html=True)

def sidebar():
    u = current_user()
    st.sidebar.title("قطعك")
    st.sidebar.caption("سوق قطع غيار السيارات")
    pages = ["الرئيسية","تصفح القطع","أضف قطعة","طلباتي","رسائلي","حسابي"]
    if u and u["role"] == "admin":
        pages += ["إدارة التوثيق","إدارة الطلبات","إدارة النزاعات"]
    for p in pages:
        if st.sidebar.button(p, use_container_width=True, type="primary" if st.session_state.page==p else "secondary"):
            st.session_state.page = p
            st.rerun()
    st.sidebar.divider()
    if u:
        st.sidebar.write(f"مرحباً، **{u['name']}**")
        st.sidebar.caption(f"نوع الحساب: {u['role']}")
        if u["role"] == "seller":
            st.sidebar.caption("حالة التوثيق: " + ("موثق" if u["verified"] else u["verification_status"]))
        if st.sidebar.button("تسجيل الخروج", use_container_width=True):
            st.session_state.uid = None
            st.session_state.page = "الرئيسية"
            st.rerun()
    else:
        st.sidebar.info("يمكنك تسجيل الدخول أو إنشاء حساب من الصفحة الرئيسية.")

def auth_panel():
    st.subheader("الدخول إلى قطعك")
    tab1, tab2 = st.tabs(["تسجيل الدخول","إنشاء حساب"])
      with tab1:
        with st.form("login"):
            email = st.text_input("البريد الإلكتروني")
            password = st.text_input("كلمة المرور", type="password")
            ok = st.form_submit_button("دخول", use_container_width=True)
        if ok:
            with db() as con:
                row = con.execute("SELECT * FROM users WHERE email=?", (email.strip().lower(),)).fetchone()
            if row and check_pw(password, row["password"]):
                st.session_state.uid = row["id"]
                st.success("تم تسجيل الدخول.")
                st.rerun()
            else:
                st.error("البريد الإلكتروني أو كلمة المرور غير صحيحة.")
    with tab2:
        with st.form("register"):
            name = st.text_input("الاسم الكامل")
            email = st.text_input("البريد الإلكتروني", key="reg_email")
            phone = st.text_input("رقم الهاتف")
            role_label = st.selectbox("نوع الحساب", ["مشتري","بائع"])
            password = st.text_input("كلمة المرور", type="password", key="reg_pw")
            confirm = st.text_input("تأكيد كلمة المرور", type="password")
            ok = st.form_submit_button("إنشاء الحساب", use_container_width=True)
        if ok:
            if not name.strip() or not email.strip() or len(password) < 8:
                st.error("أدخل الاسم والبريد، واجعل كلمة المرور 8 أحرف على الأقل.")
            elif password != confirm:
                st.error("كلمتا المرور غير متطابقتين.")
            else:
                role = "seller" if role_label == "بائع" else "buyer"
                try:
                    with db() as con:
                        con.execute("""INSERT INTO users(name,email,phone,password,role,created_at)
                                     VALUES(?,?,?,?,?,?)""",
                                    (name.strip(),email.strip().lower(),phone,pw_hash(password),role,now()))
                    st.success("تم إنشاء الحساب. يمكنك تسجيل الدخول الآن.")
                except sqlite3.IntegrityError:
                    st.error("هذا البريد مسجل من قبل.")

def product_image(path, width=250):
    if path and (APP_DIR / path).exists():
        st.image(str(APP_DIR / path), width=width)
    else:
        st.markdown("🚘 *لا توجد صورة مرفقة*")

def home():
    header()
    u = current_user()
    if not u:
        st.write("### مرحباً بك في سوق قطع غيار السيارات")
        st.write("اكتشف القطع، تواصل مباشرة مع البائعين، وتابع طلباتك من مكان واحد.")
        auth_panel()
    else:
        st.success(f"أهلاً {u['name']}، مرحباً بك في قطعك.")
        c1,c2,c3 = st.columns(3)
        with db() as con:
            nprod = con.execute("SELECT COUNT(*) n FROM products WHERE available=1").fetchone()["n"]
            nsellers = con.execute("SELECT COUNT(*) n FROM users WHERE role='seller'").fetchone()["n"]
            norders = con.execute("SELECT COUNT(*) n FROM orders WHERE buyer_id=? OR seller_id=?", (u["id"],u["id"])).fetchone()["n"]
        c1.metric("القطع المتاحة",nprod)
        c2.metric("البائعون",nsellers)
        c3.metric("طلباتي",norders)
        st.info("استعمل القائمة الجانبية للتصفح أو إضافة القطع وإدارة طلباتك.")
        st.subheader("أحدث القطع")
        show_products(limit=4)

def show_products(limit=None):
    with db() as con:
        rows = con.execute("""SELECT p.*,u.name seller_name,u.verified seller_verified
                              FROM products p JOIN users u ON p.seller_id=u.id
                              WHERE p.available=1 ORDER BY p.id DESC""").fetchall()
    if limit:
        rows = rows[:limit]
    if not rows:
        st.info("لا توجد قطع معروضة حالياً.")
        return
    for start in range(0,len(rows),2):
        cols = st.columns(2)
        for col, p in zip(cols, rows[start:start+2]):
            with col:
                with st.container(border=True):
                    product_image(p["image_path"], 300)
                    st.markdown(f"**{p['title']}**")
                    st.write(f"**السعر:** {money(p['price'])}")
                    st.caption(f"{p['category'] or 'غير محدد'} · {p['car_make'] or ''} {p['car_model'] or ''} · {p['wilaya'] or ''}")
                    st.caption(f"البائع: {p['seller_name']} {'✓ موثق' if p['seller_verified'] else ''}")
                    with st.expander("التفاصيل"):
                        st.write(p["description"] or "لا يوجد وصف.")
                        st.write(f"الحالة: {p['condition']} | رقم القطعة: {p['part_number'] or 'غير متوفر'}")
                        st.write(f"السنة: {p['car_year'] or 'غير محددة'}")
                        if st.button("طلب هذه القطعة", key=f"buy_{p['id']}", use_container_width=True):
                            if not require_login():
                                continue
                            if current_user()["id"] == p["seller_id"]:
                                st.warning("لا يمكنك طلب قطعتك الخاصة.")
                            else:
                                st.session_state["selected_product"] = p["id"]
                                st.session_state.page = "طلباتي"
                                st.rerun()

def browse():
    header()
    st.subheader("تصفح قطع الغيار")
    a,b,c = st.columns(3)
    q = a.text_input("ابحث عن قطعة أو رقمها")
    category = b.selectbox("الصنف",["الكل","محرك","هيكل","كهرباء","ميكانيك","إلكترونيات","عجلات وإطارات","أخرى"])
    condition = c.selectbox("الحالة",["الكل","جديدة","مستعملة"])
    d,e,f = st.columns(3)
    make = d.text_input("ماركة السيارة")
    wilaya = e.selectbox("الولاية",["الكل","إيليزي","إن أمناس","جانت","ورقلة","تقرت","الوادي","غرداية","الجزائر","أخرى"])
    max_price = f.number_input("أقصى سعر (دج)", min_value=0, value=0, step=1000)
    with db() as con:
        rows = con.execute("""SELECT p.*,u.name seller_name,u.verified seller_verified
                              FROM products p JOIN users u ON p.seller_id=u.id WHERE p.available=1
                              ORDER BY p.id DESC""").fetchall()
    filtered=[]
    for p in rows:
        if q and q.lower() not in (p["title"]+" "+str(p["part_number"] or "")+" "+str(p["description"] or "")).lower(): continue
        if category!="الكل" and p["category"]!=category: continue
        if condition!="الكل" and p["condition"]!=condition: continue
        if make and make.lower() not in (p["car_make"] or "").lower(): continue
        if wilaya!="الكل" and p["wilaya"]!=wilaya: continue
        if max_price and float(p["price"] or 0)>max_price: continue
        filtered.append(p)
    st.caption(f"عدد النتائج: {len(filtered)}")
    if not filtered:
        st.info("لا توجد نتائج مطابقة. جرّب تغيير معايير البحث.")
        return
    for start in range(0,len(filtered),2):
        cols=st.columns(2)
        for col,p in zip(cols,filtered[start:start+2]):
            with col:
                with st.container(border=True):
                    product_image(p["image_path"],280)
                    st.markdown(f"**{p['title']}**")
                    st.write(money(p["price"]))
                    st.caption(f"{p['car_make'] or ''} {p['car_model'] or ''} · {p['wilaya'] or ''}")
                    st.caption(f"{p['seller_name']} {'✓ موثق' if p['seller_verified'] else ''}")
                    st.write(p["description"] or "")
                    if st.button("اطلب القطعة",key=f"browsebuy_{p['id']}",use_container_width=True):
                        if require_login():
                            if current_user()["id"]==p["seller_id"]:
                                st.warning("هذه قطعتك.")
                            else:
                                st.session_state["selected_product"]=p["id"]
                                st.session_state.page="طلباتي"
                                st.rerun()

def add_product():
    header()
    u=current_user()
    if not require_login(): return
    if u["role"]!="seller":
        st.warning("إضافة الإعلانات متاحة لحسابات البائعين فقط. أنشئ حساب بائع أو تواصل مع الإدارة.")
        return
    if not u["verified"]:
        st.warning("يجب إرسال وثائق التوثيق وانتظار موافقة الإدارة قبل نشر الإعلانات.")
        return
    st.subheader("إضافة قطعة غيار")
    with st.form("new_product"):
            title=st.text_input("اسم القطعة *")
        cols=st.columns(2)
        category=cols[0].selectbox("الصنف",["محرك","هيكل","كهرباء","ميكانيك","إلكترونيات","عجلات وإطارات","أخرى"])
        condition=cols[1].selectbox("حالة القطعة",["مستعملة","جديدة"])
        cols=st.columns(2)
        make=cols[0].text_input("ماركة السيارة")
        model=cols[1].text_input("طراز السيارة")
        cols=st.columns(2)
        year=cols[0].text_input("سنة الصنع")
        part_no=cols[1].text_input("المرجع / رقم القطعة")
        cols=st.columns(2)
        price=cols[0].number_input("السعر بالدينار الجزائري",min_value=0,step=500)
        wilaya=cols[1].selectbox("الولاية",["إيليزي","إن أمناس","جانت","ورقلة","تقرت","الوادي","غرداية","الجزائر","أخرى"])
        desc=st.text_area("وصف القطعة وحالتها")
        photo=st.file_uploader("صورة القطعة",type=["jpg","jpeg","png","webp"])
        ok=st.form_submit_button("نشر الإعلان",use_container_width=True)
    if ok:
        if not title.strip() or price<=0:
            st.error("اسم القطعة والسعر مطلوبان.")
        else:
            img=save_upload(photo,"product")
            with db() as con:
                con.execute("""INSERT INTO products(seller_id,title,category,brand,car_make,car_model,car_year,
                              part_number,condition,price,wilaya,description,image_path,created_at)
                              VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                            (u["id"],title,category,"",make,model,year,part_no,condition,price,wilaya,desc,img,now()))
            st.success("تم نشر القطعة.")
            st.rerun()

def orders_page():
    header()
    if not require_login(): return
    u=current_user()
    selected=st.session_state.pop("selected_product",None)
    if selected:
        with db() as con:
            p=con.execute("SELECT * FROM products WHERE id=? AND available=1",(selected,)).fetchone()
        if p:
            st.subheader("إرسال طلب شراء")
            st.write(f"**{p['title']} — {money(p['price'])}**")
            with st.form("make_order"):
                qty=st.number_input("الكمية",min_value=1,max_value=10,value=1)
                ok=st.form_submit_button("تأكيد إرسال الطلب")
            if ok:
                with db() as con:
                    con.execute("""INSERT INTO orders(product_id,buyer_id,seller_id,quantity,total,status,created_at,updated_at)
                                   VALUES(?,?,?,?,?,?,?,?)""",
                                (p["id"],u["id"],p["seller_id"],qty,float(p["price"])*qty,"pending",now(),now()))
                st.success("تم إرسال الطلب إلى البائع.")
                st.rerun()
    st.subheader("طلباتي ومعاملاتي")
    with db() as con:
        rows=con.execute("""SELECT o.*,p.title,p.image_path,b.name buyer_name,s.name seller_name
                            FROM orders o JOIN products p ON p.id=o.product_id
                            JOIN users b ON b.id=o.buyer_id JOIN users s ON s.id=o.seller_id
                            WHERE o.buyer_id=? OR o.seller_id=? ORDER BY o.id DESC""",(u["id"],u["id"])).fetchall()
    if not rows:
        st.info("لا توجد طلبات حتى الآن.")
    for o in rows:
        with st.container(border=True):
            st.markdown(f"**طلب #{o['id']} — {o['title']}**")
            st.write(f"القيمة: {money(o['total'])} | الحالة: **{o['status']}**")
            st.caption(f"المشتري: {o['buyer_name']} · البائع: {o['seller_name']} · {o['created_at']}")
            if u["id"]==o["seller_id"] and o["status"]=="pending":
                c1,c2=st.columns(2)
                if c1.button("قبول الطلب",key=f"accept{o['id']}"):
                    with db() as con: con.execute("UPDATE orders SET status='accepted',updated_at=? WHERE id=?",(now(),o["id"]))
                    st.rerun()
                if c2.button("رفض الطلب",key=f"reject{o['id']}"):
                    with db() as con: con.execute("UPDATE orders SET status='rejected',updated_at=? WHERE id=?",(now(),o["id"]))
                    st.rerun()
            if u["id"]==o["buyer_id"] and o["status"]=="accepted":
                with st.form(f"pay{o['id']}"):
                    method=st.selectbox("طريقة الدفع التجريبية",["الدفع عند الاستلام","تحويل تجريبي"])
                    proof=st.file_uploader("إرفاق إثبات الدفع (اختياري)",type=["jpg","jpeg","png","pdf"],key=f"proof{o['id']}")
                    sent=st.form_submit_button("تأكيد الدفع التجريبي")
                if sent:
                    path=save_upload(proof,"payment")
                    with db() as con:
                        con.execute("UPDATE orders SET status='payment_submitted',payment_method=?,payment_proof=?,updated_at=? WHERE id=?",
                                    (method,path,now(),o["id"]))
                    st.success("تم تسجيل الدفع التجريبي وإرسال الإثبات.")
                    st.rerun()
            if u["id"]==o["seller_id"] and o["status"]=="payment_submitted":
                if st.button("تأكيد استلام الدفع",key=f"paid{o['id']}"):
                    with db() as con: con.execute("UPDATE orders SET status='processing',updated_at=? WHERE id=?",(now(),o["id"]))
                    st.rerun()
            if o["status"]=="processing" and u["id"]==o["seller_id"]:
                if st.button("تأكيد إرسال القطعة",key=f"ship{o['id']}"):
                    with db() as con: con.execute("UPDATE orders SET status='shipped',updated_at=? WHERE id=?",(now(),o["id"]))
                    st.rerun()
            if o["status"]=="shipped" and u["id"]==o["buyer_id"]:
                if st.button("تأكيد الاستلام وإتمام الطلب",key=f"complete{o['id']}"):
                    with db() as con:
                        con.execute("UPDATE orders SET status='completed',updated_at=? WHERE id=?",(now(),o["id"]))
                        con.execute("UPDATE products SET available=0 WHERE id=?",(o["product_id"],))
                    st.rerun()
            with st.expander("مراسلة الطرف الآخر / فتح نزاع"):
                other=o["seller_id"] if u["id"]==o["buyer_id"] else o["buyer_id"]
                msg=st.text_input("رسالتك",key=f"msg{o['id']}")
                if st.button("إرسال الرسالة",key=f"send{o['id']}") and msg.strip():
                    with db() as con:
                        con.execute("INSERT INTO messages(order_id,sender_id,receiver_id,body,created_at) VALUES(?,?,?,?,?)",
                                    (o["id"],u["id"],other,msg.strip(),now()))
                    st.success("تم إرسال الرسالة.")
                with db() as con:
                    msgs=con.execute("""SELECT m.*,u.name FROM messages m JOIN users u ON u.id=m.sender_id
                                        WHERE order_id=? ORDER BY m.id""",(o["id"],)).fetchall()
                for m in msgs:
                    st.caption(f"{m['name']} · {m['created_at']}")
                    st.write(m["body"])
                reason=st.selectbox("سبب النزاع",["لم تصل القطعة","القطعة مختلفة عن الوصف","مشكلة في الدفع","سبب آخر"],key=f"reason{o['id']}")
                details=st.text_area("تفاصيل النزاع",key=f"detail{o['id']}")
                if st.button("فتح نزاع",key=f"dispute{o['id']}"):
                    with db() as con:
                        con.execute("INSERT INTO disputes(order_id,user_id,reason,details,created_at) VALUES(?,?,?,?,?)",
                                    (o["id"],u["id"],reason,details,now()))
                        con.execute("UPDATE orders SET status='disputed',updated_at=? WHERE id=?",(now(),o["id"]))
                    st.success("تم تسجيل النزاع.")
                    st.rerun()

def messages_page():
    header()
    if not require_login(): return
    u=current_user()
    with db() as con:
        rows=con.execute("""SELECT m.*,a.name sender_name,b.name receiver_name
                            FROM messages m JOIN users a ON a.id=m.sender_id JOIN users b ON b.id=m.receiver_id
                            WHERE m.sender_id=? OR m.receiver_id=? ORDER BY m.id DESC""",(u["id"],u["id"])).fetchall()
    if not rows:
        st.info("لا توجد رسائل. يمكنك مراسلة الطرف الآخر من تفاصيل طلب الشراء.")
    for m in rows:
        with st.container(border=True):
            st.caption(f"طلب #{m['order_id']} · {m['sender_name']} → {m['receiver_name']} · {m['created_at']}")
            st.write(m["body"])
def account_page():
    header()
    if not require_login(): return
    u=current_user()
    st.subheader("حسابي")
    st.write(f"**الاسم:** {u['name']}")
    st.write(f"**البريد:** {u['email']}")
    st.write(f"**الهاتف:** {u['phone'] or 'غير محدد'}")
    st.write(f"**نوع الحساب:** {'بائع' if u['role']=='seller' else 'مشتري' if u['role']=='buyer' else 'مدير'}")
    if u["role"]=="seller":
        st.write(f"**حالة التوثيق:** {'موثق ✓' if u['verified'] else u['verification_status']}")
        st.subheader("طلب توثيق حساب البائع")
        with st.form("verify_seller"):
            doc_type=st.selectbox("نوع الوثيقة",["السجل التجاري","بطاقة التعريف","وثيقة إثبات النشاط","وثيقة أخرى"])
            doc=st.file_uploader("تحميل الوثيقة",type=["jpg","jpeg","png","pdf"])
            ok=st.form_submit_button("إرسال طلب التوثيق")
        if ok:
            if not doc: st.error("حمّل الوثيقة أولاً.")
            else:
                path=save_upload(doc,"verification")
                with db() as con:
                    con.execute("INSERT INTO verification_docs(user_id,doc_type,file_path,status,created_at) VALUES(?,?,?,?,?)",
                                (u["id"],doc_type,path,"pending",now()))
                    con.execute("UPDATE users SET verification_status='pending' WHERE id=?",(u["id"],))
                st.success("تم إرسال الوثيقة للمراجعة.")
                st.rerun()
    with db() as con:
        mine=con.execute("SELECT * FROM products WHERE seller_id=? ORDER BY id DESC",(u["id"],)).fetchall()
    if mine:
        st.subheader("إعلاناتي")
        for p in mine:
            with st.container(border=True):
                st.write(f"**{p['title']}** — {money(p['price'])} — {'متاح' if p['available'] else 'غير متاح'}")
                if st.button("إيقاف / إعادة تفعيل الإعلان",key=f"toggle{p['id']}"):
                    with db() as con: con.execute("UPDATE products SET available=? WHERE id=?",(0 if p["available"] else 1,p["id"]))
                    st.rerun()

def admin_verification():
    header()
    u=current_user()
    if not u or u["role"]!="admin": st.error("هذه الصفحة للإدارة فقط."); return
    st.subheader("مراجعة توثيق البائعين")
    with db() as con:
        docs=con.execute("""SELECT d.*,u.name,u.email FROM verification_docs d JOIN users u ON u.id=d.user_id
                            WHERE d.status='pending' ORDER BY d.id""").fetchall()
    if not docs: st.info("لا توجد طلبات توثيق معلقة.")
    for d in docs:
        with st.container(border=True):
            st.write(f"**{d['name']}** · {d['email']} · {d['doc_type']}")
            fp=APP_DIR / d["file_path"] if d["file_path"] else None
            if fp and fp.exists() and fp.suffix.lower() in [".jpg",".jpeg",".png",".webp"]: st.image(str(fp),width=300)
            elif fp and fp.exists(): st.write("تم إرفاق ملف PDF.")
            c1,c2=st.columns(2)
            if c1.button("قبول التوثيق",key=f"approve{d['id']}"):
                with db() as con:
                    con.execute("UPDATE verification_docs SET status='approved' WHERE id=?",(d["id"],))
                    con.execute("UPDATE users SET verified=1,verification_status='approved' WHERE id=?",(d["user_id"],))
                st.rerun()
            if c2.button("رفض الوثيقة",key=f"decline{d['id']}"):
                with db() as con:
                    con.execute("UPDATE verification_docs SET status='rejected' WHERE id=?",(d["id"],))
                    con.execute("UPDATE users SET verification_status='rejected' WHERE id=?",(d["user_id"],))
                st.rerun()

def admin_orders():
    header()
    u=current_user()
    if not u or u["role"]!="admin": st.error("هذه الصفحة للإدارة فقط."); return
    st.subheader("متابعة جميع الطلبات")
    with db() as con:
        rows=con.execute("""SELECT o.*,p.title,b.name buyer,s.name seller FROM orders o
                            JOIN products p ON p.id=o.product_id JOIN users b ON b.id=o.buyer_id
                            JOIN users s ON s.id=o.seller_id ORDER BY o.id DESC""").fetchall()
    for o in rows:
        with st.container(border=True):
            st.write(f"**طلب #{o['id']} — {o['title']}**")
            st.write(f"{o['buyer']} ← {o['seller']} | {money(o['total'])} | {o['status']}")

def admin_disputes():
    header()
    u=current_user()
    if not u or u["role"]!="admin": st.error("هذه الصفحة للإدارة فقط."); return
    st.subheader("إدارة النزاعات")
    with db() as con:
        rows=con.execute("""SELECT d.*,u.name FROM disputes d JOIN users u ON u.id=d.user_id ORDER BY d.id DESC""").fetchall()
    if not rows: st.info("لا توجد نزاعات.")
    for d in rows:
        with st.container(border=True):
            st.write(f"**نزاع #{d['id']} — طلب #{d['order_id']}**")
            st.write(f"{d['name']} · {d['reason']} · الحالة: {d['status']}")
            st.write(d["details"] or "")
            if d["status"]=="open":
                if st.button("إغلاق النزاع",key=f"close{d['id']}"):
                    with db() as con:
                        con.execute("UPDATE disputes SET status='closed' WHERE id=?",(d["id"],))
                        con.execute("UPDATE orders SET status='completed',updated_at=? WHERE id=?",(now(),d["order_id"]))
                    st.rerun()

sidebar()
page=st.session_state.page
if page=="الرئيسية": home()
elif page=="تصفح القطع": browse()
elif page=="أضف قطعة": add_product()
elif page=="طلباتي": orders_page()
elif page=="رسائلي": messages_page()
elif page=="حسابي": account_page()
elif page=="إدارة التوثيق": admin_verification()
elif page=="إدارة الطلبات": admin_orders()
elif page=="إدارة النزاعات": admin_disputes()
else: home()

st.markdown("---")
st.caption("قطعك © 2026 — نموذج أولي تجريبي. لا تُدخل بيانات دفع أو وثائق حساسة حقيقية قبل تأمين الاستضافة ومراجعة النظام.")
