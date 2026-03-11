# ===== Imports (top) =====
import os
import sqlite3
import datetime
import tkinter as tk
from tkinter import messagebox, filedialog
from PIL import Image, ImageTk
import customtkinter as ctk
import sys
sys.path.append(r"C:\Users\fokas\OneDrive\Desktop\python\PROJECT")
from store_db import DB, DB_FILE, VAT_RATE

# ===== Pull shared DB settings from store_db =====
from store_db import DB, DB_FILE, VAT_RATE  # <- สำคัญ: ใช้ DB เดียวกับฝั่งลูกค้า

# ===== THEME =====
ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

APP_TITLE   = "TIMELESS FOCUS — Admin (CTk + SQLite)"
BASE_W, BASE_H = 1366, 768

BAR_H       = 56
BAR_BG      = "#000000"
BAR_FG      = "#FFFFFF"

INK         = "#0F172A"
SUBINK      = "#334155"
ACCENT      = "#111827"
BORDER      = "#CBD5E1"
BG_COLOR    = "#ECEFF3"

ALLOWED_BRANDS = ["CASIO", "SEIKO", "GUESS", "ADIDAS"]

# ===== Tag Normalizer (ALL / NEW ARRIVALS / BEST SELLERS) =====
def _norm_tag(s: str) -> str:
    t = (s or "ALL").strip().upper().replace("-", " ").replace("_", " ")
    t = " ".join(t.split())  # บีบช่องว่างซ้ำ
    if t in ("NEW", "NEW ARRIVAL", "NEW ARRIVALS", "NEWARRIVALS", "HOT NEW"):
        return "NEW ARRIVALS"
    if t in ("BEST", "BEST SELLER", "BEST SELLERS", "BESTSELLERS", "HOT", "HOT SELLER", "HOT SELLERS"):
        return "BEST SELLERS"
    return "ALL"

# ===== Utilities (consolidated) =====
def now_ts() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def connect_db():
    con = sqlite3.connect(DB_FILE)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA foreign_keys=ON;")
        con.execute("PRAGMA journal_mode=WAL;")
        con.execute("PRAGMA synchronous=NORMAL;")
    except Exception:
        pass
    return con

def _table_cols(table: str) -> list[str]:
    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute(f"PRAGMA table_info({table})")
        return [r[1].lower() for r in cur.fetchall()]
    finally:
        con.close()

def _has_column(table: str, col: str) -> bool:
    try:
        return col.lower() in _table_cols(table)
    except Exception:
        return False

def add_column_if_missing(table: str, col: str, decl: str):
    if not _has_column(table, col):
        con = connect_db()
        try:
            cur = con.cursor()
            cur.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
            con.commit()
        finally:
            con.close()

def user_coalesce_expr(table_alias: str, fallback: str) -> str:
    cols = set(_table_cols("users"))
    parts = []
    if "name"      in cols: parts.append(f"{table_alias}.name")
    if "username"  in cols: parts.append(f"{table_alias}.username")
    if "email"     in cols: parts.append(f"{table_alias}.email")
    parts.append(fallback)
    return "COALESCE(" + ",".join(parts) + ")"

