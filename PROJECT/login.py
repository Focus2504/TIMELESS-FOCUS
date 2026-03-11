# login_pages.py — Timeless Focus (Account) — Email-first login, works with store_db.DB

# ===== Imports (grouped & ordered) =====
import os, re, sys, sqlite3, importlib, traceback
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
from PIL import Image

# ---------------- CONFIG ----------------
APP_TITLE   = "TIMELESS FOCUS — Account"
BASE_W, BASE_H = 1366, 768

# ใช้ DB กลางจาก store_db
from store_db import DB, DB_FILE

BG_COLOR = "#ECEFF3"
CARD_BG  = "white"
INK      = "#000000"
SUBINK   = "#000000"

BTN_FG     = "#111827"
BTN_HOVER  = "#0B1220"
BTN_TEXT   = "#FFFFFF"

# โมดูลไฟล์ลูกค้า (คุณใช้ชื่อไฟล์ว่า customer.py)
CUSTOMER_MODULE_NAME = "customer"

# ====== SLIDES CONFIG ======
SLIDE_PATHS = [
    r"c:\Users\fokas\OneDrive\Desktop\python\PROJECT\login1.png",
    r"c:\Users\fokas\OneDrive\Desktop\python\PROJECT\login2.png",
    r"c:\Users\fokas\OneDrive\Desktop\python\PROJECT\login3.png"
]
SLIDE_INTERVAL_MS = 5000
# ===========================

# ---------------- Validation rules ----------------
import re
USERNAME_RE = re.compile(r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)[A-Za-z\d]{8,}$')
PASSWORD_RE = re.compile(r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,}$')
PHONE_RE    = re.compile(r'^\d{9,10}$')

def validate_username(u: str):
    if not USERNAME_RE.match((u or "").strip()):
        return False, "Username ต้องมี a–z ≥1, A–Z ≥1, 0–9 ≥1 และยาว ≥ 8"
    return True, ""

def validate_password(p: str):
    if not PASSWORD_RE.match(p or ""):
        return False, "รหัสผ่านต้องมี a–z ≥1, A–Z ≥1, 0–9 ≥1 และยาว ≥ 8"
    return True, ""

def validate_phone(ph: str):
    if not PHONE_RE.match((ph or "").strip()):
        return False, "เบอร์โทรควรเป็นตัวเลข 10 หลัก"
    return True, ""

# ---------------- Minimal DB helpers (สมัคร/รีเซ็ต) ----------------
def ensure_users_table_for_register():
    with sqlite3.connect(DB_FILE) as conn:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE,
                email TEXT,
                phone TEXT,
                role TEXT,
                password TEXT,
                profile_image TEXT,
                contact_line TEXT,
                contact_fb TEXT,
                contact_ig TEXT
            )
        """)
        cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_users_email ON users(email)")
        conn.commit()

def create_user_plain(username, email, phone, password, role="customer"):
    ensure_users_table_for_register()
    try:
        with sqlite3.connect(DB_FILE) as conn:
            cur = conn.cursor()
            cur.execute(
                """INSERT INTO users (username,email,phone,role,password,profile_image,contact_line,contact_fb,contact_ig)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (username.strip(), email.strip().lower(), phone.strip(), role, password, "", "", "", "")
            )
            conn.commit()
        return True, None
    except sqlite3.IntegrityError as e:
        s = str(e).lower()
        if "email" in s:    return False, "อีเมลนี้ถูกใช้แล้ว"
        if "username" in s: return False, "ชื่อนี้ถูกใช้แล้ว"
        return False, "ข้อมูลนี้ถูกใช้แล้ว"
    except Exception as e:
        return False, str(e)

