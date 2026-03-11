# store_db.py — Central DB for Timeless Focus (CTk + SQLite) — plain password only
import os, sqlite3, uuid, datetime

# ====== Paths ======
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE  = os.path.join(BASE_DIR, "watch_store.db")

# ====== Utils ======
def short_id(n=10) -> str:
    return uuid.uuid4().hex[:n].upper()

def now_str():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def ensure_dir(path):
    os.makedirs(path, exist_ok=True)
    return path

VAT_RATE = 0.07  # ใช้เผื่อส่วนอื่นที่ต้องคำนวณ VAT

# ========================= DB LAYER =========================
class DB:
    def __init__(self, path=DB_FILE):
        self.path = path
        self._ensure()

    # ---- Low-level connection ----
    def _conn(self):
        con = sqlite3.connect(self.path)
        con.execute("PRAGMA foreign_keys = ON;")
        con.execute("PRAGMA journal_mode = WAL;")
        con.execute("PRAGMA synchronous = NORMAL;")
        con.execute("PRAGMA temp_store = MEMORY;")
        return con

    # --- เมธอดช่วยเช็ค/เพิ่มคอลัมน์อย่างปลอดภัย ---
    def _add_column_if_missing(self, table, coldef):
        # coldef ตัวอย่าง: ("is_new", "INTEGER NOT NULL DEFAULT 0")
        col, decl = coldef
        cur = sqlite3.connect(self.path).cursor()
        cur.execute(f"PRAGMA table_info({table})")
        cols = [r[1].lower() for r in cur.fetchall()]
        if col.lower() not in cols:
            cur.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
            cur.connection.commit()
        cur.connection.close()

    # ---- Bootstrap schema + indices ----
    def _ensure(self):
        with self._conn() as con:
            cur = con.cursor()

            # base tables (users ใช้คอลัมน์ password ตรง ๆ)
            cur.execute("""
            CREATE TABLE IF NOT EXISTS users(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE,
                email TEXT, phone TEXT,
                role TEXT, password TEXT,
                profile_image TEXT,
                contact_line TEXT, contact_fb TEXT, contact_ig TEXT
            )""")

            cur.execute("""
            CREATE TABLE IF NOT EXISTS products(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                brand TEXT, model TEXT,
                name TEXT, price REAL,
                desc TEXT, image TEXT,
                stock INTEGER DEFAULT 0,
                out_of_stock INTEGER DEFAULT 0
            )""")

            cur.execute("""
            CREATE TABLE IF NOT EXISTS orders(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_code TEXT,
                user_id INTEGER,
                created_at TEXT,
                fulfillment TEXT,
                payment TEXT,
                amount REAL,
                status TEXT
            )""")

            cur.execute("""
            CREATE TABLE IF NOT EXISTS order_items(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER,
                product_id INTEGER,
                name TEXT, price REAL, qty INTEGER, line_total REAL
            )""")

            # --- คอลัมน์เสริมใน orders (เช็ค/เพิ่มที่ละคอลัมน์) ---
            def add_order_col(name, ddl_type):
                cur.execute("PRAGMA table_info(orders)")
                existing = {r[1].lower() for r in cur.fetchall()}
                if name.lower() not in existing:
                    try:
                        cur.execute(f"ALTER TABLE orders ADD COLUMN {name} {ddl_type}")
                    except sqlite3.OperationalError:
                        pass

            add_order_col("slip_image",   "TEXT")
            add_order_col("customer_name","TEXT")
            add_order_col("phone",        "TEXT")
            add_order_col("address",      "TEXT")
            add_order_col("note",         "TEXT")

            # receipts
            cur.execute("""
            CREATE TABLE IF NOT EXISTS receipts(
                id TEXT PRIMARY KEY,
                order_id INTEGER,
                created_at TEXT,
                customer_name TEXT,
                phone TEXT,
                address TEXT,
                note TEXT,
                fulfillment TEXT,
                payment TEXT,
                subtotal REAL,
                vat REAL,
                grand_total REAL,
                slip_image TEXT,
                pdf_path TEXT
            )""")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_receipts_order ON receipts(order_id)")

            # contact messages
            cur.execute("""
            CREATE TABLE IF NOT EXISTS contact_messages(
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT,
                user_id    INTEGER,
                name       TEXT,
                email      TEXT,
                message    TEXT,
                status     TEXT DEFAULT 'new'
            )""")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_cmsg_created ON contact_messages(created_at)")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_cmsg_status  ON contact_messages(status)")

            # indices
            cur.execute("CREATE INDEX IF NOT EXISTS idx_products_brand ON products(brand)")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_products_model ON products(model)")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_products_name  ON products(name)")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_orders_user   ON orders(user_id)")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_items_order   ON order_items(order_id)")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_orders_created ON orders(created_at)")
            cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_orders_code ON orders(order_code)")

            # อีเมล: ทำ unique index (ถ้าข้อมูลซ้ำจะสร้างไม่ได้ — ข้าม)
            try:
                cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_users_email ON users(email)")
            except sqlite3.OperationalError:
                pass

            # ---- แน่ใจว่ามีคอลัมน์ password ใน users ----
            cur.execute("PRAGMA table_info(users)")
            ucols = {r[1].lower() for r in cur.fetchall()}
            if "password" not in ucols:
                try:
                    cur.execute("ALTER TABLE users ADD COLUMN password TEXT")
                except sqlite3.OperationalError:
                    pass

            con.commit()

        # ---- เพิ่มคอลัมน์ใหม่ใน products ให้รองรับฟีเจอร์หน้าแสดงสินค้า ----
        try:
            self._add_column_if_missing("products", ("is_new",  "INTEGER NOT NULL DEFAULT 0"))
            self._add_column_if_missing("products", ("is_best", "INTEGER NOT NULL DEFAULT 0"))
            self._add_column_if_missing("products", ("tag",     "TEXT DEFAULT 'ALL'"))
        except Exception:
            pass

        self._seed()

    # ---- Seed demo data (safe idempotent) ----
    def _seed(self):
        with self._conn() as con:
            cur = con.cursor()

            # admin default
            cur.execute("SELECT id FROM users WHERE role='admin' LIMIT 1")
            if not cur.fetchone():
                cur.execute(
                    """INSERT INTO users(username,email,phone,role,password,profile_image,contact_line,contact_fb,contact_ig)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    ("admin001","admin@timelessfocus.com","0000000000","admin","Admin123",
                     "", "@store_line", "fb.me/timelessfocus", "ig:@timelessfocus")
                )

            # customer default
            cur.execute("SELECT COUNT(*) FROM users WHERE role='customer'")
            if cur.fetchone()[0] == 0:
                cur.execute(
                    """INSERT INTO users(username,email,phone,role,password,profile_image,contact_line,contact_fb,contact_ig)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    ("focus001","focus001@gmail.com","0610811776","customer","Focus123",
                     "", "focus_line_id", "fb.me/focus", "ig:@focus")
                )

            # sample products
            cur.execute("SELECT COUNT(*) FROM products")
            if cur.fetchone()[0] == 0:
                demo = [
                    ("CASIO","G-SHOCK","GMA-P2110-1A", 6000,  "ดีไซน์เรียบ เท่ กันกระแทก", None, 5, 0),
                    ("CASIO","EDIFICE","ECB-2000",     7800,  "โครโนกราฟสปอร์ต",         None, 3, 0),
                    ("SEIKO","Prospex","Turtle SRPE93",12000, "ดำน้ำ 200m",               None, 2, 0),
                    ("SEIKO","Presage","Cocktail Time",15000, "หน้าปัดวิบวับ",            None, 1, 0),
                    ("GUESS","Dress","GW0505",          4500, "หรูหราในงบ",               None, 4, 0),
                    ("ADIDAS","Originals","Project One",3200, "สายลำลอง",                 None, 6, 0),
                ]
                cur.executemany(
                    "INSERT INTO products(brand,model,name,price,desc,image,stock,out_of_stock) VALUES (?,?,?,?,?,?,?,?)",
                    demo
                )
            con.commit()

    # ---------------- Users ----------------
    def get_user_by_username(self, username):
        with self._conn() as con:
            cur = con.cursor()
            cur.execute("""SELECT id,username,email,phone,role,
                                  COALESCE(profile_image,''), COALESCE(contact_line,''), 
                                  COALESCE(contact_fb,''), COALESCE(contact_ig,'')
                           FROM users WHERE username=?""", (username,))
            r = cur.fetchone()
            if not r: return None
            return dict(
                id=r[0], username=r[1], email=r[2], phone=r[3], role=r[4],
                profile_image=r[5], contact_line=r[6], contact_fb=r[7], contact_ig=r[8]
            )

    def get_user_by_email(self, email: str):
        with self._conn() as con:
            cur = con.cursor()
            cur.execute("""SELECT id,username,email,phone,role,
                                  COALESCE(profile_image,''), COALESCE(contact_line,''), 
                                  COALESCE(contact_fb,''), COALESCE(contact_ig,'')
                           FROM users WHERE LOWER(email)=LOWER(?)""", (email.strip(),))
            r = cur.fetchone()
            if not r: return None
            return dict(
                id=r[0], username=r[1], email=r[2], phone=r[3], role=r[4],
                profile_image=r[5], contact_line=r[6], contact_fb=r[7], contact_ig=r[8]
            )

    def get_user_by_email_for_auth(self, email: str):
        """ใช้สำหรับตรวจรหัสผ่าน (plain-text)"""
        with self._conn() as con:
            cur = con.cursor()
            cur.execute("""SELECT id,username,email,phone,role,password,profile_image
                           FROM users WHERE LOWER(email)=LOWER(?)""", (email.strip(),))
            r = cur.fetchone()
            if not r: return None
            return dict(id=r[0], username=r[1], email=r[2], phone=r[3], role=r[4],
                        password=r[5] or "", profile_image=r[6] or "")

    def get_user_by_login(self, login_id: str):
        login_id = (login_id or "").strip()
        if not login_id:
            return None
        if "@" in login_id:
            return self.get_user_by_email(login_id) or self.get_user_by_username(login_id)
        else:
            return self.get_user_by_username(login_id) or self.get_user_by_email(login_id)

    def verify_login_plain(self, email: str, password: str):
        u = self.get_user_by_email_for_auth(email)
        if not u: return None
        return u if (password or "") == (u["password"] or "") else None

    def update_user_contacts(self, uid, email, phone):
        with self._conn() as con:
            con.execute("UPDATE users SET email=?, phone=? WHERE id=?", (email, phone, uid))
            con.commit()

    def set_user_avatar(self, uid, path):
        with self._conn() as con:
            con.execute("UPDATE users SET profile_image=? WHERE id=?", (path, uid))
            con.commit()

    def update_user_profile(self, user_id: int, email: str, phone: str, profile_image: str | None):
        with self._conn() as con:
            con.execute("""
                UPDATE users
                   SET email        = ?,
                       phone        = ?,
                       profile_image= COALESCE(?, profile_image)
                 WHERE id = ?
            """, (email.strip(), phone.strip(), (profile_image or None), int(user_id)))
            con.commit()

    def update_user_password_plain(self, user_id: int, new_password: str):
        with self._conn() as con:
            con.execute("UPDATE users SET password=? WHERE id=?", (new_password or "", int(user_id)))
            con.commit()

    def get_admin(self):
        with self._conn() as con:
            cur = con.cursor()
            cur.execute("""SELECT username,email,phone,profile_image,contact_line,contact_fb,contact_ig
                           FROM users WHERE role='admin' ORDER BY id LIMIT 1""")
            r = cur.fetchone()
            if not r: return None
            return dict(username=r[0], email=r[1], phone=r[2], profile_image=r[3],
                        contact_line=r[4], contact_fb=r[5], contact_ig=r[6])

    # ---------------- Products ----------------
    def list_products(self, q=None, brand=None, model=None, only_new=False, only_best=False):
        con = sqlite3.connect(self.path); con.row_factory = sqlite3.Row
        cur = con.cursor()
        where, args = ["1=1"], []
        if q:
            where.append("(name LIKE ? OR brand LIKE ? OR model LIKE ?)")
            args += [f"%{q}%", f"%{q}%", f"%{q}%"]
        if brand:
            where.append("brand = ?"); args.append(brand)
        if model:
            where.append("model = ?"); args.append(model)
        if only_new:
            where.append("is_new = 1")
        if only_best:
            where.append("is_best = 1")

        sql = f"""SELECT id, name, brand, model, price, stock, image,
                        COALESCE(out_of_stock,0) AS out_of_stock,
                        COALESCE(is_new,0)  AS is_new,
                        COALESCE(is_best,0) AS is_best
                FROM products
                WHERE {" AND ".join(where)}
                ORDER BY id DESC"""
        rows = cur.execute(sql, args).fetchall()
        con.close()
        return [dict(r) for r in rows]

    def get_product(self, pid):
        with self._conn() as con:
            cur = con.cursor()
            cur.execute("SELECT id,brand,model,name,price,desc,image,stock,out_of_stock FROM products WHERE id=?", (pid,))
            r = cur.fetchone()
            if not r: return None
            return dict(id=r[0], brand=r[1], model=r[2], name=r[3], price=r[4],
                        desc=r[5], image=r[6], stock=r[7], out_of_stock=bool(r[8]))

    # ---------------- Orders ----------------
    def create_order(self, user_id, fulfillment, payment, cart_items, slip_path=None,
                     customer_name="", phone="", address="", note=""):
        created = now_str()
        code = "ORD-" + short_id(8)
        amount = sum(float(i["price"]) * int(i["qty"]) for i in cart_items)

        with self._conn() as con:
            cur = con.cursor()
            cur.execute("""INSERT INTO orders(order_code,user_id,created_at,fulfillment,payment,amount,status,
                                              slip_image,customer_name,phone,address,note)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                        (code, user_id, created, fulfillment, payment, amount, "กำลังรอดำเนินการ",
                         slip_path, customer_name, phone, address, note))
            order_id = cur.lastrowid
            for it in cart_items:
                qty = int(it["qty"])
                price = float(it["price"])
                cur.execute("""INSERT INTO order_items(order_id,product_id,name,price,qty,line_total)
                               VALUES (?,?,?,?,?,?)""",
                            (order_id, it["product_id"], it["name"], price, qty, price*qty))
                # ตัดสต็อก (กันค่าติดลบด้วย MAX)
                cur.execute("UPDATE products SET stock = MAX(0, stock - ?) WHERE id=?", (qty, it["product_id"]))
                cur.execute("UPDATE products SET out_of_stock = CASE WHEN stock<=0 THEN 1 ELSE 0 END WHERE id=?",
                            (it["product_id"],))
            con.commit()
        return dict(order_id=order_id, order_code=code, amount=amount, created_at=created)

    def list_orders_of_user(self, uid):
        with self._conn() as con:
            cur = con.cursor()
            cur.execute("""SELECT id,order_code,created_at,fulfillment,payment,amount,status
                           FROM orders WHERE user_id=? ORDER BY id DESC""", (uid,))
            rows = cur.fetchall()
            return [dict(id=r[0], order_code=r[1], created_at=r[2], fulfillment=r[3],
                         payment=r[4], amount=r[5], status=r[6]) for r in rows]

    def get_order(self, oid):
        with self._conn() as con:
            cur = con.cursor()
            cur.execute("""SELECT id,order_code,created_at,fulfillment,payment,amount,status,user_id,
                                  COALESCE(slip_image,''), COALESCE(customer_name,''), COALESCE(phone,''), 
                                  COALESCE(address,''), COALESCE(note,'')
                           FROM orders WHERE id=?""", (oid,))
            r = cur.fetchone()
            if not r: 
                return None
            cur.execute("""SELECT product_id,name,price,qty,line_total
                           FROM order_items WHERE order_id=?""", (oid,))
            items = [dict(product_id=i[0], name=i[1], price=i[2], qty=i[3], line_total=i[4]) for i in cur.fetchall()]

        return dict(id=r[0], order_code=r[1], created_at=r[2], fulfillment=r[3],
                    payment=r[4], amount=r[5], status=r[6], user_id=r[7], slip_image=r[8],
                    customer_name=r[9], phone=r[10], address=r[11], note=r[12], items=items)

    # ---- Admin: Update / Cancel with restock ----
    def update_order_status(self, order_id: int, new_status: str, restock_on_cancel: bool = True) -> bool:
        """
        เปลี่ยนสถานะออเดอร์
        - ถ้า new_status เป็น 'ยกเลิก' หรือ 'cancelled' และยังไม่ถูกยกเลิกมาก่อน → คืนสต็อกตามรายการในออเดอร์
        คืนค่า True ถ้าอัปเดตสำเร็จ / False ถ้าไม่พบออเดอร์
        """
        new_status = (new_status or "").strip()
        cancel_words = {"ยกเลิก", "cancelled", "canceled"}

        with self._conn() as con:
            cur = con.cursor()
            cur.execute("SELECT status FROM orders WHERE id=?", (int(order_id),))
            row = cur.fetchone()
            if not row:
                return False
            old_status = (row[0] or "").strip()

            # ถ้าจากเดิมยังไม่ใช่ยกเลิก และจะเปลี่ยนเป็นยกเลิก -> คืนสต็อก
            if (old_status.lower() not in cancel_words) and (new_status.lower() in cancel_words) and restock_on_cancel:
                cur.execute("SELECT product_id, qty FROM order_items WHERE order_id=?", (int(order_id),))
                for pid, qty in cur.fetchall():
                    qty = int(qty or 0)
                    if qty <= 0:
                        continue
                    # เพิ่มสต็อกคืน
                    cur.execute("UPDATE products SET stock = stock + ? WHERE id=?", (qty, pid))
                    # ถ้ามีสต็อกมากกว่า 0 ให้ปลด out_of_stock
                    cur.execute("UPDATE products SET out_of_stock = CASE WHEN stock>0 THEN 0 ELSE out_of_stock END WHERE id=?", (pid,))

            # อัปเดตสถานะ
            cur.execute("UPDATE orders SET status=? WHERE id=?", (new_status, int(order_id)))
            con.commit()
        return True

    def admin_cancel_order(self, order_id: int) -> bool:
        """ช็อตคัทสำหรับยกเลิกออเดอร์โดยคืนสต็อก"""
        return self.update_order_status(order_id, "ยกเลิก", restock_on_cancel=True)

    # ---------------- Receipts ----------------
    def save_receipt_row(self, rcpt_id, order, subtotal, vat, grand, pdf_path):
        with self._conn() as con:
            con.execute("""
                INSERT OR REPLACE INTO receipts(id, order_id, created_at, customer_name, phone, address, note,
                                                fulfillment, payment, subtotal, vat, grand_total, slip_image, pdf_path)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (rcpt_id, order["id"], now_str(), order.get("customer_name",""), order.get("phone",""),
                  order.get("address",""), order.get("note",""), order.get("fulfillment",""),
                  order.get("payment",""), float(subtotal), float(vat), float(grand),
                  order.get("slip_image",""), pdf_path))
            con.commit()

    # ใน store_db.py ภายใน class DB:
    def set_product_flags(self, product_id: int, is_new: bool = False, is_best: bool = False):
        """อัปเดตคอลัมน์ tag ของสินค้าให้ตรงกับธง NEW/BEST (ALL ถ้าไม่ติดธง)"""
        tag = "ALL"
        if is_new:  tag = "NEW ARRIVALS"
        if is_best: tag = "BEST SELLERS"  # ถ้าทั้งคู่ true คุณจะเลือกกติกาเองได้
        con = sqlite3.connect(self.path)
        try:
            cur = con.cursor()
            cur.execute("UPDATE products SET tag=? WHERE id=?", (tag, product_id))
            con.commit()
        finally:
            con.close()


    # ---------------- Contact Messages ----------------
    def create_contact_message(self, user_id: int | None, name: str, email: str, message: str) -> int:
        created = now_str()
        with self._conn() as con:
            cur = con.cursor()
            cur.execute(
                """INSERT INTO contact_messages(created_at,user_id,name,email,message,status)
                   VALUES (?,?,?,?,?,?)""",
                (created, int(user_id or 0), name.strip(), email.strip(), message.strip(), "new")
            )
            con.commit()
            return cur.lastrowid

    def list_contact_messages(self, status: str | None = None, limit: int = 100, offset: int = 0):
        sql = "SELECT id, created_at, user_id, name, email, message, status FROM contact_messages"
        args = []
        if status:
            sql += " WHERE status=?"; args.append(status)
        sql += " ORDER BY id DESC LIMIT ? OFFSET ?"
        args += [int(limit), int(offset)]
        with self._conn() as con:
            cur = con.cursor()
            cur.execute(sql, tuple(args))
            rows = cur.fetchall()
            return [
                dict(id=r[0], created_at=r[1], user_id=r[2], name=r[3],
                     email=r[4], message=r[5], status=r[6])
                for r in rows
            ]