# ไม่สร้าง/ทับตารางหลักของลูกค้า — แค่แน่ใจว่ามีตาราง/คอลัมน์เสริมที่ต้องใช้
def ensure_min_schema():
    con = connect_db()
    try:
        cur = con.cursor()

        # --- receipts ---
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
            )
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_receipts_order ON receipts(order_id)")

        # --- contact_messages ---
        cur.execute("""
            CREATE TABLE IF NOT EXISTS contact_messages(
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT,
                user_id    INTEGER,
                name       TEXT,
                email      TEXT,
                message    TEXT,
                status     TEXT DEFAULT 'new'
            )
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS idx_cmsg_created ON contact_messages(created_at)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_cmsg_status  ON contact_messages(status)")
        con.commit()
    finally:
        con.close()

    # --- orders columns (รองรับชื่อเก่า/ใหม่) ---
    add_column_if_missing("orders", "delivery_method", "TEXT")
    add_column_if_missing("orders", "payment_method",  "TEXT")
    add_column_if_missing("orders", "slip_path",       "TEXT")

    add_column_if_missing("orders", "customer_name", "TEXT")
    add_column_if_missing("orders", "phone",         "TEXT")
    add_column_if_missing("orders", "address",       "TEXT")
    add_column_if_missing("orders", "note",          "TEXT")
    add_column_if_missing("orders", "fulfillment",   "TEXT")
    add_column_if_missing("orders", "payment",       "TEXT")
    add_column_if_missing("orders", "slip_image",    "TEXT")
    add_column_if_missing("orders", "status",        "TEXT")
    add_column_if_missing("orders", "restock_done",  "INTEGER DEFAULT 0")  # กันคืนซ้ำ

    # --- products: tag เพื่อจัดหมวด ---
    add_column_if_missing("products", "tag", "TEXT DEFAULT 'ALL'")

    # --- created_at ---
    for t in ("users","products","orders","receipts","contact_messages"):
        add_column_if_missing(t, "created_at", "TEXT")

    # --- backfill / map ---
    con = connect_db()
    try:
        cur = con.cursor()
        for t in ("users","products","orders","receipts","contact_messages"):
            try:
                cur.execute(
                    f"UPDATE {t} SET created_at=? WHERE created_at IS NULL OR TRIM(created_at)=''",
                    (now_ts(),)
                )
            except Exception:
                pass

        try:
            cur.execute("""
                UPDATE orders
                   SET slip_image = COALESCE(slip_image, slip_path)
                 WHERE (slip_image IS NULL OR TRIM(slip_image)='') AND slip_path IS NOT NULL
            """)
        except Exception:
            pass
        try:
            cur.execute("""
                UPDATE orders
                   SET payment = COALESCE(payment, payment_method)
                 WHERE (payment IS NULL OR TRIM(payment)='') AND payment_method IS NOT NULL
            """)
        except Exception:
            pass
        try:
            cur.execute("""
                UPDATE orders
                   SET fulfillment = COALESCE(fulfillment, delivery_method)
                 WHERE (fulfillment IS NULL OR TRIM(fulfillment)='') AND delivery_method IS NOT NULL
            """)
        except Exception:
            pass

        # === normalize legacy product tags (one-time) ===
        try:
            # ว่าง/NULL -> ALL
            cur.execute("UPDATE products SET tag='ALL' WHERE tag IS NULL OR TRIM(tag)=''")
            # NEW family → NEW ARRIVALS
            cur.execute("""
                UPDATE products
                   SET tag='NEW ARRIVALS'
                 WHERE UPPER(TRIM(REPLACE(REPLACE(tag,'-',' '),'_',' '))) IN (
                    'NEW','NEW ARRIVAL','NEW ARRIVALS','NEWARRIVALS','HOT NEW'
                 )
            """)
            # BEST family → BEST SELLERS
            cur.execute("""
                UPDATE products
                   SET tag='BEST SELLERS'
                 WHERE UPPER(TRIM(REPLACE(REPLACE(tag,'-',' '),'_',' '))) IN (
                    'BEST','BEST SELLER','BEST SELLERS','BESTSELLERS','HOT','HOT SELLER','HOT SELLERS'
                 )
            """)
        except Exception:
            pass

        con.commit()
    finally:
        con.close()

# ===== Pages =====
class DashboardPage(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=BG_COLOR)
        self._built = False

    def refresh(self):
        if self._built:
            self._load_stats(); self._render_stats(); self.report.refresh(); return
        self._built = True

        ctk.CTkLabel(self, text="Dashboard", font=("Segoe UI", 20, "bold"),
                     text_color=INK).pack(anchor="w", padx=16, pady=(16,8))

        # KPI cards
        self.kpi_wrap = ctk.CTkFrame(self, fg_color="transparent"); self.kpi_wrap.pack(fill="x", padx=16)
        self.cards = []
        for _ in range(4):
            c = ctk.CTkFrame(self.kpi_wrap, fg_color="white", corner_radius=16)
            c.pack(side="left", expand=True, fill="x", padx=8, pady=8); self.cards.append(c)

        # Sales report
        self.report = SalesReportFrame(self)
        self.report.pack(fill="both", expand=True, padx=16, pady=10)

        self._load_stats(); self._render_stats()

    def _load_stats(self):
        con = connect_db(); cur = con.cursor()
        try:
            cur.execute("SELECT COUNT(*) FROM products"); self.total_products = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM orders");   self.total_orders   = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM users WHERE role='customer'"); self.total_customers = cur.fetchone()[0]
            cur.execute("""SELECT IFNULL(SUM(oi.qty*oi.price),0)
                           FROM orders o LEFT JOIN order_items oi ON oi.order_id=o.id""")
            self.sum_sales = cur.fetchone()[0] or 0
        finally:
            con.close()

    def _render_stats(self):
        items = [("สินค้าทั้งหมด", self.total_products),
                 ("ออเดอร์ทั้งหมด", self.total_orders),
                 ("ยอดขายรวม (฿)", f"{self.sum_sales:,.2f}"),
                 ("ลูกค้าทั้งหมด", self.total_customers)]
        for card, (t, v) in zip(self.cards, items):
            for w in card.winfo_children(): w.destroy()
            ctk.CTkLabel(card, text=t, text_color=SUBINK).pack(anchor="w", padx=16, pady=(14,2))
            ctk.CTkLabel(card, text=str(v), font=("Segoe UI",24,"bold"), text_color=INK).pack(anchor="w", padx=16, pady=(0,14))

class SalesReportFrame(ctk.CTkFrame):
    """สรุปยอดขายรายวัน/เดือน/ปี (จาก orders.created_at + order_items)"""
    def __init__(self, master):
        super().__init__(master, fg_color="white", corner_radius=16)
        self.mode = tk.StringVar(value="Daily")
        self.year = tk.StringVar(value=datetime.datetime.now().strftime("%Y"))
        self.month= tk.StringVar(value=datetime.datetime.now().strftime("%m"))
        self.day  = tk.StringVar(value=datetime.datetime.now().strftime("%d"))

        # toolbar
        tool = ctk.CTkFrame(self, fg_color="transparent")
        tool.pack(fill="x", padx=14, pady=(14,8))

        ctk.CTkSegmentedButton(tool, values=["Daily","Monthly","Yearly"],
                               variable=self.mode, command=self.refresh)\
            .pack(side="left", padx=(0,10))

        # pickers
        self.y_cb = ctk.CTkComboBox(tool, values=[str(y) for y in range(2021, 2036)],
                                    variable=self.year, width=90, command=lambda _=None: self.refresh())
        self.m_cb = ctk.CTkComboBox(tool, values=[f"{m:02d}" for m in range(1,13)],
                                    variable=self.month, width=70, command=lambda _=None: self.refresh())
        self.d_cb = ctk.CTkComboBox(tool, values=[f"{d:02d}" for d in range(1,32)],
                                    variable=self.day, width=70, command=lambda _=None: self.refresh())
        self.y_cb.pack(side="left", padx=4); self.m_cb.pack(side="left", padx=4); self.d_cb.pack(side="left", padx=4)

        ctk.CTkButton(tool, text="Generate", command=self.refresh, height=32).pack(side="left", padx=10)

        # table
        self.table = ctk.CTkScrollableFrame(self, fg_color="#F8FAFC", corner_radius=12, height=360)
        self.table.pack(fill="both", expand=True, padx=14, pady=(0,14))

        self.refresh()

    def refresh(self):
        for w in self.table.winfo_children(): w.destroy()

        # header
        head = ctk.CTkFrame(self.table, fg_color="#EEF2FF", corner_radius=8)
        head.pack(fill="x", padx=10, pady=(10,4))
        def H(t, c): ctk.CTkLabel(head, text=t, text_color=ACCENT).grid(row=0, column=c, sticky="w", padx=10, pady=8)
        H("สินค้า",0); H("จำนวนขาย",1); H("รายได้รวม (฿)",2)

        rows, total_qty, total_amt = self._query_rows()
        for r in rows:
            rowf = ctk.CTkFrame(self.table, fg_color="white")
            rowf.pack(fill="x", padx=10, pady=2)
            ctk.CTkLabel(rowf, text=r["name"] or "-", text_color=INK).grid(row=0, column=0, sticky="w", padx=10, pady=8)
            ctk.CTkLabel(rowf, text=str(r["qty"]), text_color=SUBINK).grid(row=0, column=1, sticky="w",  padx=10, pady=8)
            ctk.CTkLabel(rowf, text=f"฿{r['amt']:,.2f}", text_color=INK).grid(row=0, column=2, sticky="w", padx=10, pady=8)

        # footer total
        foot = ctk.CTkFrame(self.table, fg_color="#F1F5F9")
        foot.pack(fill="x", padx=10, pady=(6,12))
        ctk.CTkLabel(foot, text="รวมทั้งหมด", font=("Segoe UI", 12, "bold"), text_color=ACCENT)\
            .grid(row=0, column=0, sticky="w", padx=10, pady=8)
        ctk.CTkLabel(foot, text=str(total_qty), font=("Segoe UI", 12, "bold"), text_color=ACCENT)\
            .grid(row=0, column=1, sticky="w", padx=10, pady=8)
        ctk.CTkLabel(foot, text=f"฿{total_amt:,.2f}", font=("Segoe UI", 12, "bold"), text_color=ACCENT)\
            .grid(row=0, column=2, sticky="w", padx=10, pady=8)

    def _query_rows(self):
        y, m, d = self.year.get(), self.month.get(), self.day.get()
        mode = self.mode.get()

        where, params = "", []
        if mode == "Daily":
            where = "DATE(o.created_at)=?"
            params = [f"{y}-{m}-{d}"]
        elif mode == "Monthly":
            where = "strftime('%Y-%m', o.created_at)=?"
            params = [f"{y}-{m}"]
        else:  # Yearly
            where = "strftime('%Y', o.created_at)=?"
            params = [y]

        sql = f"""
        SELECT IFNULL(p.name,'-') AS name,
               SUM(oi.qty) AS qty,
               SUM(oi.qty*oi.price) AS amt
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.id
        LEFT JOIN products p ON p.id = oi.product_id
        WHERE {where}
        GROUP BY IFNULL(p.name,'-')
        ORDER BY amt DESC
        """
        con = connect_db(); cur = con.cursor()
        cur.execute(sql, params); rows = [dict(r) for r in cur.fetchall()]

        cur.execute(f"""
            SELECT IFNULL(SUM(oi.qty),0), IFNULL(SUM(oi.qty*oi.price),0)
            FROM orders o JOIN order_items oi ON oi.order_id=o.id
            WHERE {where}
        """, params)
        total_qty, total_amt = cur.fetchone()
        con.close()
        return rows, int(total_qty or 0), float(total_amt or 0.0)

# ===== Products — หน้าในตัว (List <-> Editor) + Brand ComboBox =====
class ProductsPage(ctk.CTkFrame):
    CARD_W = 280
    THUMB  = (180, 180)

    def __init__(self, master, db: DB | None = None):
        super().__init__(master, fg_color=BG_COLOR)
        self.db = db  # เผื่อย้าย CRUD ไปใช้เมธอด DB ภายหลัง
        self._images_cache = {}
        self._build()

    def refresh(self):
        self.show_list()

    # ---------- utilities ----------
    def _brand_values(self):
        return ALLOWED_BRANDS[:]

    def _thumb(self, path):
        if not path or not os.path.exists(path): return None
        key = (path, self.THUMB)
        if key in self._images_cache: return self._images_cache[key]
        try:
            im = Image.open(path); im.thumbnail(self.THUMB)
            ph = ImageTk.PhotoImage(im); self._images_cache[key] = ph; return ph
        except Exception:
            return None

    # ---------- layout ----------
    def _build(self):
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(16,6))
        ctk.CTkLabel(head, text="Products", font=("Segoe UI", 20, "bold"),
                    text_color=INK).pack(anchor="w")

        tool = ctk.CTkFrame(self, fg_color="transparent")
        tool.pack(fill="x", padx=16, pady=(0,8))

        self.q_var = tk.StringVar()
        ent = ctk.CTkEntry(
            tool,
            placeholder_text="ค้นหา ชื่อ / SKU / แบรนด์ ...",
            textvariable=self.q_var, width=320
        )
        ent.pack(side="left", padx=4)
        ent.bind("<Return>", lambda e: self.show_list())

        ctk.CTkButton(tool, text="Search", command=self.show_list, height=36)\
            .pack(side="left", padx=6)
        ctk.CTkButton(tool, text="➕ Add", command=self.open_add,
                    height=36, corner_radius=10)\
            .pack(side="left", padx=8)

        # ไม่มีปุ่มกรอง ALL/NEW/BEST อีกต่อไป

        self.stack = ctk.CTkFrame(self, fg_color="transparent")
        self.stack.pack(fill="both", expand=True, padx=16, pady=10)

        # list view
        self.grid_wrap = ctk.CTkScrollableFrame(
            self.stack, fg_color="#FFFFFF", corner_radius=16, height=560
        )
        self.grid_wrap.place(relx=0, rely=0, relwidth=1, relheight=1)

        # editor view (สร้างตอนเรียกใช้)
        self.editor = None

        self.show_list()

    def open_add(self):
        self.show_editor(mode="add", data=None)

    # ---------- data ----------
    def _fetch_products(self):
        q = (self.q_var.get() or "").strip().lower()
        cols = _table_cols("products")
        has_tag = "tag" in cols
        img_col = "image" if "image" in cols else ("image_path" if "image_path" in cols else "")
        sql_cols = ["id","name","brand","price","stock","created_at"]
        if "sku" in cols:
            sql_cols.insert(1,"sku")
        if img_col:
            sql_cols.append(img_col + " AS image")
        if has_tag:
            sql_cols.append("tag")

        where_parts, params = [], []

        # คำค้นหา (ชื่อ/แบรนด์/sku)
        if q:
            if "sku" in cols:
                where_parts.append("(lower(name) LIKE ? OR lower(brand) LIKE ? OR lower(sku) LIKE ?)")
                params += [f"%{q}%", f"%{q}%", f"%{q}%"]
            else:
                where_parts.append("(lower(name) LIKE ? OR lower(brand) LIKE ?)")
                params += [f"%{q}%", f"%{q}%"]

        # ❌ ไม่มีการกรองตาม tag อีกแล้ว

        where_sql = (" WHERE " + " AND ".join(where_parts)) if where_parts else ""
        sql = f"SELECT {', '.join(sql_cols)} FROM products{where_sql} ORDER BY created_at DESC"

        con = connect_db(); cur = con.cursor()
        cur.execute(sql, tuple(params))
        rows = [dict(r) for r in cur.fetchall()]
        con.close()
        return rows


    # ---------- list view ----------
    def show_list(self):
        if self.editor and self.editor.winfo_exists():
            self.editor.place_forget()
        self.grid_wrap.place(relx=0, rely=0, relwidth=1, relheight=1)

        for w in self.grid_wrap.winfo_children(): w.destroy()
        data = self._fetch_products()

        cols = 3
        for idx, r in enumerate(data):
            card = ctk.CTkFrame(self.grid_wrap, fg_color="#F8FAFC", corner_radius=14, width=self.CARD_W)
            row = idx // cols; col = idx % cols
            card.grid(row=row, column=col, padx=10, pady=10, sticky="n")

            ph = self._thumb(r.get("image"))
            ctk.CTkLabel(card, image=ph, text="(ไม่มีรูป)" if not ph else "")\
                .pack(padx=12, pady=(12, 8))

            name = r.get("name") or "-"
            sku  = r.get("sku") or ""
            tag  = r.get("tag") or "ALL"
            ctk.CTkLabel(card, text=f"{name}", font=("Segoe UI", 13, "bold"), text_color=INK)\
                .pack(padx=12, pady=(0,2))
            if sku:
                ctk.CTkLabel(card, text=f"SKU: {sku}", text_color=SUBINK)\
                    .pack(padx=12, pady=(0,2))
            ctk.CTkLabel(card, text=f"฿{float(r.get('price') or 0):,.2f}", text_color=INK)\
                .pack(padx=12, pady=(0,2))
            ctk.CTkLabel(card, text=f"สต็อก {int(r.get('stock') or 0)} • {tag}", text_color=SUBINK)\
                .pack(padx=12, pady=(0,6))

            btns = ctk.CTkFrame(card, fg_color="transparent"); btns.pack(padx=10, pady=(4,12))
            ctk.CTkButton(btns, text="แก้ไข", width=70,
                          command=lambda r=r: self.show_editor(mode="edit", data=r)).pack(side="left", padx=4)
            ctk.CTkButton(btns, text="ลบ", width=60, fg_color="#DC2626", hover_color="#B91C1C",
                          command=lambda r=r: self._delete(r)).pack(side="left", padx=4)
            ctk.CTkButton(btns, text="สต็อก +", width=80, fg_color="#0EA5E9", hover_color="#0284C7",
                          command=lambda r=r: self._stock_plus(r)).pack(side="left", padx=4)

        for c in range(3): self.grid_wrap.grid_columnconfigure(c, weight=1)

    # ---------- editor view ----------
    def show_editor(self, mode="add", data=None):
        try:
            if self.editor and self.editor.winfo_exists():
                self.editor.destroy()
            self.grid_wrap.place_forget()

            self.editor = ProductEditor(
                self.stack,
                mode=mode,
                data=data or {},
                on_saved=self.show_list,
                db=self.db, 
            )
            self.editor.place(relx=0, rely=0, relwidth=1, relheight=1)
            self.editor.lift()
        except Exception as e:
            messagebox.showerror("Editor Error", f"ไม่สามารถเปิดหน้าแก้ไขสินค้าได้\n{e}")
            self.show_list()

    # ---------- actions ----------
    def _delete(self, data):
        if not messagebox.askyesno("ยืนยัน", f'ต้องการลบ "{data.get("name","")}" ใช่ไหม?'):
            return
        con = connect_db(); cur = con.cursor()
        cur.execute("DELETE FROM products WHERE id=?", (data["id"],))
        con.commit(); con.close(); self.show_list()

    def _stock_plus(self, data):
        top = ctk.CTkToplevel(self)
        top.title("เพิ่มสต็อก")
        top.geometry("320x160+200+140")
        top.grab_set()

        ctk.CTkLabel(
            top,
            text=f"{data.get('name','-')}",
            font=("Segoe UI", 14, "bold")
        ).pack(padx=12, pady=(14, 6))

        amt = tk.StringVar(value="1")
        ctk.CTkEntry(
            top,
            textvariable=amt,
            placeholder_text="จำนวนที่ต้องการเพิ่ม"
        ).pack(fill="x", padx=16, pady=6)

        def do_save():
            try:
                inc = int(float(amt.get()))
            except Exception:
                messagebox.showerror("Error", "กรอกจำนวนเป็นตัวเลข")
                return

            con = connect_db()
            cur = con.cursor()
            cols = _table_cols("products")

            if "out_of_stock" in cols:
                # ถ้ามีคอลัมน์ out_of_stock → เพิ่ม stock และถ้า stock > 0 ให้ตั้ง out_of_stock = 0
                cur.execute(
                    """
                    UPDATE products
                    SET stock = IFNULL(stock,0) + ?,
                        out_of_stock = CASE
                            WHEN IFNULL(stock,0) + ? > 0 THEN 0
                            ELSE out_of_stock
                        END
                    WHERE id=?
                    """,
                    (inc, inc, data["id"])
                )
            else:
                # กรณีฐานข้อมูลเก่า ไม่มีคอลัมน์ out_of_stock
                cur.execute(
                    "UPDATE products SET stock = IFNULL(stock,0) + ? WHERE id=?",
                    (inc, data["id"])
                )

            con.commit()
            con.close()
            top.destroy()
            self.show_list()

        ctk.CTkButton(top, text="บันทึก", command=do_save).pack(pady=10)

class ProductEditor(ctk.CTkFrame):
    # TAGS dropdown ถูกลบออก
    def __init__(self, master, mode="add", data=None, on_saved=None, db=None):  # <- เพิ่ม db
        super().__init__(master, fg_color=BG_COLOR)
        self.mode = mode
        self.data = data or {}
        self.on_saved = on_saved
        self.db = db                      # <- เก็บอ้างอิง DB ไว้ใช้ตอน save
        self._build()

    def _build(self):
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(16,6))
        ctk.CTkLabel(head, text=("Add Product" if self.mode=="add" else "Edit Product"),
                     font=("Segoe UI",18,"bold"), text_color=INK).pack(side="left")
        ctk.CTkButton(head, text="← Back", command=self._back, height=36,
                      fg_color="#6B7280", hover_color="#4B5563").pack(side="right")

        form = ctk.CTkFrame(self, fg_color="#FFFFFF", corner_radius=16)
        form.pack(fill="x", padx=16, pady=10)

        self.sku_var   = tk.StringVar(value=self.data.get("sku",""))
        self.name_var  = tk.StringVar(value=self.data.get("name",""))
        self.price_var = tk.StringVar(value=str(self.data.get("price","")))
        self.stock_var = tk.StringVar(value=str(self.data.get("stock","")))
        self.img_var   = tk.StringVar(value=self.data.get("image",""))

        # tag_var ถูกลบออก (เราจะตั้งค่าเป็น ALL อัตโนมัติเมื่อเพิ่มใหม่ และคงค่าเดิมตอนแก้ไข)
        self._original_tag = self.data.get("tag") or "ALL"

        current_brand = self.data.get("brand")
        if current_brand not in ALLOWED_BRANDS:
            current_brand = ALLOWED_BRANDS[0]
        self.brand_var = tk.StringVar(value=current_brand)

        cols = _table_cols("products")
        self.has_sku = "sku" in cols
        self.has_tag = "tag" in cols
        self.img_col = "image" if "image" in cols else ("image_path" if "image_path" in cols else "image")

        r = 0
        def L(p, t): return ctk.CTkLabel(p, text=t, text_color=SUBINK)

        if self.has_sku:
            L(form,"SKU").grid(row=r, column=0, sticky="w", padx=16, pady=(16,6))
            ctk.CTkEntry(form, textvariable=self.sku_var)\
                .grid(row=r, column=1, sticky="ew", padx=8, pady=(16,6)); r+=1

        L(form,"Name").grid(row=r, column=0, sticky="w", padx=16, pady=6)
        ctk.CTkEntry(form, textvariable=self.name_var)\
            .grid(row=r, column=1, sticky="ew", padx=8, pady=6)

        L(form,"Brand").grid(row=r, column=2, sticky="w", padx=16, pady=6)
        Combo = getattr(ctk, "CTkComboBox", None)
        if Combo is not None:
            self.brand_cb = Combo(form, values=ALLOWED_BRANDS, variable=self.brand_var, width=180)
        else:
            self.brand_cb = ctk.CTkOptionMenu(form, values=ALLOWED_BRANDS, variable=self.brand_var, width=180)
        self.brand_cb.grid(row=r, column=3, sticky="w", padx=8, pady=6); r += 1

        L(form,"Price").grid(row=r, column=0, sticky="w", padx=16, pady=6)
        ctk.CTkEntry(form, textvariable=self.price_var)\
            .grid(row=r, column=1, sticky="ew", padx=8, pady=6)

        L(form,"Stock").grid(row=r, column=2, sticky="w", padx=16, pady=6)
        ctk.CTkEntry(form, textvariable=self.stock_var)\
            .grid(row=r, column=3, sticky="ew", padx=8, pady=6); r+=1

        # ลบแถว Category (Tag) ออก

        L(form,"Image").grid(row=r, column=0, sticky="w", padx=16, pady=6)
        ctk.CTkEntry(form, textvariable=self.img_var)\
            .grid(row=r, column=1, sticky="ew", padx=8, pady=6); r+=1
        ctk.CTkButton(form, text="Browse", command=self._browse_img, height=32)\
            .grid(row=r, column=1, sticky="w", padx=8, pady=(0,12))
        self.thumb_lbl = ctk.CTkLabel(form, text="(preview)")
        self.thumb_lbl.grid(row=r, column=0, sticky="w", padx=16, pady=(0,12))

        for c in range(4):
            form.grid_columnconfigure(c, weight=1)

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=16, pady=(4,12))
        ctk.CTkButton(btns, text=("Add" if self.mode=="add" else "Save"),
                      command=self._save, height=36, corner_radius=10).pack(side="left")
        ctk.CTkButton(btns, text="Cancel", command=self._back, height=36,
                      fg_color="#6B7280", hover_color="#4B5563").pack(side="right")

        self._update_preview()

    # ----- editor helpers -----
    def _browse_img(self):
        p = filedialog.askopenfilename(
            title="เลือกไฟล์รูป",
            filetypes=[("Image","*.png;*.jpg;*.jpeg;*.webp;*.gif")]
        )
        if p:
            self.img_var.set(p)
            self._update_preview()

    def _update_preview(self):
        p = self.img_var.get().strip()
        if not p or not os.path.exists(p):
            self.thumb_lbl.configure(text="(no image)", image=None)
            return
        try:
            img = Image.open(p)
            img.thumbnail((120,120))
            self._thumb = ImageTk.PhotoImage(img)
            self.thumb_lbl.configure(image=self._thumb, text="")
        except Exception:
            self.thumb_lbl.configure(text="(preview failed)", image=None)

    def _effective_brand(self):
        return (self.brand_var.get() or "").strip()

    def _save(self):
        # ----- validate -----
        try:
            price = float(self.price_var.get() or 0)
            stock = int(float(self.stock_var.get() or 0))
        except Exception:
            messagebox.showerror("Error","กรอก Price/Stock ให้ถูกต้อง")
            return

        brand = self._effective_brand()
        if not self.name_var.get().strip():
            messagebox.showerror("Error","กรอกชื่อสินค้า")
            return
        if not brand:
            messagebox.showerror("Error","กรอก/เลือกแบรนด์")
            return

        cols = _table_cols("products")
        has_tag = "tag" in cols
        has_out_of_stock = "out_of_stock" in cols
        # ถ้าเพิ่มใหม่ -> ตั้งค่าเป็น 'ALL' อัตโนมัติ, ถ้าแก้ไข -> ใช้ค่าเดิมจาก DB/ข้อมูลที่ส่งมา
        tag_eff = self._original_tag if self.mode == "edit" else "ALL"

        con = connect_db()
        cur = con.cursor()
        pid = None  # <- จะเก็บ id สินค้าไว้ใช้กับ set_product_flags และอัปเดต out_of_stock

        # ----- insert / update -----
        if self.mode == "add":
            if self.has_sku and has_tag:
                cur.execute(f"""
                    INSERT INTO products(name,brand,price,stock,{self.img_col},sku,tag,created_at)
                    VALUES(?,?,?,?,?,?,?,?)
                """, (
                    self.name_var.get().strip(), brand, price, stock,
                    self.img_var.get().strip(), self.sku_var.get().strip(),
                    tag_eff, now_ts()
                ))
            elif self.has_sku:
                cur.execute(f"""
                    INSERT INTO products(name,brand,price,stock,{self.img_col},sku,created_at)
                    VALUES(?,?,?,?,?,?,?)
                """, (
                    self.name_var.get().strip(), brand, price, stock,
                    self.img_var.get().strip(), self.sku_var.get().strip(), now_ts()
                ))
            elif has_tag:
                cur.execute(f"""
                    INSERT INTO products(name,brand,price,stock,{self.img_col},tag,created_at)
                    VALUES(?,?,?,?,?,?,?)
                """, (
                    self.name_var.get().strip(), brand, price, stock,
                    self.img_var.get().strip(), tag_eff, now_ts()
                ))
            else:
                cur.execute(f"""
                    INSERT INTO products(name,brand,price,stock,{self.img_col},created_at)
                    VALUES(?,?,?,?,?,?)
                """, (
                    self.name_var.get().strip(), brand, price, stock,
                    self.img_var.get().strip(), now_ts()
                ))
            pid = cur.lastrowid
        else:
            pid = self.data.get("id")
            if self.has_sku and has_tag:
                cur.execute(f"""
                    UPDATE products
                       SET name=?, brand=?, price=?, stock=?, {self.img_col}=?, sku=?
                     WHERE id=?
                """, (
                    self.name_var.get().strip(), brand, price, stock,
                    self.img_var.get().strip(), self.sku_var.get().strip(), pid
                ))
            elif self.has_sku:
                cur.execute(f"""
                    UPDATE products
                       SET name=?, brand=?, price=?, stock=?, {self.img_col}=?, sku=?
                     WHERE id=?
                """, (
                    self.name_var.get().strip(), brand, price, stock,
                    self.img_var.get().strip(), self.sku_var.get().strip(), pid
                ))
            elif has_tag:
                cur.execute(f"""
                    UPDATE products
                       SET name=?, brand=?, price=?, stock=?, {self.img_col}=?
                     WHERE id=?
                """, (
                    self.name_var.get().strip(), brand, price, stock,
                    self.img_var.get().strip(), pid
                ))
            else:
                cur.execute(f"""
                    UPDATE products
                       SET name=?, brand=?, price=?, stock=?, {self.img_col}=?
                     WHERE id=?
                """, (
                    self.name_var.get().strip(), brand, price, stock,
                    self.img_var.get().strip(), pid
                ))

        con.commit()
        con.close()

        # หลังจากบันทึกแล้ว ถ้ามี out_of_stock และ stock > 0 → เคลียร์ธงออก
        try:
            cols2 = _table_cols("products")
            if "out_of_stock" in cols2 and pid is not None:
                con2 = connect_db()
                cur2 = con2.cursor()
                cur2.execute(
                    """
                    UPDATE products
                       SET out_of_stock = CASE
                           WHEN IFNULL(stock,0) > 0 THEN 0
                           ELSE out_of_stock
                       END
                     WHERE id=?
                    """,
                    (pid,)
                )
                con2.commit()
                con2.close()
        except Exception:
            pass

        # map tag -> flags (ยังคงทำเพื่อความต่อเนื่อง แม้ไม่ได้แก้ tag ใน editor)
        try:
            is_new  = (tag_eff == "NEW ARRIVALS")
            is_best = (tag_eff == "BEST SELLERS")
            if pid and self.db and hasattr(self.db, "set_product_flags"):
                self.db.set_product_flags(
                    product_id=int(pid),
                    is_new=is_new,
                    is_best=is_best
                )
        except Exception:
            pass

        messagebox.showinfo("Saved", "บันทึกสินค้าแล้ว")
        self._back()
        if self.on_saved:
            self.on_saved()

    def _back(self):
        try:
            self.place_forget()
        except Exception:
            pass
        parent = getattr(self.master, "master", None)  # ProductsPage
        if parent is not None and hasattr(parent, "show_list"):
            parent.show_list()


# ===== Orders: ช่องค้นหาเดียว (เลขออเดอร์) =====
class OrdersSplitPage(ctk.CTkFrame):
    def __init__(self, master, db: DB):
        super().__init__(master, fg_color=BG_COLOR)
        self.db = db
        self._build()

    def _build(self):
        ctk.CTkLabel(self, text="Orders", font=("Segoe UI", 20, "bold"), text_color=INK)\
            .pack(anchor="w", padx=16, pady=(16, 6))

        tool = ctk.CTkFrame(self, fg_color="transparent"); tool.pack(fill="x", padx=16, pady=(0, 6))
        self.q_var = tk.StringVar()
        ent = ctk.CTkEntry(tool, placeholder_text="พิมพ์เลขออเดอร์ (เช่น ORD-XXXX) แล้วกด Enter", textvariable=self.q_var, width=320)
        ent.pack(side="left", padx=4); ent.bind("<Return>", lambda e: self.refresh())

        ctk.CTkButton(tool, text="✅ รับออเดอร์", command=self._accept, height=36,
                      fg_color="#16A34A", hover_color="#15803D").pack(side="left", padx=12)
        ctk.CTkButton(tool, text="✖️ ยกเลิก", command=self._cancel, height=36,
                      fg_color="#DC2626", hover_color="#B91C1C").pack(side="left", padx=6)

        split = ctk.CTkFrame(self, fg_color="transparent")
        split.pack(fill="both", expand=True, padx=16, pady=10)
        split.grid_columnconfigure(0, weight=1)
        split.grid_columnconfigure(1, weight=1)
        split.grid_rowconfigure(0, weight=1)

        # ซ้าย: รายการออเดอร์
        self.left = ctk.CTkScrollableFrame(split, fg_color="white", corner_radius=16)
        self.left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.order_cards = {}
        self.orders = []
        self.selected_oid = None

        # ขวา: รายละเอียด
        self.right = ctk.CTkFrame(split, fg_color="#111827", corner_radius=16)
        self.right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        self.header = ctk.CTkFrame(self.right, fg_color="#0F172A")
        self.header.pack(fill="x", padx=12, pady=12)
        self.info_lbl = ctk.CTkLabel(
            self.header, text="เลือกออเดอร์ทางซ้ายเพื่อดูรายละเอียด",
            text_color="white", font=("Segoe UI", 14, "bold")
        )
        self.info_lbl.pack(anchor="w", padx=12, pady=10)

        self.body = ctk.CTkFrame(self.right, fg_color="#0B1220", corner_radius=12)
        self.body.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.body.grid_columnconfigure(0, weight=1)
        self.body.grid_columnconfigure(1, weight=1)
        self.body.grid_rowconfigure(0, weight=1)

        self.items_box = ctk.CTkScrollableFrame(self.body, fg_color="white", corner_radius=12)
        self.items_box.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=12)

        self.sum_box = ctk.CTkFrame(self.body, fg_color="#111827", corner_radius=12)
        self.sum_box.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=12)

        ctk.CTkLabel(self.sum_box, text="สรุปคำสั่งซื้อ", text_color="white",
                     font=("Segoe UI", 16, "bold")).pack(anchor="w", padx=14, pady=(14, 6))
        self.sum_lbl   = ctk.CTkLabel(self.sum_box, text="", text_color="white")
        self.vat_lbl   = ctk.CTkLabel(self.sum_box, text="", text_color="white")
        self.grand_lbl = ctk.CTkLabel(self.sum_box, text="", text_color="white", font=("Segoe UI", 16, "bold"))
        self.sum_lbl.pack(anchor="e", padx=14, pady=(8, 0))
        self.vat_lbl.pack(anchor="e", padx=14, pady=(4, 0))
        self.grand_lbl.pack(anchor="e", padx=14, pady=(8, 12))

        self.slip_frame = ctk.CTkFrame(self.sum_box, fg_color="#0B1220", corner_radius=10)
        self.slip_frame.pack(fill="both", expand=True, padx=12, pady=12)
        ctk.CTkLabel(self.slip_frame, text="(ยังไม่เลือกออเดอร์)", text_color="#CBD5E1").pack(padx=12, pady=12)

    def _badge(self, parent, text, color):
        return ctk.CTkLabel(parent, text=text, text_color="white",
                            fg_color=color, corner_radius=999, padx=10, pady=4,
                            font=("Segoe UI", 11, "bold"))

    def _status_color(self, status: str) -> str:
        s = (status or "").lower()
        if s in ("ready", "confirmed", "success", "complete", "completed", "shipping"):
            return "#22C55E"
        if s in ("cancel", "cancelled", "rejected", "void"):
            return "#EF4444"
        if s in ("pending", "await", "processing", "pending_payment"):
            return "#EAB308"
        return "#6B7280"

    def _fetch_orders(self, q: str):
        con = connect_db(); cur = con.cursor()
        uname = user_coalesce_expr("u", "o.user_id")
        base = f"""
            SELECT
                o.id,
                o.order_code,
                o.created_at,
                {uname} AS username,
                COALESCE(o.fulfillment, o.delivery_method, '-') AS fulfillment,
                COALESCE(o.status, 'pending') AS status
            FROM orders o
            LEFT JOIN users u ON u.id = o.user_id
        """
        where, params = [], []
        if q:
            if q.isdigit():
                where.append("o.id = ?")
                params.append(int(q))
            else:
                where.append("lower(o.order_code) LIKE ?")
                params.append(f"%{q.lower()}%")

        sql = base + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY o.created_at DESC"
        cur.execute(sql, tuple(params))
        rows = cur.fetchall()
        con.close()
        return rows

    def _render_list(self, rows):
        for w in self.left.winfo_children(): w.destroy()
        self.order_cards.clear(); self.orders = rows

        for r in rows:
            card = ctk.CTkFrame(self.left, fg_color="#FFFFFF", corner_radius=12)
            card.pack(fill="x", padx=12, pady=8)

            top = ctk.CTkFrame(card, fg_color="transparent")
            top.pack(fill="x", padx=12, pady=(10, 4))
            head = f"{r['order_code']}  |  {r['created_at']}  |  by {r['username']}"
            ctk.CTkLabel(top, text=head, text_color=INK, font=("Segoe UI", 12, "bold")).pack(side="left")
            self._badge(top, (r["status"] or "-").upper(), self._status_color(r["status"])).pack(side="right")

            sub = ctk.CTkFrame(card, fg_color="transparent")
            sub.pack(fill="x", padx=12, pady=(0, 10))
            ctk.CTkLabel(sub, text=f"วิธีรับ: {r['fulfillment']}", text_color=SUBINK).pack(side="left")

            def bind_select(oid=r["id"]):
                self.selected_oid = oid
                self._highlight_cards()
                self._view(oid)

            card.bind("<Button-1>", lambda e, f=bind_select: f())
            for child in card.winfo_children():
                child.bind("<Button-1>", lambda e, f=bind_select: f())
            self.order_cards[r["id"]] = card

        if rows:
            if not getattr(self, "selected_oid", None) or self.selected_oid not in self.order_cards:
                self.selected_oid = rows[0]["id"]
            self._highlight_cards()
            self._view(self.selected_oid)
        else:
            self.selected_oid = None
            self.info_lbl.configure(text="ไม่พบออเดอร์")

    def _highlight_cards(self):
        for oid, frame in self.order_cards.items():
            frame.configure(fg_color="#EEF2FF" if oid == self.selected_oid else "#FFFFFF")

    def refresh(self):
        rows = self._fetch_orders((self.q_var.get() or "").strip().lower())
        self._render_list(rows)

    def _selected_id(self):
        return getattr(self, "selected_oid", None)

    def _accept(self):
        oid = self._selected_id()
        if not oid:
            return messagebox.showwarning("Select", "เลือกออเดอร์ก่อน")
        # ใช้เมธอดจาก DB (สถานะกำลังจัดเตรียม)
        try:
            self.db.update_order_status(oid, "กำลังจัดเตรียม")
        except Exception:
            # fallback
            con = connect_db(); cur = con.cursor()
            cur.execute("UPDATE orders SET status=? WHERE id=?", ("กำลังจัดเตรียม", oid))
            con.commit(); con.close()
        self.refresh()
        messagebox.showinfo("อัปเดตแล้ว", f"ออเดอร์ {oid} → กำลังจัดเตรียม")

    def _cancel(self):
        oid = self._selected_id()
        if not oid:
            return messagebox.showwarning("Select", "เลือกออเดอร์ก่อน")
        if not messagebox.askyesno("ยืนยัน", "ต้องการยกเลิกออเดอร์นี้ใช่ไหม?"):
            return

        # ใช้เมธอดกลาง: คืนสต็อก + ตั้งสถานะ cancelled (กันคืนซ้ำในตัว DB)
        try:
            self.db.admin_cancel_order(oid)
            self.refresh()
            return messagebox.showinfo("ยกเลิกแล้ว", f"ออเดอร์ {oid} ถูกยกเลิกและคืนสต็อกแล้ว")
        except Exception:
            # ---- Fallback: inline คืนสต็อกครั้งเดียว ----
            con = connect_db()
            try:
                cur = con.cursor()
                cur.execute("SELECT IFNULL(restock_done,0) FROM orders WHERE id=?", (oid,))
                r = cur.fetchone()
                restock_done = int(r[0]) if r else 0

                restored = 0
                if not restock_done:
                    cur.execute("SELECT product_id, IFNULL(qty,0) FROM order_items WHERE order_id=?", (oid,))
                    for pid, qty in cur.fetchall():
                        qty = int(qty or 0)
                        if pid and qty > 0:
                            cur.execute("UPDATE products SET stock = IFNULL(stock,0) + ? WHERE id=?", (qty, pid))
                            restored += qty
                    cur.execute("UPDATE orders SET restock_done=1 WHERE id=?", (oid,))
                cur.execute("UPDATE orders SET status='cancelled' WHERE id=?", (oid,))
                con.commit()
            except Exception as e2:
                try: con.rollback()
                except: pass
                con.close()
                return messagebox.showerror("ยกเลิกไม่สำเร็จ", f"เกิดข้อผิดพลาด: {e2}")
            finally:
                try: con.close()
                except: pass

            self.refresh()
            if restored > 0:
                messagebox.showinfo("ยกเลิกแล้ว", f"ออเดอร์ {oid} ถูกยกเลิก และคืนสต็อกรวม {restored} ชิ้นแล้ว")
            else:
                messagebox.showinfo("ยกเลิกแล้ว", f"ออเดอร์ {oid} ถูกยกเลิก")

    def _view(self, oid: int):
        if not oid:
            return
        con = connect_db(); cur = con.cursor()
        uname = user_coalesce_expr("u", "o.user_id")
        cur.execute(
            f"""
            SELECT o.*,
                   {uname} AS username,
                   COALESCE(o.fulfillment, o.delivery_method, '-') AS _fulfillment,
                   COALESCE(o.payment, o.payment_method, '-')    AS _payment,
                   COALESCE(o.slip_image, o.slip_path, '')       AS _slip
            FROM orders o
            LEFT JOIN users u ON u.id = o.user_id
            WHERE o.id=?
            """,
            (oid,)
        )
        o = cur.fetchone()
        con.close()
        if not o:
            return

        dm = o["_fulfillment"] or "-"
        pm = o["_payment"] or "-"
        slip = o["_slip"] or ""

        self.info_lbl.configure(
            text=f"{o['order_code']} | {o['created_at']} | by {o['username']} | วิธีรับ: {dm} | ชำระ: {pm}"
        )

        # รายการสินค้า
        for w in self.items_box.winfo_children(): w.destroy()
        header = ctk.CTkFrame(self.items_box, fg_color="#F3F4F6")
        header.pack(fill="x", padx=10, pady=(10, 0))
        ctk.CTkLabel(header, text="สินค้า", text_color=ACCENT).grid(row=0, column=0, sticky="w", padx=8, pady=6)
        ctk.CTkLabel(header, text="จำนวน", text_color=ACCENT).grid(row=0, column=1, sticky="w",  padx=8, pady=6)
        ctk.CTkLabel(header, text="ราคาต่อชิ้น", text_color=ACCENT).grid(row=0, column=2, sticky="w", padx=8, pady=6)
        ctk.CTkLabel(header, text="รวม", text_color=ACCENT).grid(row=0, column=3, sticky="e", padx=8, pady=6)

        con = connect_db(); cur = con.cursor()
        cur.execute("""
            SELECT oi.qty, oi.price, p.name
            FROM order_items oi
            LEFT JOIN products p ON p.id = oi.product_id
            WHERE oi.order_id=?
        """, (oid,))
        rows = cur.fetchall()
        con.close()

        subtotal = 0.0
        for r in rows:
            line = (r["price"] or 0.0) * (r["qty"] or 0)
            subtotal += line
            rowf = ctk.CTkFrame(self.items_box, fg_color="white")
            rowf.pack(fill="x", padx=10, pady=1)
            ctk.CTkLabel(rowf, text=r["name"] or "-", text_color=INK)\
                .grid(row=0, column=0, sticky="w", padx=8, pady=8)
            ctk.CTkLabel(rowf, text=str(r["qty"] or 0), text_color=SUBINK)\
                .grid(row=0, column=1, sticky="w", padx=8, pady=8)
            ctk.CTkLabel(rowf, text=f"฿{(r['price'] or 0):,.2f}", text_color=SUBINK)\
                .grid(row=0, column=2, sticky="w", padx=8, pady=8)
            ctk.CTkLabel(rowf, text=f"฿{line:,.2f}", text_color=INK)\
                .grid(row=0, column=3, sticky="e", padx=8, pady=8)

        vat = round(subtotal * VAT_RATE, 2)
        grand = subtotal + vat
        self.sum_lbl.configure(text=f"Subtotal   ฿{subtotal:,.2f}")
        self.vat_lbl.configure(text=f"VAT 7%     ฿{vat:,.2f}")
        self.grand_lbl.configure(text=f"ยอดรวมทั้งสิ้น   ฿{grand:,.2f}")

        # สลิป
        for w in self.slip_frame.winfo_children(): w.destroy()
        show_slip = (pm.lower() in ("cash", "qr", "qrcode", "qr code")) and slip and os.path.exists(slip)
        if show_slip:
            try:
                img = Image.open(slip); img.thumbnail((520, 520))
                self._slip_img = ImageTk.PhotoImage(img)
                ctk.CTkLabel(self.slip_frame, image=self._slip_img, text="").pack(padx=10, pady=10)
            except Exception:
                ctk.CTkLabel(self.slip_frame, text="(เปิดสลิปไม่สำเร็จ)", text_color="#E5E7EB")\
                    .pack(padx=12, pady=12)
        else:
            txt = "(ไม่มีสลิปสำหรับวิธีชำระนี้)" if pm.lower() in ("cod", "ปลายทาง") else "(ยังไม่แนบสลิป)"
            ctk.CTkLabel(self.slip_frame, text=txt, text_color="#CBD5E1").pack(padx=12, pady=12)

# ===== Admin Profile =====
# ===== Admin Profile =====
class AdminProfilePage(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=BG_COLOR)
        self._built = False

    def refresh(self):
        if not self._built:
            self._build()
        self._load()

    def _build(self):
        self._built = True
        ctk.CTkLabel(self, text="My Profile (Admin)", font=("Segoe UI", 20, "bold"), text_color=INK)\
            .pack(anchor="w", padx=16, pady=(16, 6))

        self.form = ctk.CTkFrame(self, fg_color="#FFFFFF", corner_radius=16)
        self.form.pack(fill="x", padx=16, pady=12)

        self.username = tk.StringVar()
        self.email    = tk.StringVar()
        self.phone    = tk.StringVar()
        self.line     = tk.StringVar()
        self.fb       = tk.StringVar()
        self.ig       = tk.StringVar()
        self.img      = tk.StringVar()

        def L(t): return ctk.CTkLabel(self.form, text=t, text_color=SUBINK)
        def E(v, w=320): return ctk.CTkEntry(self.form, textvariable=v, width=w)

        r = 0
        L("Username").grid(row=r, column=0, sticky="w", padx=16, pady=(16,4))
        E(self.username, 260).grid(row=r, column=1, sticky="w", padx=8, pady=(16,4)); r += 1

        L("Email").grid(row=r, column=0, sticky="w", padx=16, pady=4)
        E(self.email).grid(row=r, column=1, sticky="ew", padx=8, pady=4); r += 1

        L("Phone").grid(row=r, column=0, sticky="w", padx=16, pady=4)
        E(self.phone).grid(row=r, column=1, sticky="ew", padx=8, pady=4); r += 1

        L("LINE").grid(row=r, column=0, sticky="w", padx=16, pady=4)
        E(self.line).grid(row=r, column=1, sticky="ew", padx=8, pady=4); r += 1

        L("Facebook").grid(row=r, column=0, sticky="w", padx=16, pady=4)
        E(self.fb).grid(row=r, column=1, sticky="ew", padx=8, pady=4); r += 1

        L("Instagram").grid(row=r, column=0, sticky="w", padx=16, pady=4)
        E(self.ig).grid(row=r, column=1, sticky="ew", padx=8, pady=4); r += 1

        L("Profile Image").grid(row=r, column=0, sticky="w", padx=16, pady=4)
        ctk.CTkEntry(self.form, textvariable=self.img)\
            .grid(row=r, column=1, sticky="ew", padx=8, pady=4)
        ctk.CTkButton(self.form, text="Browse", command=self._pick_img)\
            .grid(row=r, column=2, padx=8, pady=4)
        r += 1

        self.preview = ctk.CTkLabel(self.form, text="(preview)")
        self.preview.grid(row=r, column=0, columnspan=3, sticky="w", padx=16, pady=(4,12))

        # แถวปุ่ม – เอา Refresh ออก เหลือแค่ Save
        btns = ctk.CTkFrame(self.form, fg_color="transparent")
        btns.grid(row=100, column=0, columnspan=3, sticky="ew", padx=16, pady=(4,16))

        self.btn_save = ctk.CTkButton(
            btns, text="Save", command=self._save, height=36, corner_radius=10
        )
        self.btn_save.pack(side="left")

        for c in range(3):
            self.form.grid_columnconfigure(c, weight=1)

    def _pick_img(self):
        p = filedialog.askopenfilename(
            title="เลือกรูปโปรไฟล์",
            filetypes=[("Image","*.png;*.jpg;*.jpeg;*.webp;*.gif")]
        )
        if p:
            self.img.set(p)
            try:
                im = Image.open(p)
                im.thumbnail((260,260))
                self._ph = ImageTk.PhotoImage(im)
                self.preview.configure(image=self._ph, text="")
            except Exception:
                self.preview.configure(text="(preview failed)", image=None)

    def _load(self):
        con = connect_db()
        cur = con.cursor()
        cur.execute("""
            SELECT id, username, email, phone, profile_image,
                   contact_line, contact_fb, contact_ig
              FROM users
             WHERE role='admin'
             ORDER BY id LIMIT 1
        """)
        row = cur.fetchone()
        con.close()

        if row:
            self.username.set(row["username"] or "")
            self.email.set(row["email"] or "")
            self.phone.set(row["phone"] or "")
            self.line.set(row["contact_line"] or "")
            self.fb.set(row["contact_fb"] or "")
            self.ig.set(row["contact_ig"] or "")
            self.img.set(row["profile_image"] or "")

            p = (self.img.get() or "").strip()
            if p and os.path.exists(p):
                try:
                    im = Image.open(p)
                    im.thumbnail((260,260))
                    self._ph = ImageTk.PhotoImage(im)
                    self.preview.configure(image=self._ph, text="")
                except Exception:
                    self.preview.configure(text="(preview failed)", image=None)
            else:
                self.preview.configure(text="(ยังไม่มีรูป)", image=None)
        else:
            for var in (self.username, self.email, self.phone,
                        self.line, self.fb, self.ig, self.img):
                var.set("")
            self.preview.configure(text="(ยังไม่มีข้อมูลผู้ดูแล)", image=None)

    def _save(self):
        uname = self.username.get().strip()
        email = self.email.get().strip()
        phone = self.phone.get().strip()
        line  = self.line.get().strip()
        fb    = self.fb.get().strip()
        ig    = self.ig.get().strip()
        img   = self.img.get().strip()

        con = connect_db()
        cur = con.cursor()
        cur.execute("SELECT id FROM users WHERE role='admin' ORDER BY id LIMIT 1")
        row = cur.fetchone()

        if row:
            cur.execute("""
                UPDATE users
                   SET username=?, email=?, phone=?, profile_image=?,
                       contact_line=?, contact_fb=?, contact_ig=?
                 WHERE id=?
            """, (uname, email, phone, img, line, fb, ig, row["id"]))
        else:
            cur.execute("""
                INSERT INTO users(
                    username,email,phone,role,password,
                    profile_image,contact_line,contact_fb,contact_ig,created_at
                )
                VALUES(?,?,?,?,?,?,?,?,?,?)
            """, (uname, email, phone, 'admin', '',
                  img, line, fb, ig, now_ts()))
        con.commit()
        con.close()

        # โหลดข้อมูลจาก DB กลับเข้า form ให้เหมือน “รีเฟรช” อัตโนมัติ
        self._load()
        # ย้ายโฟกัสออกจากช่องพิมพ์ จะได้ไม่ขึ้นเหมือนยังกำลังแก้
        try:
            self.btn_save.focus_set()
        except Exception:
            pass

        messagebox.showinfo("Saved", "บันทึกโปรไฟล์ผู้ดูแลแล้ว")

# ===== Messages =====
class MessagesPage(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=BG_COLOR)
        self._built = False

    def refresh(self):
        if not self._built:
            self._build()
        self._load()

    def _build(self):
        self._built = True
        ctk.CTkLabel(self, text="Messages (Contact Us)", font=("Segoe UI", 20, "bold"), text_color=INK)\
            .pack(anchor="w", padx=16, pady=(16,6))
        tool = ctk.CTkFrame(self, fg_color="transparent"); tool.pack(fill="x", padx=16, pady=(0,6))
        self.filter_var = tk.StringVar(value="new")
        ctk.CTkOptionMenu(tool, values=["new","read","archived","all"], variable=self.filter_var, width=140).pack(side="left")
        ctk.CTkButton(tool, text="Refresh", command=self._load).pack(side="left", padx=6)

        self.list_box = ctk.CTkScrollableFrame(self, fg_color="white", corner_radius=16)
        self.list_box.pack(fill="both", expand=True, padx=16, pady=10)

    def _load(self):
        for w in self.list_box.winfo_children(): w.destroy()
        status = self.filter_var.get()
        con = connect_db(); cur = con.cursor()
        if status == "all":
            cur.execute("SELECT id, created_at, user_id, name, email, message, status FROM contact_messages ORDER BY id DESC")
        else:
            cur.execute("SELECT id, created_at, user_id, name, email, message, status FROM contact_messages WHERE status=? ORDER BY id DESC", (status,))
        rows = cur.fetchall(); con.close()
        for r in rows:
            card = ctk.CTkFrame(self.list_box, fg_color="#F8FAFC", corner_radius=12)
            card.pack(fill="x", padx=12, pady=8)
            head = f"#{r['id']} • {r['created_at']} • {r['name']} ({r['email']})"
            ctk.CTkLabel(card, text=head, font=("Segoe UI", 12, "bold"), text_color=INK).pack(anchor="w", padx=12, pady=(10,2))
            ctk.CTkLabel(card, text=r['message'], text_color=SUBINK, justify="left", wraplength=980).pack(anchor="w", padx=12, pady=(0,8))
            btns = ctk.CTkFrame(card, fg_color="transparent"); btns.pack(anchor="e", padx=12, pady=(0,10))
            def set_status(newst, mid=r['id']):
                con = connect_db(); cur = con.cursor(); cur.execute("UPDATE contact_messages SET status=? WHERE id=?", (newst, mid)); con.commit(); con.close(); self._load()
            ctk.CTkButton(btns, text="Mark read", command=lambda: set_status('read'), height=30).pack(side="left", padx=4)
            ctk.CTkButton(btns, text="Archive",  command=lambda: set_status('archived'), height=30, fg_color="#111827", hover_color="#1f2937").pack(side="left", padx=4)

# ===== AdminFrame (Embeddable) =====
class AdminFrame(ctk.CTkFrame):
    def __init__(self, master, app=None, current_user: dict | None = None, current_admin_name: str | None = None):
        super().__init__(master, fg_color=BG_COLOR)
        ensure_min_schema()

        self.app = app
        self.current_user = current_user or {}
        self.current_admin_name = current_admin_name or (self.current_user.get("username") or "Admin")

        # Shared DB instance
        self.db = DB(DB_FILE)

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(1, weight=1)

        # Top bar
        top = ctk.CTkFrame(self, height=BAR_H, fg_color=BAR_BG)
        top.grid(row=0, column=0, columnspan=2, sticky="nsew")
        top.grid_propagate(False)
        ctk.CTkLabel(top, text="TIMELESS FOCUS — Admin",
                     text_color=BAR_FG, font=("Segoe UI", 16, "bold")).pack(side="left", padx=16)
        ctk.CTkLabel(top, text=f"Hello, {self.current_admin_name}",
                     text_color="#D1FAE5", font=("Segoe UI", 13)).pack(side="right", padx=16)

        # Sidebar
        side = ctk.CTkFrame(self, width=240, fg_color="#FFFFFF")
        side.grid(row=1, column=0, sticky="nsew"); side.grid_propagate(False)
        for i in range(10): side.grid_rowconfigure(i, weight=0)
        side.grid_rowconfigure(9, weight=1)

        def nav_btn(text, cmd):
            return ctk.CTkButton(side, text=text, command=cmd,
                                 fg_color="#111827", hover_color="#1f2937",
                                 height=42, corner_radius=12)

        nav_btn("🏠  Dashboard", lambda: self._show_frame("dashboard")).grid(row=0, column=0, sticky="ew", padx=12, pady=(12,6))
        nav_btn("📦  Products",  lambda: self._show_frame("products")).grid(row=1, column=0, sticky="ew", padx=12, pady=6)
        nav_btn("🧾  Orders",    lambda: self._show_frame("orders")).grid(row=2, column=0, sticky="ew", padx=12, pady=6)
        nav_btn("👤  My Profile", lambda: self._show_frame("profile")).grid(row=3, column=0, sticky="ew", padx=12, pady=6)
        nav_btn("✉️  Messages",  lambda: self._show_frame("messages")).grid(row=4, column=0, sticky="ew", padx=12, pady=6)
        ctk.CTkButton(side, text="🚪 Logout", fg_color="#DC2626", hover_color="#B91C1C",
                      command=self._logout, height=40, corner_radius=12).grid(row=8, column=0, sticky="ew", padx=12, pady=(18,12))

        self.content = ctk.CTkFrame(self, fg_color=BG_COLOR)
        self.content.grid(row=1, column=1, sticky="nsew")

        self.pages = {
            "dashboard": DashboardPage(self.content),
            "products":  ProductsPage(self.content, db=self.db),
            "orders":    OrdersSplitPage(self.content, db=self.db),
            "profile":   AdminProfilePage(self.content),
            "messages":  MessagesPage(self.content),
        }
        self._show_frame("orders")

    def _show_frame(self, key: str):
        for w in self.content.winfo_children():
            w.pack_forget()
        page = self.pages.get(key)
        if not page:
            messagebox.showerror("Error", f"ไม่พบหน้า: {key}")
            return
        page.pack(fill="both", expand=True)
        self._refresh_token = object()
        token = self._refresh_token
        def _safe_refresh():
            if token is not getattr(self, "_refresh_token", None):
                return
            if not page.winfo_exists():
                return
            try:
                page.refresh()
            except Exception as e:
                if page.winfo_exists():
                    for w in page.winfo_children():
                        try: w.destroy()
                        except: pass
                    ctk.CTkLabel(page, text=f"เกิดข้อผิดพลาดขณะโหลดหน้า {e}", text_color="#B91C1C",
                                 font=("Segoe UI", 14, "bold"), justify="left").pack(anchor="w", padx=16, pady=16)
        self.after_idle(_safe_refresh)

    def _logout(self):
        if self.app and hasattr(self.app, "logout"):
            self.app.logout()
        else:
            try:
                self.winfo_toplevel().destroy()
            except Exception:
                messagebox.showinfo("Logout", "โหมดฝัง: ไม่มี router, ปิดหน้าต่างด้วยตนเองได้")

# ===== Standalone Runner =====
if __name__ == "__main__":
    class _MiniWindow(ctk.CTk):
        def __init__(self):
            super().__init__()
            self.title(APP_TITLE)
            try: self.state("zoomed")
            except Exception: pass
            self.geometry(f"{BASE_W}x{BASE_H}")
            self.configure(fg_color=BG_COLOR)

            ensure_min_schema()

            container = ctk.CTkFrame(self, fg_color=BG_COLOR)
            container.pack(fill="both", expand=True)

            self.page = AdminFrame(container, app=self, current_admin_name="Admin")
            self.page.grid(row=0, column=0, sticky="nsew")
            container.grid_rowconfigure(0, weight=1)
            container.grid_columnconfigure(0, weight=1)

        def logout(self):
            if messagebox.askyesno("Logout", "ออกจากระบบแอดมิน?"):
                self.destroy()

    _MiniWindow().mainloop()