# ---------------- UI ----------------
class LoginPage(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color=BG_COLOR)
        self.app = app
        self.db  = DB(DB_FILE)

        self.container = ctk.CTkFrame(self, fg_color=BG_COLOR)
        self.container.pack(fill="both", expand=True, padx=24, pady=18)

        self.left_card = ctk.CTkFrame(self.container, fg_color=CARD_BG, corner_radius=16)
        self.left_card.pack(side="left", fill="both", expand=True, padx=(0,12))
        self.left_card.pack_propagate(False)
        self.left_card.configure(width=int(BASE_W * 0.35))

        self.right_panel = ctk.CTkFrame(self.container, fg_color=INK, corner_radius=16)
        self.right_panel.pack(side="right", fill="both", expand=True, padx=(12,0))
        self.right_panel.pack_propagate(False)
        self.right_panel.configure(width=int(BASE_W * 0.65))

        self._build_right_image_panel()

        self.pages = {}
        self.pages["LoginView"]    = LoginView(self.left_card, self)
        self.pages["RegisterView"] = RegisterView(self.left_card, self)
        self.pages["ForgotView"]   = ForgotView(self.left_card, self)
        for p in self.pages.values():
            p.place(relx=0, rely=0, relwidth=1, relheight=1)

        self.show_subpage("LoginView")

    def show_subpage(self, name):
        for p in self.pages.values(): p.lower()
        self.pages[name].lift()
        if hasattr(self.pages[name], "clear_status"):
            self.pages[name].clear_status()

    def _login_success(self, user_dict):
        if hasattr(self.app, "after_login"):
            self.app.after_login(user_dict)
        else:
            messagebox.showinfo("Login", f"เข้าสู่ระบบสำเร็จ\nemail={user_dict.get('email')}\nrole={user_dict.get('role')}")

    # ----- Right: slideshow -----
    def _build_right_image_panel(self):
        self._img_wrap = ctk.CTkFrame(self.right_panel, fg_color=INK)
        self._img_wrap.pack(expand=True, fill="both", padx=0, pady=0)

        self.preview_box = ctk.CTkFrame(self._img_wrap, fg_color=INK, corner_radius=12)
        self.preview_box.pack(fill="both", expand=True, padx=0, pady=0)
        self.preview_box.pack_propagate(False)

        self.preview_lbl = ctk.CTkLabel(self.preview_box, text="", text_color="#CBD5E1")
        self.preview_lbl.pack(expand=True)

        self._slide_idx = 0
        self._slide_cache = {}
        self._slide_job = None

        self.preview_box.bind("<Configure>", self._on_preview_resize)
        self._start_slideshow()

    def _on_preview_resize(self, _):
        self._slide_cache.clear()
        self._render_current_slide()

    def _start_slideshow(self):
        if getattr(self, "_slide_job", None):
            self.after_cancel(self._slide_job)
        self._render_current_slide()
        if SLIDE_PATHS:
            self._slide_job = self.after(SLIDE_INTERVAL_MS, self._next_slide)

    def _next_slide(self):
        if not SLIDE_PATHS: return
        self._slide_idx = (self._slide_idx + 1) % len(SLIDE_PATHS)
        self._render_current_slide()
        self._slide_job = self.after(SLIDE_INTERVAL_MS, self._next_slide)

    def _render_current_slide(self):
        if not SLIDE_PATHS:
            self.preview_lbl.configure(image=None, text="(ยังไม่ได้ตั้งค่า SLIDE_PATHS)")
            return
        path = SLIDE_PATHS[self._slide_idx]
        if not os.path.exists(path):
            self.preview_lbl.configure(image=None, text=f"(ไม่พบไฟล์)\n{path}")
            return
        box_w = max(10, self.preview_box.winfo_width())
        box_h = max(10, self.preview_box.winfo_height())
        key = (path, box_w, box_h)
        if key in self._slide_cache:
            self.preview_lbl.configure(image=self._slide_cache[key], text="")
            return
        try:
            im = Image.open(path).convert("RGB")
            ctk_img = ctk.CTkImage(light_image=im, dark_image=im, size=(box_w, box_h))
            self._slide_cache[key] = ctk_img
            self.preview_lbl.configure(image=ctk_img, text="")
        except Exception as e:
            self.preview_lbl.configure(image=None, text=f"(โหลดภาพไม่ได้)\n{e}")

# --------- Subpages ----------
class PageBase(ctk.CTkFrame):
    def __init__(self, parent, root_page: "LoginPage"):
        super().__init__(parent, fg_color=CARD_BG)
        self.root_page = root_page
        self.app = root_page.app
        self.db  = root_page.db
        self.status_label = ctk.CTkLabel(self, text="", text_color=SUBINK, anchor="w")
        self.status_label.pack(side="bottom", fill="x", padx=24, pady=(12,18))

    def set_status(self, text, success=False):
        self.status_label.configure(text=text, text_color=("#047857" if success else "#dc2626"))

    def clear_status(self):
        self.status_label.configure(text="")

class LoginView(PageBase):
    def __init__(self, parent, root_page: "LoginPage"):
        super().__init__(parent, root_page)
        c = ctk.CTkFrame(self, fg_color=CARD_BG); c.pack(fill="both", expand=True, padx=36, pady=36)

        ctk.CTkLabel(c, text="เข้าสู่ระบบ", font=ctk.CTkFont(size=20, weight="bold"), anchor="w").pack(anchor="w")
        ctk.CTkLabel(c, text="กรอกอีเมลและรหัสผ่าน", text_color=SUBINK).pack(anchor="w", pady=(0,8))

        self.email = ctk.CTkEntry(c, placeholder_text="example@mail.com", height=40); self.email.pack(fill="x", pady=(8,6))
        self.password = ctk.CTkEntry(c, placeholder_text="รหัสผ่าน", show="•", height=40); self.password.pack(fill="x", pady=(6,6))

        self.show_pw_var = tk.BooleanVar(value=False)
        ctk.CTkButton(c, text="แสดง/ซ่อน", width=120,
                      fg_color=BTN_FG, hover_color=BTN_HOVER, text_color=BTN_TEXT,
                      command=self.toggle_pw).pack(anchor="e", pady=(2,8))

        login_btn = ctk.CTkButton(c, text="เข้าสู่ระบบ", height=44,
                                  fg_color=BTN_FG, hover_color=BTN_HOVER, text_color=BTN_TEXT,
                                  command=self.attempt_login)
        login_btn.pack(fill="x", pady=(8,12))

        nav = ctk.CTkFrame(c, fg_color=CARD_BG); nav.pack(fill="x", pady=(6,0))
        ctk.CTkButton(nav, text="สมัครสมาชิก", width=140,
                      fg_color=BTN_FG, hover_color=BTN_HOVER, text_color=BTN_TEXT,
                      command=lambda: self.root_page.show_subpage("RegisterView")).pack(side="left")
        ctk.CTkButton(nav, text="ลืมรหัสผ่าน", width=140,
                      fg_color=BTN_FG, hover_color=BTN_HOVER, text_color=BTN_TEXT,
                      command=lambda: self.root_page.show_subpage("ForgotView")).pack(side="right")

        for w in (self.email, self.password, login_btn):
            w.bind("<Return>", lambda e: self.attempt_login())

    def toggle_pw(self):
        if self.show_pw_var.get():
            self.password.configure(show="•"); self.show_pw_var.set(False)
        else:
            self.password.configure(show="");   self.show_pw_var.set(True)

    def _verify_login(self, email, pw):
        try:
            if hasattr(self.db, "verify_login_plain"):
                return self.db.verify_login_plain(email, pw)
            if hasattr(self.db, "verify_login"):
                return self.db.verify_login(email, pw)
        except Exception:
            pass
        try:
            with sqlite3.connect(DB_FILE) as conn:
                conn.row_factory = sqlite3.Row
                cur = conn.cursor()
                cur.execute("SELECT * FROM users WHERE lower(email)=?", (email.lower(),))
                row = cur.fetchone()
                if row and (row["password"] or "") == pw:
                    return dict(row)
        except Exception:
            return None
        return None

    def attempt_login(self):
        email = (self.email.get() or "").strip().lower()
        pw    = (self.password.get() or "")
        if not email or not pw:
            return self.set_status("กรุณากรอกอีเมลและรหัสผ่าน")

        user = self._verify_login(email, pw)
        if not user:
            return self.set_status("อีเมลหรือรหัสผ่านไม่ถูกต้อง")

        try:
            full_u = self.db.get_user_by_email(email) or user
        except Exception:
            full_u = user
        self.set_status("เข้าสู่ระบบสำเร็จ", success=True)
        self.root_page._login_success(full_u)

class RegisterView(PageBase):
    def __init__(self, parent, root_page: "LoginPage"):
        super().__init__(parent, root_page)
        c = ctk.CTkFrame(self, fg_color=CARD_BG); c.pack(fill="both", expand=True, padx=36, pady=36)

        ctk.CTkLabel(c, text="สมัครสมาชิก", font=ctk.CTkFont(size=20, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(c, text="สร้างบัญชีผู้ใช้ใหม่", text_color=SUBINK).pack(anchor="w", pady=(0,8))

        ctk.CTkLabel(c, text="Username *").pack(anchor="w", pady=(6,2))
        self.username = ctk.CTkEntry(c, placeholder_text="เช่น FocusUser01", height=40); self.username.pack(fill="x")

        ctk.CTkLabel(c, text="อีเมล *").pack(anchor="w", pady=(6,2))
        self.email = ctk.CTkEntry(c, placeholder_text="you@mail.com", height=40); self.email.pack(fill="x")

        ctk.CTkLabel(c, text="เบอร์โทร *").pack(anchor="w", pady=(6,2))
        vcmd = self.register(self._digits_only_validate)
        self.phone = ctk.CTkEntry(c, placeholder_text="เช่น 0912345678", height=40,
                                  validate="key", validatecommand=(vcmd, "%P"))
        self.phone.pack(fill="x")

        ctk.CTkLabel(c, text="รหัสผ่าน *").pack(anchor="w", pady=(6,2))
        self.pw = ctk.CTkEntry(c, show="•", height=40); self.pw.pack(fill="x")
        ctk.CTkLabel(c, text="ยืนยันรหัสผ่าน *").pack(anchor="w", pady=(6,2))
        self.pw2 = ctk.CTkEntry(c, show="•", height=40); self.pw2.pack(fill="x")

        hint = "กติกา: Username/รหัสผ่าน ต้องมี a–z, A–Z, 0–9 อย่างละ ≥1 และยาว ≥ 8"
        ctk.CTkLabel(c, text=hint, text_color=SUBINK).pack(anchor="w", pady=(6,2))

        ctk.CTkButton(c, text="สมัครสมาชิก", height=44,
                      fg_color=BTN_FG, hover_color=BTN_HOVER, text_color=BTN_TEXT,
                      command=self.attempt_register).pack(fill="x", pady=(12,8))
        ctk.CTkButton(c, text="กลับไปหน้าเข้าสู่ระบบ",
                      fg_color=BTN_FG, hover_color=BTN_HOVER, text_color=BTN_TEXT,
                      command=lambda: self.root_page.show_subpage("LoginView")).pack(pady=(6,0))

    def _digits_only_validate(self, proposed: str) -> bool:
        if proposed == "": return True
        return proposed.isdigit() and len(proposed) <= 10

    def attempt_register(self):
        username = (self.username.get() or "").strip()
        email    = (self.email.get() or "").strip().lower()
        phone    = (self.phone.get() or "").strip()
        p1       = (self.pw.get() or "")
        p2       = (self.pw2.get() or "")

        ok, msg = validate_username(username)
        if not ok: return self.set_status(msg)
        if not email: return self.set_status("กรุณากรอกอีเมล")
        ok, msg = validate_phone(phone)
        if not ok: return self.set_status(msg)
        ok, msg = validate_password(p1)
        if not ok: return self.set_status(msg)
        if p1 != p2: return self.set_status("รหัสผ่านทั้งสองช่องไม่ตรงกัน")

        ok, err = create_user_plain(username, email, phone, p1)
        if ok:
            self.set_status("สมัครสมาชิกสำเร็จ ล็อกอินเพื่อเข้าใช้งาน", success=True)
            self.after(900, lambda: self.root_page.show_subpage("LoginView"))
        else:
            self.set_status(err or "สมัครสมาชิกไม่สำเร็จ")

class ForgotView(PageBase):
    def __init__(self, parent, root_page: "LoginPage"):
        super().__init__(parent, root_page)
        c = ctk.CTkFrame(self, fg_color=CARD_BG); c.pack(fill="both", expand=True, padx=36, pady=36)

        ctk.CTkLabel(c, text="ลืมรหัสผ่าน", font=ctk.CTkFont(size=20, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(c, text="กรอกอีเมลและตั้งรหัสผ่านใหม่ (เดโม: ไม่มีขั้นตอนสร้างรหัสรีเซ็ต)", text_color=SUBINK)\
            .pack(anchor="w", pady=(0,8))

        self.email = ctk.CTkEntry(c, placeholder_text="example@mail.com", height=40); self.email.pack(fill="x", pady=(6,6))
        ctk.CTkLabel(c, text="รหัสผ่านใหม่ *").pack(anchor="w", pady=(6,2))
        self.newpw = ctk.CTkEntry(c, show="•", height=40); self.newpw.pack(fill="x")
        ctk.CTkLabel(c, text="ยืนยันรหัสผ่านใหม่ *").pack(anchor="w", pady=(6,2))
        self.newpw2 = ctk.CTkEntry(c, show="•", height=40); self.newpw2.pack(fill="x")

        ctk.CTkLabel(c, text="กติกา: รหัสผ่านใหม่ต้องมี a–z, A–Z, 0–9 อย่างละ ≥ 1 และยาว ≥ 8",
                     text_color=SUBINK).pack(anchor="w", pady=(6,2))

        ctk.CTkButton(c, text="รีเซ็ตรหัสผ่าน", height=44,
                      fg_color=BTN_FG, hover_color=BTN_HOVER, text_color=BTN_TEXT,
                      command=self.reset_password).pack(fill="x", pady=(12,6))
        ctk.CTkButton(c, text="กลับไปหน้าเข้าสู่ระบบ",
                      fg_color=BTN_FG, hover_color=BTN_HOVER, text_color=BTN_TEXT,
                      command=lambda: self.root_page.show_subpage("LoginView")).pack()

    def _update_password_plain(self, user_id: int, new_pw: str):
        try:
            if hasattr(self.db, "update_user_password_plain"):
                self.db.update_user_password_plain(int(user_id), new_pw)
                return True
        except Exception:
            pass
        try:
            with sqlite3.connect(DB_FILE) as conn:
                cur = conn.cursor()
                cur.execute("UPDATE users SET password=? WHERE id=?", (new_pw, int(user_id)))
                conn.commit()
            return True
        except Exception:
            return False

    def reset_password(self):
        email = (self.email.get() or "").strip().lower()
        p1, p2 = (self.newpw.get() or ""), (self.newpw2.get() or "")
        if not email: return self.set_status("กรุณากรอกอีเมล")
        ok, msg = validate_password(p1)
        if not ok: return self.set_status(msg)
        if p1 != p2: return self.set_status("รหัสผ่านทั้งสองช่องไม่ตรงกัน")

        try:
            u = self.db.get_user_by_email(email)
        except Exception:
            u = None
        if not u:
            return self.set_status("ไม่พบบัญชีผู้ใช้อีเมลนี้")

        if self._update_password_plain(int(u["id"]), p1):
            self.set_status("รีเซ็ตรหัสผ่านสำเร็จ สามารถเข้าสู่ระบบด้วยรหัสใหม่", success=True)
            self.after(900, lambda: self.root_page.show_subpage("LoginView"))
        else:
            self.set_status("เกิดข้อผิดพลาด ไม่สามารถอัปเดตรหัสผ่านได้")

# ===================== Standalone Runner =====================
if __name__ == "__main__":
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")

    class _MiniRouter(ctk.CTk):
        def __init__(self):
            super().__init__()
            self.title(APP_TITLE)
            try: self.state("zoomed")
            except Exception: pass
            self.geometry(f"{BASE_W}x{BASE_H}")
            self.configure(fg_color=BG_COLOR)

            self.db = DB(DB_FILE)

            self.container = ctk.CTkFrame(self, fg_color=BG_COLOR)
            self.container.pack(fill="both", expand=True)
            self.container.grid_rowconfigure(0, weight=1)
            self.container.grid_columnconfigure(0, weight=1)

            self.current_page = LoginPage(self.container, app=self)
            self.current_page.grid(row=0, column=0, sticky="nsew")

            self.current_user = None

        def _switch_to(self, new_frame: ctk.CTkFrame):
            if getattr(self, "current_page", None) is not None:
                try: self.current_page.destroy()
                except Exception: pass
            self.current_page = new_frame
            self.current_page.grid(row=0, column=0, sticky="nsew")

                # ✅ เรียกจาก LoginPage._login_success(user_dict)
        def after_login(self, user_row: dict):
            self.current_user = user_row
            role = (user_row.get("role") or "").strip().lower()
            display_name = (user_row.get("username") or user_row.get("email") or "User")

            # ให้แน่ใจว่า path นี้อยู่ใน sys.path (กัน import ไม่เจอไฟล์ข้างๆ)
            here = os.path.dirname(os.path.abspath(__file__))
            if here not in sys.path:
                sys.path.insert(0, here)

            if role == "admin":
                # ---- ไปหน้าแอดมิน (ฝังเป็น Frame) ----
                try:
                    admin_mod = importlib.import_module("admin")  # ต้องมี admin.py ที่นิยาม AdminFrame
                    AdminFrame = getattr(admin_mod, "AdminFrame")
                    try:
                        page = AdminFrame(self.container, app=self, current_admin_name=display_name, current_user=user_row)
                    except TypeError:
                        try:
                            page = AdminFrame(self.container, app=self, current_user=user_row)
                        except TypeError:
                            try:
                                page = AdminFrame(self.container, app=self)
                            except TypeError:
                                page = AdminFrame(self.container)
                    self._switch_to(page)
                    return
                except Exception as e:
                    traceback.print_exc()
                    messagebox.showerror("Admin", f"เปิดหน้าแอดมินไม่สำเร็จ:\n{e}")
                    return

                        # ---- ลูกค้า (ฝังในหน้าเดียวกัน แบบกัน pack/grid ชนกันด้วย host wrapper) ----
            try:
                # ใช้ชื่อโมดูลจาก CUSTOMER_MODULE_NAME ให้ตรงกับไฟล์ลูกค้า
                cust_mod = importlib.import_module(CUSTOMER_MODULE_NAME)

                # หา class ที่มีอยู่จริง
                for name in ("CustomerFrame", "CustomerApp", "App"):
                    if hasattr(cust_mod, name):
                        CustomerClass = getattr(cust_mod, name)
                        break
                else:
                    raise ImportError(f"ไม่พบคลาส CustomerFrame/CustomerApp/App ในโมดูล {CUSTOMER_MODULE_NAME}")

                # 1) host frame เป็น container กลาง (กัน pack/grid ชนกับ container)
                host = ctk.CTkFrame(self.container, fg_color=BG_COLOR)
                self._switch_to(host)
                host.grid_rowconfigure(0, weight=1)
                host.grid_columnconfigure(0, weight=1)

                # 2) สร้างหน้าลูกค้า พร้อมส่ง on_logout ให้เรียกกลับมา self.logout -> กลับหน้า Login
                page = None
                # ลองรูปแบบ constructor หลายแบบ เพื่อรองรับโค้ดเดิมของคุณ
                tried = []
                for args in (
                    dict(user=user_row, on_logout=self.logout),
                    dict(current_user=user_row, on_logout=self.logout),
                    dict(user=user_row),
                    dict(current_user=user_row),
                    dict(),
                ):
                    try:
                        page = CustomerClass(host, **args)
                        break
                    except TypeError as e:
                        tried.append((args, str(e)))
                        page = None

                if page is None:
                    raise TypeError(f"สร้างหน้าลูกค้าไม่สำเร็จ (args ที่ลอง: {tried})")

                # 3) ถ้ายังไม่ได้จัดวางตัวเอง เราจะ pack ให้
                placed = False
                for checker in ("pack_info", "grid_info", "place_info"):
                    try:
                        info = getattr(page, checker)()
                        if info: placed = True
                    except Exception:
                        pass
                if not placed:
                    page.pack(fill="both", expand=True)

                return

            except Exception as e:
                traceback.print_exc()
                return

        def logout(self):
            login_page = LoginPage(self.container, app=self)
            self._switch_to(login_page)

    _MiniRouter().mainloop()
