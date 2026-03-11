# customer_app.py — TIMELESS FOCUS (Customer) — CTkFrame + store_db (NO guest mode)
import os, tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk, ImageDraw
import customtkinter as ctk

# ใช้ DB ชั้นเดียวจาก store_db.py
from store_db import DB, DB_FILE, short_id, now_str, ensure_dir, VAT_RATE

# ===== UI CONFIG =====
APP_TITLE   = "TIMELESS FOCUS (Customer) — CTk + SQLite"
BASE_W, BASE_H = 1366, 768

BAR_H       = 56
BAR_BG      = "#000000"
BAR_FG      = "#FFFFFF"
HOVER_DARK  = "#1f2937"

INK         = "#0F172A"
SUBINK      = "#334155"
ACCENT      = "#111827"
BORDER      = "#CBD5E1"
BG_COLOR    = "#ECEFF3"

LOGO_PATH   = r'c:\Users\fokas\OneDrive\Desktop\python\logolove.png'

BRAND_DATA = {
    "CASIO": ["G-SHOCK", "EDIFICE", "BABY-G", "PRO TREK"],
    "SEIKO": ["Prospex", "Presage", "5 Sports"],
    "GUESS": ["Active", "Dress", "Casual"],
    "ADIDAS": ["Originals", "Performance", "Adicolor"],
}
CURRENCY = "฿"
QR_IMAGE_PATH = r"c:\Users\fokas\OneDrive\Desktop\python\QR.jpg"

def fmt_money(x: float) -> str:
    return f"{CURRENCY}{x:,.2f}"

def _open_file(fp: str):
    try:
        if not (fp and os.path.exists(fp)):
            return
        if os.name == "nt":
            os.startfile(fp)  # type: ignore
        elif sys.platform == "darwin":
            subprocess.Popen(["open", fp])
        else:
            subprocess.Popen(["xdg-open", fp])
    except Exception as e:
        print("Open file error:", e)

class CustomerFrame(ctk.CTkFrame):
    """หน้าลูกค้าแบบ CTkFrame (ฝังใน Router ได้) — ต้องส่ง user เข้ามาเสมอ (ไม่รองรับ guest)"""
    def __init__(self, master, user: dict, on_logout=None):
        if not user or not user.get("id"):
            raise RuntimeError("CustomerFrame requires a valid logged-in user (no guest mode).")

        super().__init__(master, fg_color=BG_COLOR)
        self.user = dict(user)
        self.db = DB(DB_FILE)
        self.on_logout = on_logout  

        # ----- state -----
        self._img_cache = {}
        self.cart = {}  # {product_id: qty}
        self.cart_count = tk.IntVar(value=0)
        self.wishlist = set()
        self.wishlist_count = tk.IntVar(value=0)

        # Search state
        self.search_var = tk.StringVar()
        self._search_items = []
        self._search_idx = -1
        self._search_after_id = None

        # Sort state (ใหม่: เรียงราคาถูก→แพง เป็นค่าเริ่มต้น)
        self.sort_var = tk.StringVar(value="ราคาต่ำ→สูง")

        greet_name = self.user.get("username") or self.user.get("email") or "ลูกค้า"
        self._greet_text = f"สวัสดีคุณ {greet_name}"

        # Layout root (ภายใน Frame นี้)
        self.pack(fill="both", expand=True)
        self._build_bar()
        self._build_banner()
        self._build_content()

        # initial
        self._rebuild_search_index()
        self.render(self.show_all)

        # close search panel on outside click
        self.bind_all("<Button-1>", self._maybe_close_search, add="+")

    # ---------------- BAR ----------------
    def _build_bar(self):
        self.bar = ctk.CTkFrame(self, height=BAR_H, corner_radius=0, fg_color=BAR_BG)
        self.bar.pack(side="top", fill="x")
        self.bar.pack_propagate(False)

        # Left: logo
        left = ctk.CTkFrame(self.bar, fg_color="transparent")
        left.pack(side="left", padx=(24,12), pady=(4,4))
        if LOGO_PATH and os.path.exists(LOGO_PATH):
            img = Image.open(LOGO_PATH)
            target_h = min(48, BAR_H - 8)
            scale = target_h / img.height
            new_w = int(img.width * scale); new_h = int(img.height * scale)
            img = img.resize((new_w, new_h), Image.LANCZOS)
            self._img_cache['logo'] = ImageTk.PhotoImage(img)
            lb = ctk.CTkLabel(left, image=self._img_cache['logo'], text="")
            lb.pack(side="left")
            lb.bind("<Button-1>", lambda e: self.render(self.show_all, clear_stack=True))
        else:
            ctk.CTkLabel(left, text="TIMELESS FOCUS", text_color=BAR_FG,
                         font=ctk.CTkFont(size=18, weight="bold")).pack(anchor="w")

        # center: Greeting + brand buttons + contact
        center = ctk.CTkFrame(self.bar, fg_color="transparent"); center.pack(side="left", expand=True)

        ctk.CTkLabel(
            center,
            text=self._greet_text,
            text_color=BAR_FG,
            fg_color="#111827",
            corner_radius=999,
            padx=12, pady=6,
            font=ctk.CTkFont(size=14, weight="bold")
        ).pack(side="left", padx=(6,18), pady=(10,8))

        for brand in BRAND_DATA.keys():
            ctk.CTkButton(center, text=brand, width=96, height=34,
                          fg_color="transparent", hover_color=HOVER_DARK, text_color=BAR_FG,
                          corner_radius=6,
                          command=lambda b=brand: self.navigate(self.show_brand, b)).pack(side="left", padx=10, pady=(10,8))

        spacer = ctk.CTkFrame(center, fg_color="transparent"); spacer.pack(side="left", fill="x", expand=True)

        ctk.CTkButton(center, text="ติดต่อเรา", width=96, height=34,
                      fg_color="transparent", hover_color=HOVER_DARK, text_color=BAR_FG,
                      corner_radius=6,
                      command=lambda: self.navigate(self.show_contact_page)).pack(side="left", padx=10, pady=(10,8))

        # right: search + icons
        right = ctk.CTkFrame(self.bar, fg_color="transparent")
        right.pack(side="right", padx=(8,16))

        self.search_wrap = ctk.CTkFrame(right, fg_color="transparent"); self.search_wrap.pack(side="left", pady=(10,0))
        ctk.CTkLabel(self.search_wrap, text="🔍", text_color=BAR_FG).pack(side="left", padx=(0,6))
        self.search_entry = ctk.CTkEntry(self.search_wrap, textvariable=self.search_var, width=260,
                                         placeholder_text="ค้นหาสินค้า", height=32)
        self.search_entry.pack(side="left")
        self.search_entry.bind("<KeyRelease>", self._on_search_key)
        self.search_entry.bind("<Return>", lambda e: self._activate_search_sel())
        self.search_entry.bind("<Up>",    lambda e: self._move_search_sel(-1))
        self.search_entry.bind("<Down>",  lambda e: self._move_search_sel(+1))
        self.search_entry.bind("<Escape>", lambda e: self._hide_search())

        # floating panel
        self.search_panel = ctk.CTkFrame(self, fg_color="#ffffff", corner_radius=12)
        self.search_card  = ctk.CTkFrame(self.search_panel, fg_color="#ffffff", corner_radius=12)
        self.search_card.pack(fill="both", expand=True)
        self.search_list  = ctk.CTkScrollableFrame(self.search_card, fg_color="#ffffff")
        self.search_list.pack(fill="both", expand=True, padx=8, pady=8)

        self._icon(right, "🛒", lambda: self.navigate(self.show_cart_page), self.cart_count).pack(side="left", padx=4)
        self._icon(right, "♡",  lambda: self.navigate(self.show_wishlist_page), self.wishlist_count).pack(side="left", padx=4)
        self._icon(right, "👤", lambda: self.navigate(self.show_user_page)).pack(side="left", padx=4)

        ctk.CTkFrame(self.bar, height=1, fg_color="#111111").pack(side="bottom", fill="x")

    def _icon(self, parent, text, command, badge_var=None):
        box = ctk.CTkFrame(parent, fg_color="transparent")
        btn = ctk.CTkButton(box, text=text, width=36, height=32,
                            fg_color="transparent", hover_color=HOVER_DARK, text_color=BAR_FG,
                            command=command)
        btn.pack()
        if badge_var is not None:
            badge = tk.Label(box, textvariable=badge_var, bg="#EF4444", fg="white",
                             padx=5, pady=1, font=("Segoe UI",8,"bold"))
            def update_badge(*_):
                v = int(badge_var.get())
                if v>0: badge.place(in_=btn._text_label, relx=1.0, x=-6, y=-6, anchor="ne")
                else:   badge.place_forget()
            try: badge_var.trace_add("write", update_badge)
            except: badge_var.trace("w", lambda *_: update_badge())
            update_badge()
        return box

        # ================= LOGOUT =================
    def _do_logout(self):
        ok = messagebox.askyesno("ออกจากระบบ", "คุณต้องการออกจากระบบหรือไม่?")
        if not ok:
            return
        try:
            self.cart.clear()
            self.wishlist.clear()
            self.cart_count.set(0)
            self.wishlist_count.set(0)
        except Exception:
            pass
        if callable(self.on_logout):
            try:
                self.on_logout()
                return
            except Exception as e:
                print("Logout callback error:", e)
        self.winfo_toplevel().destroy()

    # ---------------- Banner ----------------
    def _build_banner(self):
        self.banner_box = ctk.CTkFrame(self, height=40, fg_color="transparent")
        self.banner_box.pack(side="top", fill="x")
        self.banner_box.grid_columnconfigure(0, weight=1)
        self.banner_box.grid_columnconfigure(1, weight=0)
        self.banner_box.grid_columnconfigure(2, weight=1)

        self.banner_chip = ctk.CTkLabel(
            self.banner_box, text="", text_color="#ffffff",
            fg_color="#0f172a", corner_radius=999, padx=16, pady=6
        )
        self.banner_chip.grid(row=0, column=1, pady=6)

        self.back_btn = ctk.CTkButton(
            self.banner_box, text="← กลับ", width=110, command=self.go_back
        )
        self.back_btn.grid(row=0, column=2, sticky="e", padx=12, pady=6)
        self.back_btn.grid_remove()

    def _show_back(self, show: bool):
        if show: self.back_btn.grid()
        else:    self.back_btn.grid_remove()

    def notify(self, text, color="#0f172a"):
        self.banner_chip.configure(text=text, fg_color=color)

    # ---------------- CONTENT AREA ----------------
    def _build_content(self):
        self.content = ctk.CTkScrollableFrame(self, fg_color=BG_COLOR, corner_radius=0)
        self.content.pack(side="top", fill="both", expand=True)

        self.page = ctk.CTkFrame(self.content, fg_color=BG_COLOR)
        self.page.pack(fill="both", expand=True)

        for c in range(4):
            self.page.grid_columnconfigure(c, weight=1)

        try:
            self.content._parent_canvas.configure(highlightthickness=0, bd=0)
        except Exception:
            pass

    def _reset_page_grid(self):
        for r in range(0, 30):
            try:
                self.page.grid_rowconfigure(r, weight=0, minsize=0)
            except: pass
        for c in range(4):
            try:
                self.page.grid_columnconfigure(c, weight=1, minsize=0)
            except: pass

    def _clear_page(self):
        for w in self.page.winfo_children(): w.destroy()
        self._reset_page_grid()

    # ---------- Navigation ----------
    def render(self, fn, *args, clear_stack=False, **kwargs):
        if clear_stack:
            self.nav_stack = []
        if not hasattr(self, "nav_stack"):
            self.nav_stack = []
        self.current_view = (fn, args, kwargs)
        self._clear_page()
        self._show_back(bool(self.nav_stack))
        fn(*args, **kwargs)
        try:
            self.content._parent_canvas.yview_moveto(0)
        except Exception:
            pass

    def navigate(self, fn, *args, **kwargs):
        if not hasattr(self, "nav_stack"):
            self.nav_stack = []
        if self.current_view:
            self.nav_stack.append(self.current_view)
        self.render(fn, *args, **kwargs)

    def go_back(self):
        if not getattr(self, "nav_stack", []):
            self.render(self.show_all, clear_stack=True)
            return
        prev = self.nav_stack.pop()
        self.render(prev[0], *prev[1], **prev[2])

    # ==================== SEARCH ====================
    def _on_search_key(self, _evt):
        text = self.search_var.get().strip()
        if self._search_after_id is not None:
            try: self.after_cancel(self._search_after_id)
            except: pass
            self._search_after_id = None
        if not text:
            self._hide_search()
            return
        self._search_after_id = self.after(120, lambda: (
            self._build_search_results(text),
            self._position_search_panel()
        ))

    def _position_search_panel(self):
        try:
            ex = self.search_entry.winfo_rootx() - self.winfo_rootx()
            ey = self.search_entry.winfo_rooty() - self.winfo_rooty() + self.search_entry.winfo_height()
            width = self.search_entry.winfo_width()
            self.search_panel.place(x=ex, y=ey+6, width=max(360, width))
        except: pass

    def _hide_search(self, *_):
        self.search_panel.place_forget()
        self._search_items.clear()
        self._search_idx = -1

    def _show_search(self):
        if not self._search_items:
            self._hide_search(); return
        if not self.search_panel.winfo_ismapped():
            self._position_search_panel()

    def _maybe_close_search(self, event):
        w = event.widget
        if w is self.search_entry or self._is_child_of(w, self.search_panel) or self._is_child_of(w, self.search_entry):
            return
        self._hide_search()

    def _is_child_of(self, widget, parent):
        while widget:
            if widget is parent:
                return True
            widget = widget.master
        return False

    def _move_search_sel(self, step):
        if not self._search_items:
            return "break"
        self._search_idx = (self._search_idx + step) % len(self._search_items)
        for i, (_k, _p, row) in enumerate(self._search_items):
            row.configure(fg_color=("#f2f4f7" if i == self._search_idx else "#ffffff"))
        self._ensure_search_item_visible(self._search_idx)
        return "break"

    def _ensure_search_item_visible(self, index):
        try:
            container = self.search_list
            if not (0 <= index < len(self._search_items)):
                return
            _k, _p, row = self._search_items[index]
            can = getattr(container, "_parent_canvas", None)
            if can is None:
                for ch in container.winfo_children():
                    if ch.winfo_class().lower().endswith("canvas"):
                        can = ch; break
            if can is None: return
            row_y = row.winfo_y(); row_h = row.winfo_height()
            top = int(can.canvasy(0))
            view_h = int(can.winfo_height())
            bottom = top + view_h
            if row_y < top + 8:
                can.yview_moveto(max((row_y - 8) / max(container.winfo_height(), 1), 0))
            elif row_y + row_h > bottom - 8:
                can.yview_moveto(max(((row_y + row_h) - view_h + 8) / max(container.winfo_height(), 1), 0))
        except: pass

    def _activate_search_sel(self):
        if 0 <= self._search_idx < len(self._search_items):
            kind, payload, _ = self._search_items[self._search_idx]
            self._run_search_action(kind, payload)
        else:
            q = self.search_var.get().strip()
            prods = self.db.list_products(q=q)
            self.navigate(self.show_listing, prods, f"ผลการค้นหา: {q} ({len(prods)} รายการ)")
            self.notify(f"แสดงผลการค้นหาเกี่ยวกับ '{q}'", "#0f172a")
            self._hide_search()

    def _run_search_action(self, kind, payload):
        if kind == "product":
            self._hide_search(); self.navigate(self.open_detail_page, payload["id"])
        elif kind == "brand":
            self._hide_search(); self.navigate(self.show_brand, payload)
        elif kind == "model":
            self._hide_search(); self.navigate(self.show_listing, self.db.list_products(model=payload), f"รุ่น {payload}")
        elif kind == "see_all":
            q = payload; self._hide_search()
            self.navigate(self.show_listing, self.db.list_products(q=q), f"ผลการค้นหา: {q}")

    def _build_search_results(self, text):
        for w in self.search_list.winfo_children(): w.destroy()
        self._search_items.clear(); self._search_idx = -1

        q = text.strip(); ql = q.lower()
        prods = self.db.list_products(q=q)[:6]
        brand_hits, model_hits = [], []
        for b, models in BRAND_DATA.items():
            if ql in b.lower(): brand_hits.append(b)
            for m in models:
                if ql in m.lower(): model_hits.append(m)
        brand_hits = brand_hits[:4]; model_hits = model_hits[:4]

        if not prods and not brand_hits and not model_hits:
            self._hide_search(); return

        if prods:
            self._section_title(self.search_list, "สินค้า")
            for p in prods:
                row = self._product_row(self.search_list, p, q)
                self._search_items.append(("product", p, row))

        if brand_hits or model_hits:
            self._section_title(self.search_list, "แบรนด์ & รุ่น")
            for b in brand_hits:
                row = self._simple_row(self.search_list, f"แบรนด์: {b}")
                row.bind("<Button-1>", lambda e, bb=b: self._run_search_action("brand", bb))
                self._search_items.append(("brand", b, row))
            for m in model_hits:
                row = self._simple_row(self.search_list, f"รุ่น: {m}")
                row.bind("<Button-1>", lambda e, mm=m: self._run_search_action("model", mm))
                self._search_items.append(("model", m, row))

        footer = ctk.CTkFrame(self.search_list, fg_color="#ffffff"); footer.pack(fill="x", pady=(6,0))
        btn_all = ctk.CTkButton(footer, text=f"ดูผลลัพธ์ทั้งหมดสำหรับ “{q}” →",
                                text_color="#0f172a", fg_color="#eef2ff", hover_color="#e0e7ff",
                                corner_radius=8, command=lambda: self._run_search_action("see_all", q))
        btn_all.pack(fill="x")
        self._show_search()

    def _section_title(self, parent, text):
        wrap = ctk.CTkFrame(parent, fg_color="#ffffff"); wrap.pack(fill="x", pady=(2,4))
        ctk.CTkLabel(wrap, text=text, text_color="#6b7280",
                     font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", padx=4)

    def _product_row(self, parent, p, q):
        row = ctk.CTkFrame(parent, fg_color="#ffffff", corner_radius=8)
        row.pack(fill="x", pady=2)
        row.bind("<Enter>", lambda e: row.configure(fg_color="#f2f4f7"))
        row.bind("<Leave>", lambda e: row.configure(fg_color="#ffffff"))

        left = ctk.CTkFrame(row, fg_color="transparent", width=48, height=48)
        left.pack(side="left", padx=6, pady=6); left.pack_propagate(False)
        if p.get("image") and os.path.exists(p["image"] or ""):
            im = Image.open(p["image"]).resize((48,48), Image.LANCZOS)
            key = f"thumb_{p['id']}"; self._img_cache[key] = ImageTk.PhotoImage(im)
            ctk.CTkLabel(left, image=self._img_cache[key], text="").pack()
        else:
            ctk.CTkLabel(left, text="—", text_color="#9ca3af").pack()

        center = ctk.CTkFrame(row, fg_color="transparent")
        center.pack(side="left", fill="x", expand=True)
        name = self._hilite(p["name"], q)
        meta = f"{p['brand']} • {p['model']}"
        ctk.CTkLabel(center, text=name, text_color="#111827",
                     font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(center, text=meta, text_color="#6b7280",
                     font=ctk.CTkFont(size=11)).pack(anchor="w")

        right = ctk.CTkFrame(row, fg_color="transparent"); right.pack(side="right", padx=8)
        ctk.CTkLabel(right, text=f"฿{float(p['price']):,}", text_color="#16A34A",
                     font=ctk.CTkFont(size=12, weight="bold")).pack()

        row.bind("<Button-1>", lambda e, pp=p: self._run_search_action("product", pp))
        for child in row.winfo_children():
            child.bind("<Button-1>", lambda e, pp=p: self._run_search_action("product", pp))
        return row

    def _simple_row(self, parent, text):
        row = ctk.CTkFrame(parent, fg_color="#ffffff", corner_radius=8)
        row.pack(fill="x", pady=2)
        row.bind("<Enter>", lambda e: row.configure(fg_color="#f2f4f7"))
        row.bind("<Leave>", lambda e: row.configure(fg_color="#ffffff"))
        ctk.CTkLabel(row, text=text, text_color="#111827",
                     font=ctk.CTkFont(size=12)).pack(anchor="w", padx=10, pady=10)
        return row

    def _hilite(self, full, q):
        if not q: return full
        idx = full.lower().find(q.lower())
        if idx == -1: return full
        return full[:idx] + "【" + full[idx:idx+len(q)] + "】" + full[idx+len(q):]

    # ---------------- Listing / Brand ----------------
    def _rebuild_search_index(self):
        terms = set()
        for b, models in BRAND_DATA.items():
            terms.add(b); [terms.add(m) for m in models]
        for p in self.db.list_products():
            terms.add(p["name"]); terms.add(p["brand"]); terms.add(p["model"])
        self.search_terms = sorted(t for t in terms if t)

    def _sort_items(self, items):
        mode = (self.sort_var.get() or "").strip()
        if mode == "ราคาสูง→ต่ำ":
            return sorted(items, key=lambda p: float(p.get("price", 0)), reverse=True)
        # ดีฟอลต์: ต่ำ→สูง
        return sorted(items, key=lambda p: float(p.get("price", 0)))

    def show_all(self):
        items = self.db.list_products()
        self.show_listing(items, f"นาฬิกาทั้งหมด ({len(items)})")
        self.notify("แสดงสินค้าทั้งหมด")

    def show_brand(self, brand):
        items = self.db.list_products(brand=brand)
        self.show_listing(items, f"{brand} • สินค้าทั้งหมด ({len(items)})")
        self.notify(f"แบรนด์ {brand}")

    def show_listing(self, items, title):
        # ===== แถบบน: ชื่อ + ตัวเลือกเรียงราคา =====
        title_frame = ctk.CTkFrame(self.page, fg_color=BG_COLOR)
        title_frame.grid(row=0, column=0, columnspan=4, sticky="ew", padx=12, pady=(0,6))
        title_frame.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(title_frame, text=title, text_color=SUBINK,
                     font=ctk.CTkFont(size=13)).grid(row=0, column=0, sticky="w")

        sort_box = ctk.CTkFrame(title_frame, fg_color=BG_COLOR)
        sort_box.grid(row=0, column=1, sticky="e")
        ctk.CTkLabel(sort_box, text="เรียงตาม:", text_color=SUBINK).pack(side="left", padx=(0,6))
        ctk.CTkOptionMenu(
            sort_box,
            values=["ราคาต่ำ→สูง", "ราคาสูง→ต่ำ"],
            variable=self.sort_var,
            command=lambda _v: self.render(self.show_listing, items, title)  # รีเรนเดอร์ด้วยโหมดใหม่
        ).pack(side="left")

        items = self._sort_items(list(items))  # เรียงราคาตามโหมด

        row_index = 1
        col = 0
        if not items:
            ctk.CTkLabel(self.page, text="(ยังไม่มีสินค้าในหมวดนี้)", text_color=SUBINK
                         ).grid(row=row_index, column=0, padx=12, pady=24, sticky="w")
            return

        for p in items:
            card = ctk.CTkFrame(self.page, corner_radius=12)
            card.grid(row=row_index, column=col, padx=12, pady=12, sticky="nsew")

            img_frame = ctk.CTkFrame(card, fg_color="transparent"); img_frame.pack(fill="x", pady=(8,4))
            if p.get("image") and os.path.exists(p["image"] or ""):
                img = Image.open(p["image"]).resize((180,180), Image.LANCZOS)
                key = f"prod_{p['id']}"; self._img_cache[key] = ImageTk.PhotoImage(img)
                ctk.CTkLabel(img_frame, image=self._img_cache[key], text="").pack()
            else:
                ctk.CTkLabel(img_frame, text="(ไม่มีรูป)", text_color=SUBINK).pack()

            ctk.CTkLabel(card, text=p["name"], font=ctk.CTkFont(size=12, weight="bold")).pack()
            stock_txt = "สินค้าหมด" if p["out_of_stock"] or int(p["stock"])<=0 else f"คงเหลือ {int(p['stock'])}"
            stock_fg  = "#DC2626" if "หมด" in stock_txt else "#475569"
            ctk.CTkLabel(card, text=stock_txt, text_color=stock_fg).pack()
            ctk.CTkLabel(card, text=f"฿{float(p['price']):,}", text_color="#16A34A").pack()

            btns = ctk.CTkFrame(card, fg_color="transparent"); btns.pack(pady=(6,10))
            ctk.CTkButton(btns, text="รายละเอียด", width=100,
                          command=lambda pid=p["id"]: self.navigate(self.open_detail_page, pid)
                          ).pack(side="left", padx=4)
            add_btn = ctk.CTkButton(btns, text="ใส่ตะกร้า", width=100,
                                    command=lambda pid=p["id"]: self.add_to_cart(pid))
            add_btn.pack(side="left", padx=4)
            ctk.CTkButton(btns, text="♡ ถูกใจ", width=100,
                          command=lambda pid=p["id"]: self.toggle_wishlist(pid)
                          ).pack(side="left", padx=4)
            if p["out_of_stock"] or int(p["stock"])<=0:
                add_btn.configure(state="disabled", text="สินค้าหมด")

            col += 1
            if col >= 4:
                col = 0
                row_index += 1

    # ---------- Helpers for gallery/detail ----------
    def _photo(self, key, pil_image, size):
        w, h = size
        im = pil_image.copy()
        im.thumbnail((w, h), Image.LANCZOS)
        self._img_cache[key] = ImageTk.PhotoImage(im)
        return self._img_cache[key]

    def _load_gallery_images(self, p):
        from PIL import Image as PILImage, ImageDraw as PILDraw
        paths = []
        raw = (p.get("image") or "").strip()
        if raw:
            parts = [s.strip() for s in raw.replace("|", ";").split(";") if s.strip()]
            for fp in parts:
                if os.path.exists(fp):
                    paths.append(fp)
        images = []
        for fp in paths:
            try: images.append(PILImage.open(fp).convert("RGB"))
            except Exception: pass
        if not images:
            im = PILImage.new("RGB", (900, 900), "#E5E7EB")
            d = PILDraw.Draw(im)
            d.rectangle([20, 20, 880, 880], outline="#9CA3AF", width=6)
            d.text((60, 60), "(ไม่มีรูป)", fill="#6B7280")
            images = [im]
        if len(images) == 1: images = images * 2
        return images[:8]

    # ---------------- Detail / Cart / Wishlist / Checkout / Contact / User / Order detail ----------------
    def open_detail_page(self, pid):
        p = self.db.get_product(pid)
        if not p:
            self.notify("ไม่พบสินค้า", "#7c2d12"); return

        wrap = ctk.CTkFrame(self.page, fg_color=BG_COLOR)
        wrap.grid(row=0, column=0, columnspan=4, sticky="nsew", padx=12, pady=12)
        wrap.grid_columnconfigure(0, weight=1)
        wrap.grid_columnconfigure(1, weight=1)

        left  = ctk.CTkFrame(wrap, fg_color=BG_COLOR)
        right = ctk.CTkFrame(wrap, fg_color=BG_COLOR)
        left.grid(row=0, column=0, sticky="nsew", padx=(8,12))
        right.grid(row=0, column=1, sticky="nsew", padx=(12,8))

        from PIL import Image as PILImage
        G_MAIN = (520, 520)
        G_TH   = (88, 88)
        imgs = self._load_gallery_images(p)

        grid_top = ctk.CTkFrame(left, fg_color="white", corner_radius=12)
        grid_top.pack(fill="x", pady=(0,10))
        grid_top.grid_columnconfigure(0, weight=1)
        grid_top.grid_columnconfigure(1, weight=1)

        im0 = self._photo(f"g_main0_{p['id']}", imgs[0], G_MAIN)
        ctk.CTkLabel(grid_top, image=im0, text="").grid(row=0, column=0, padx=6, pady=6, sticky="nsew")

        im1 = self._photo(f"g_main1_{p['id']}", imgs[1], G_MAIN)
        ctk.CTkLabel(grid_top, image=im1, text="").grid(row=0, column=1, padx=6, pady=6, sticky="nsew")

        thumbs_bar = ctk.CTkFrame(left, fg_color=BG_COLOR)
        thumbs_bar.pack(fill="x")
        for i, pil in enumerate(imgs[2:6], start=2):
            ph = self._photo(f"g_th_{p['id']}_{i}", pil, G_TH)
            box = ctk.CTkFrame(thumbs_bar, fg_color="white", corner_radius=8)
            box.pack(side="left", padx=4, pady=2)
            ctk.CTkLabel(box, image=ph, text="").pack(padx=6, pady=6)

        ctk.CTkLabel(right, text=p["name"],
                     font=ctk.CTkFont(size=22, weight="bold"),
                     text_color="#111827").pack(anchor="w", pady=(2,6))

        ctk.CTkLabel(right, text=f"฿{float(p['price']):,}",
                     text_color="#111827",
                     font=ctk.CTkFont(size=20, weight="bold")).pack(anchor="w", pady=(4,12))

        stock_txt = "สินค้าหมด" if p["out_of_stock"] or int(p["stock"])<=0 else f"คงเหลือ {int(p['stock'])}"
        stock_fg  = "#DC2626" if "หมด" in stock_txt else "#475569"
        ctk.CTkLabel(right, text=stock_txt, text_color=stock_fg,
                     font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", pady=(0,10))

        desc = ctk.CTkTextbox(right, width=520, height=160)
        desc.pack(fill="x", pady=(0,12))
        desc.insert("1.0", p.get("desc") or "-")
        desc.configure(state="disabled")

        act = ctk.CTkFrame(right, fg_color=BG_COLOR); act.pack(anchor="w", pady=4)
        add_btn = ctk.CTkButton(act, text="ใส่ตะกร้า",
                                command=lambda: self.add_to_cart(pid), width=140)
        fav_btn = ctk.CTkButton(act, text="♡ กดใจ",
                                command=lambda: self.toggle_wishlist(pid), width=120)
        add_btn.pack(side="left", padx=(0,8))
        fav_btn.pack(side="left", padx=4)
        if p["out_of_stock"] or int(p["stock"])<=0:
            add_btn.configure(state="disabled", text="สินค้าหมด")

        self.notify(f"ดูรายละเอียด: {p['name']}")

    # ================= CART =================
    def _cart_totals(self):
        subtotal = 0.0
        for pid, qty in self.cart.items():
            p = self.db.get_product(pid)
            if p: subtotal += float(p["price"]) * int(qty)
        vat = round(subtotal * VAT_RATE, 2)
        grand = subtotal + vat
        return subtotal, vat, grand

    def show_cart_page(self):
        wrap = ctk.CTkFrame(self.page, fg_color=BG_COLOR)
        wrap.grid(row=0, column=0, columnspan=4, sticky="nsew", padx=16, pady=12)
        self.page.grid_rowconfigure(0, weight=1)
        self.page.grid_columnconfigure(0, weight=1)
        wrap.grid_columnconfigure(0, weight=3)
        wrap.grid_columnconfigure(1, weight=2)

        list_box = ctk.CTkScrollableFrame(wrap, fg_color="#ffffff", corner_radius=12)
        list_box.grid(row=0, column=0, sticky="nsew", padx=(0,12))
        list_box.grid_columnconfigure(0, weight=1)

        def _sync_cart_list_height(_evt=None):
            try:
                avail = self.winfo_height() - (BAR_H + 40 + 110)
                list_box.configure(height=max(360, int(avail)))
            except Exception:
                pass
        _sync_cart_list_height()
        self.bind("<Configure>", _sync_cart_list_height, add="+")

        if not self.cart:
            ctk.CTkLabel(list_box, text="ตะกร้าของคุณว่างเปล่า", text_color="#6b7280",
                         font=ctk.CTkFont(size=14, weight="bold")).pack(pady=24)
            ctk.CTkButton(self.page, text="เลือกซื้อสินค้าต่อ",
                          command=lambda: self.render(self.show_all, clear_stack=True),
                          width=160).grid(row=1, column=0, columnspan=4, pady=(8,0))
            self.notify("ตะกร้าสินค้า")
            return

        for pid, qty in list(self.cart.items()):
            p = self.db.get_product(pid)
            if not p: continue
            line_total = float(p["price"]) * int(qty)

            row = ctk.CTkFrame(list_box, fg_color="#f3f4f6", corner_radius=12)
            row.pack(fill="x", padx=12, pady=8)
            row.grid_columnconfigure(1, weight=1)

            left = ctk.CTkFrame(row, fg_color="#ffffff", corner_radius=8, width=140, height=140)
            left.grid(row=0, column=0, padx=12, pady=12)
            left.pack_propagate(False)

            if p.get("image") and os.path.exists(p["image"] or ""):
                im = Image.open(p["image"]).resize((140,140), Image.LANCZOS)
                key = f"cart_img_{p['id']}"
                self._img_cache[key] = ImageTk.PhotoImage(im)
                ctk.CTkLabel(left, image=self._img_cache[key], text="").pack(expand=True)
            else:
                ctk.CTkLabel(left, text="(ไม่มีรูป)", text_color="#9ca3af").pack(expand=True)

            mid = ctk.CTkFrame(row, fg_color="transparent")
            mid.grid(row=0, column=1, sticky="nsew", pady=12)

            ctk.CTkLabel(mid, text=p["name"], text_color="#111827",
                         font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w")
            ctk.CTkLabel(mid, text=f"{p['brand']} / {p['model']}", text_color="#6b7280").pack(anchor="w")

            ctrl = ctk.CTkFrame(mid, fg_color="transparent")
            ctrl.pack(fill="x", pady=(8,0))

            ctk.CTkLabel(ctrl, text=f"{fmt_money(float(p['price']))}",
                         font=ctk.CTkFont(size=13, weight="bold"),
                         text_color="#111827").pack(side="left", padx=(0,8))

            max_qty = max(1, min(20, int(p.get("stock", 1))))
            values = [str(i) for i in range(1, max_qty+1)]
            qty_var = tk.StringVar(value=str(qty))

            def on_change(newv, _pid=pid):
                try: n = int(newv)
                except: return
                if n <= 0: self.cart.pop(_pid, None)
                else:      self.cart[_pid] = n
                self.render(self.show_cart_page)

            ctk.CTkLabel(ctrl, text="จำนวน").pack(side="left")
            ctk.CTkOptionMenu(ctrl, values=values, variable=qty_var,
                              command=on_change, width=80).pack(side="left", padx=(6,12))

            ctk.CTkLabel(ctrl, text=f"=  {fmt_money(line_total)}",
                         font=ctk.CTkFont(size=13, weight="bold"),
                         text_color="#16A34A").pack(side="left", padx=(0,8))

            ctk.CTkButton(ctrl, text="✕", width=36, fg_color="#111827", hover_color="#0b1220",
                          command=lambda _pid=pid: (self.cart.pop(_pid, None),
                                                    self.cart_count.set(sum(self.cart.values())),
                                                    self.render(self.show_cart_page))
                          ).pack(side="right")

        subtotal, vat, grand = self._cart_totals()

        summary = ctk.CTkFrame(wrap, fg_color="#111111", corner_radius=16)
        summary.grid(row=0, column=1, sticky="nsew")
        summary.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(summary, text="สรุปคำสั่งซื้อ", text_color="#ffffff",
                     font=ctk.CTkFont(size=18, weight="bold")).grid(row=0, column=0, sticky="w", padx=16, pady=(16,8))

        def row_kv(i, k, v):
            r = ctk.CTkFrame(summary, fg_color="transparent")
            r.grid(row=i, column=0, sticky="ew", padx=16, pady=4)
            r.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(r, text=k, text_color="#d1d5db").grid(row=0, column=0, sticky="w")
            ctk.CTkLabel(r, text=v, text_color="#ffffff").grid(row=0, column=1, sticky="e")

        row_kv(1, "Subtotal", fmt_money(subtotal))
        row_kv(2, "VAT 7%", fmt_money(vat))

        ctk.CTkFrame(summary, height=1, fg_color="#222222").grid(row=10, column=0, sticky="ew", padx=16, pady=(12,4))

        total_row = ctk.CTkFrame(summary, fg_color="transparent")
        total_row.grid(row=11, column=0, sticky="ew", padx=16, pady=(4,8))
        total_row.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(total_row, text="ยอดรวมทั้งสิ้น", text_color="#ffffff",
                     font=ctk.CTkFont(size=16, weight="bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(total_row, text=f"{fmt_money(grand)}", text_color="#ffffff",
                     font=ctk.CTkFont(size=16, weight="bold")).grid(row=0, column=1, sticky="e")

        ctk.CTkButton(summary, text="ชำระเงิน →", width=240, height=44,
                      fg_color="#000000", hover_color="#0a0a0a", text_color="#ffffff",
                      font=ctk.CTkFont(size=14, weight="bold"),
                      command=lambda: self.navigate(self.show_checkout_page)
                      ).grid(row=12, column=0, pady=(8,12), padx=16, sticky="ew")

        footer = ctk.CTkFrame(self.page, fg_color=BG_COLOR)
        footer.grid(row=1, column=0, columnspan=4, sticky="ew", padx=16, pady=(0,0))
        ctk.CTkButton(footer, text="ล้างตะกร้า",
                      command=lambda: (self.cart.clear(), self.cart_count.set(0), self.render(self.show_cart_page)),
                      width=120).pack(side="right", padx=(8,0))
        ctk.CTkButton(footer, text="เลือกซื้อสินค้าต่อ",
                      command=lambda: self.render(self.show_all, clear_stack=True),
                      width=160).pack(side="right")

        self.cart_count.set(sum(self.cart.values()))
        self.notify("ตะกร้าสินค้า")

    # ================= WISHLIST =================
    def _wishlist_totals(self):
        subtotal = 0.0
        for pid in self.wishlist:
            p = self.db.get_product(pid)
            if p: subtotal += float(p["price"])
        vat = round(subtotal * VAT_RATE, 2)
        return subtotal, vat, subtotal + vat

    def show_wishlist_page(self):
        wrap = ctk.CTkFrame(self.page, fg_color=BG_COLOR)
        wrap.grid(row=0, column=0, columnspan=4, sticky="nsew", padx=16, pady=8)
        self.page.grid_rowconfigure(0, weight=1)
        self.page.grid_columnconfigure(0, weight=1)

        if not self.wishlist:
            ctk.CTkLabel(wrap, text="ยังไม่มีรายการที่ถูกใจ", text_color=SUBINK,
                         font=ctk.CTkFont(size=14, weight="bold")).pack(pady=24)
            ctk.CTkButton(wrap, text="เลือกดูสินค้า",
                          command=lambda: self.render(self.show_all, clear_stack=True), width=160
                          ).pack()
            self.notify("รายการถูกใจ")
            return

        wrap.grid_columnconfigure(0, weight=3)
        wrap.grid_columnconfigure(1, weight=2)
        wrap.grid_rowconfigure(0, weight=1)

        list_box = ctk.CTkScrollableFrame(wrap, fg_color="#ffffff", corner_radius=12)
        list_box.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        list_box.grid_columnconfigure(0, weight=1)

        def _sync_wish_list_height(_evt=None):
            try:
                avail = self.winfo_height() - (BAR_H + 140)
                list_box.configure(height=max(360, int(avail)))
            except Exception:
                pass
        self.bind("<Configure>", _sync_wish_list_height, add="+")
        self.after(120, _sync_wish_list_height)

        for pid in list(self.wishlist):
            p = self.db.get_product(pid)
            if not p:
                continue

            row = ctk.CTkFrame(list_box, fg_color="#f3f4f6", corner_radius=12)
            row.pack(fill="x", padx=12, pady=10)
            row.grid_columnconfigure(1, weight=1)

            img_box = ctk.CTkFrame(row, fg_color="#ffffff", corner_radius=8, width=140, height=140)
            img_box.grid(row=0, column=0, padx=12, pady=12)
            img_box.pack_propagate(False)

            if p.get("image") and os.path.exists(p["image"] or ""):
                im = Image.open(p["image"]).resize((140, 140), Image.LANCZOS)
                key = f"wish_img_{p['id']}"
                self._img_cache[key] = ImageTk.PhotoImage(im)
                ctk.CTkLabel(img_box, image=self._img_cache[key], text="").pack(expand=True)
            else:
                ctk.CTkLabel(img_box, text="(ไม่มีรูป)", text_color="#9ca3af").pack(expand=True)

            mid = ctk.CTkFrame(row, fg_color="transparent")
            mid.grid(row=0, column=1, sticky="nsew", pady=12)

            ctk.CTkLabel(mid, text=p["name"], text_color="#111827",
                         font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w")
            ctk.CTkLabel(mid, text=f"{p['brand']} / {p['model']}", text_color="#6b7280").pack(anchor="w")
            ctk.CTkLabel(mid, text=f"{fmt_money(float(p['price']))}", text_color="#111827",
                         font=ctk.CTkFont(size=13, weight="bold")).pack(anchor="w", pady=(4, 2))

            btns = ctk.CTkFrame(mid, fg_color="transparent")
            btns.pack(fill="x", pady=(6, 0))
            ctk.CTkButton(btns, text="เพิ่มลงตะกร้า",
                          command=lambda pid=pid: (self.add_to_cart(pid), self.notify("เพิ่มลงตะกร้าแล้ว", "#065f46")),
                          width=120).pack(side="left", padx=(0, 8))
            ctk.CTkButton(btns, text="รายละเอียด",
                          command=lambda pid=pid: self.navigate(self.open_detail_page, pid),
                          width=110).pack(side="left", padx=(0, 8))
            ctk.CTkButton(btns, text="ลบ",
                          command=lambda pid=pid: (self.wishlist.discard(pid), self.render(self.show_wishlist_page)),
                          width=80, fg_color="#111827", hover_color="#0b1220").pack(side="right")

        subtotal, vat, grand = self._wishlist_totals()

        summary = ctk.CTkFrame(wrap, fg_color="#111111", corner_radius=16)
        summary.grid(row=0, column=1, sticky="nsew")
        summary.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(summary, text="สรุปรายการถูกใจ", text_color="#ffffff",
                     font=ctk.CTkFont(size=18, weight="bold")).grid(row=0, column=0, sticky="w", padx=16, pady=(16, 8))

        def row_kv(i, k, v):
            r = ctk.CTkFrame(summary, fg_color="transparent")
            r.grid(row=i, column=0, sticky="ew", padx=16, pady=4)
            r.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(r, text=k, text_color="#d1d5db").grid(row=0, column=0, sticky="w")
            ctk.CTkLabel(r, text=v, text_color="#ffffff").grid(row=0, column=1, sticky="e")

        row_kv(1, "Subtotal (ประมาณการ)", fmt_money(subtotal))
        row_kv(2, "VAT 7%", fmt_money(vat))

        ctk.CTkFrame(summary, height=1, fg_color="#222222").grid(row=10, column=0, sticky="ew", padx=16, pady=(12, 4))

        total_row = ctk.CTkFrame(summary, fg_color="transparent")
        total_row.grid(row=11, column=0, sticky="ew", padx=16, pady=(4, 8))
        total_row.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(total_row, text="รวมสุทธิ", text_color="#ffffff",
                     font=ctk.CTkFont(size=16, weight="bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(total_row, text=f"{fmt_money(grand)}", text_color="#ffffff",
                     font=ctk.CTkFont(size=16, weight="bold")).grid(row=0, column=1, sticky="e")

        ctk.CTkButton(summary, text="เพิ่มทั้งหมดลงตะกร้า →", width=240, height=44,
                      fg_color="#000000", hover_color="#0a0a0a", text_color="#ffffff",
                      font=ctk.CTkFont(size=14, weight="bold"),
                      command=self._wish_add_all_to_cart
                      ).grid(row=12, column=0, pady=(8, 12), padx=16, sticky="ew")

        self.notify("รายการถูกใจ")
        self.wishlist_count.set(len(self.wishlist))

    def _wish_add_all_to_cart(self):
        for pid in list(self.wishlist):
            p = self.db.get_product(pid)
            if p and not p["out_of_stock"] and int(p["stock"])>0:
                self.cart[pid] = self.cart.get(pid, 0) + 1
        self.cart_count.set(sum(self.cart.values()))
        self.notify("เพิ่มรายการถูกใจทั้งหมดลงตะกร้าแล้ว", "#065f46")
        self.render(self.show_cart_page)

    # ================= CHECKOUT (QR preview + force slip upload) =================
    def show_checkout_page(self):
        subtotal, vat, grand = self._cart_totals()

        toolbar = ctk.CTkFrame(self.page, fg_color=BG_COLOR)
        toolbar.grid(row=0, column=0, columnspan=4, sticky="ew", padx=12, pady=(4,0))
        ctk.CTkButton(toolbar, text="← กลับไปหน้าร้าน", width=140,
                      command=lambda: self.render(self.show_all, clear_stack=True)).pack(side="left")
        total_label = ctk.CTkLabel(toolbar, text=f"รวมทั้งสิ้น: {fmt_money(grand)}",
                                   text_color=ACCENT, font=ctk.CTkFont(size=14, weight="bold"))
        total_label.pack(side="right")

        wrap = ctk.CTkFrame(self.page, fg_color=BG_COLOR)
        wrap.grid(row=1, column=0, columnspan=4, sticky="nsew", padx=12, pady=(6,8))
        wrap.grid_columnconfigure(0, weight=1)
        wrap.grid_columnconfigure(1, weight=1)

        left = ctk.CTkFrame(wrap, fg_color="#e5e7eb", corner_radius=12)
        right = ctk.CTkFrame(wrap, fg_color="#e5e7eb", corner_radius=12)
        left.grid(row=0, column=0, sticky="nsew", padx=(0,8))
        right.grid(row=0, column=1, sticky="nsew", padx=(8,0))

        ctk.CTkLabel(left, text="การรับสินค้าและจัดส่ง", text_color=INK,
                     font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=16, pady=(16,8))

        fulfillment = tk.StringVar(value="delivery")
        payment = tk.StringVar(value="cod")
        name_var = tk.StringVar(value=self.user.get("username",""))
        phone_var = tk.StringVar(value=self.user.get("phone",""))
        addr_var = tk.StringVar()
        note_var = tk.StringVar()

        box1 = ctk.CTkFrame(left, fg_color="#dddddd", corner_radius=8); box1.pack(fill="x", padx=16, pady=8)
        ctk.CTkLabel(box1, text="รับสินค้า", text_color=ACCENT, font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", pady=(6,2))
        def sync_pm():
            payment.set("cash" if fulfillment.get()=="pickup" else "cod")
            render_pm()
        ctk.CTkRadioButton(box1, text="มารับหน้าร้าน", variable=fulfillment, value="pickup", command=sync_pm).pack(anchor="w")
        ctk.CTkRadioButton(box1, text="จัดส่ง", variable=fulfillment, value="delivery", command=sync_pm).pack(anchor="w")

        addr_group = ctk.CTkFrame(left, fg_color="#dddddd", corner_radius=8); addr_group.pack(fill="x", padx=16, pady=8)
        def field(lbl, var):
            f=ctk.CTkFrame(addr_group, fg_color="transparent"); f.pack(fill="x", pady=4)
            ctk.CTkLabel(f,text=lbl).pack(anchor="w")
            ctk.CTkEntry(f,textvariable=var).pack(fill="x")
        field("ชื่อ-นามสกุล *", name_var); field("เบอร์โทร *", phone_var); field("ที่อยู่ (ถ้าจัดส่ง) *", addr_var); field("หมายเหตุ", note_var)

        ctk.CTkLabel(right, text="วิธีชำระเงิน", text_color=INK, font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=16, pady=(16,8))
        pm_wrap = ctk.CTkFrame(right, fg_color="#dddddd", corner_radius=8); pm_wrap.pack(fill="x", padx=16, pady=(0,8))

        # --- QR preview + อัปโหลดสลิป ---
        qr_area = ctk.CTkFrame(right, fg_color="#dddddd", corner_radius=8)
        qr_hint = ctk.CTkLabel(qr_area, text="")
        qr_preview = ctk.CTkLabel(qr_area, text="")
        qr_hint.pack(anchor="w", padx=12, pady=(10,0))
        qr_preview.pack(anchor="w", padx=12, pady=6)

        slip_area = ctk.CTkFrame(right, fg_color="#dddddd", corner_radius=8)
        slip_var = tk.StringVar(value="")
        slip_name = ctk.CTkLabel(slip_area, text="ยังไม่เลือกไฟล์")
        slip_preview = ctk.CTkLabel(slip_area, text="")
        def pick_slip():
            fp = filedialog.askopenfilename(
                title="เลือกสลิปโอนเงิน",
                filetypes=[("Images","*.png;*.jpg;*.jpeg;*.webp;*.bmp;*.gif")]
            )
            if not fp:
                return
            slip_var.set(fp)
            try:
                im = Image.open(fp).convert("RGB"); im.thumbnail((260,260), Image.LANCZOS)
                self._img_cache["slip_preview"] = ImageTk.PhotoImage(im)
                slip_preview.configure(image=self._img_cache["slip_preview"], text="")
                slip_name.configure(text=os.path.basename(fp))
            except Exception:
                slip_preview.configure(image=None, text="(แสดงรูปสลิปไม่สำเร็จ)")
        ctk.CTkButton(slip_area, text="อัปโหลดสลิป", command=pick_slip, width=140).pack(anchor="w", padx=12, pady=(12,4))
        slip_name.pack(anchor="w", padx=12)
        slip_preview.pack(anchor="w", padx=12, pady=(6,12))

        def render_pm():
            for w in pm_wrap.winfo_children(): w.destroy()
            methods = [("cash","เงินสด (รับหน้าร้าน)")] if fulfillment.get()=="pickup" else [("cod","เก็บเงินปลายทาง")]
            methods.append(("qr","QR โอนเงิน"))
            for key,label in methods:
                row = ctk.CTkFrame(pm_wrap, fg_color="transparent")
                row.pack(fill="x", pady=6, padx=12)
                ctk.CTkRadioButton(row, text=label, value=key, variable=payment, command=sync_qr).pack(side="left")
            sync_qr()

        def _load_qr_image():
            path = QR_IMAGE_PATH
            if path and os.path.exists(path):
                im = Image.open(path).convert("RGB"); im.thumbnail((240,240), Image.LANCZOS)
                return im
            im = Image.new("RGB", (240,240), "#FFFFFF")
            d = ImageDraw.Draw(im); d.rectangle([0,0,239,239], outline="#111827", width=4)
            for i in range(20, 200, 40):
                d.rectangle([i, i//2, i+22, i//2+22], fill="#111827")
            d.text((12,210), "QR CODE", fill="#111827")
            return im

        def sync_qr():
            try: qr_area.pack_forget()
            except: pass
            try: slip_area.pack_forget()
            except: pass
            if payment.get()=="qr":
                qr_hint.configure(text="สแกน QR เพื่อชำระเงิน (แก้ path ได้ที่ QR_IMAGE_PATH)")
                im = _load_qr_image()
                self._img_cache["qr"] = ImageTk.PhotoImage(im)
                qr_preview.configure(image=self._img_cache["qr"], text="")
                qr_area.pack(fill="x", padx=16, pady=(0,12))
                slip_area.pack(fill="x", padx=16, pady=(0,12))
            else:
                slip_var.set("")
                slip_preview.configure(image=None, text="")
                slip_name.configure(text="ยังไม่เลือกไฟล์")

        render_pm()

        ctk.CTkButton(self.page, text="ยืนยันคำสั่งซื้อ",
                      command=lambda: self._confirm_order(fulfillment.get(), payment.get(),
                                                          name_var.get(), phone_var.get(), addr_var.get(), note_var.get(),
                                                          total_label, slip_var.get())
                      ).grid(row=2, column=0, columnspan=4, pady=(6,8))
        self.notify("ชำระเงิน")

    def _confirm_order(self, fulfillment, payment, name, phone, addr, note, total_label, slip_path):
        if not self.cart:
            self.notify("ไม่มีสินค้าในตะกร้า", "#7c2d12"); return
        if fulfillment=="delivery" and (not name.strip() or not phone.strip() or not addr.strip()):
            self.notify("กรุณากรอก ชื่อ/โทร/ที่อยู่ ให้ครบ", "#7c2d12"); return
        if fulfillment=="pickup" and payment not in ("cash","qr"):
            self.notify("รับหน้าร้านเลือกได้เฉพาะ เงินสด หรือ QR", "#7c2d12"); return
        if fulfillment=="delivery" and payment not in ("cod","qr"):
            self.notify("จัดส่งเลือกได้เฉพาะ เก็บเงินปลายทาง หรือ QR", "#7c2d12"); return
        if payment=="qr" and not (slip_path and os.path.exists(slip_path)):
            self.notify("กรุณาอัปโหลดสลิปก่อนยืนยันคำสั่งซื้อ", "#7c2d12"); return

        items = []
        for pid, qty in list(self.cart.items()):
            p = self.db.get_product(pid)
            if not p:
                self.notify("พบสินค้าที่ไม่อยู่ในคลัง", "#7c2d12"); return
            if int(qty) > int(p["stock"]):
                self.notify(f"สต็อก {p['name']} ไม่พอ (คงเหลือ {p['stock']})", "#7c2d12"); return
            items.append({"product_id": pid, "name": p["name"], "price": float(p["price"]), "qty": int(qty)})

        order = self.db.create_order(
            self.user["id"], fulfillment, payment, items,
            slip_path if payment=="qr" else None,
            customer_name=name, phone=phone, address=addr, note=note
        )

        # สร้างใบเสร็จ PDF (ฟังก์ชันนี้จะเรียก self._open_file(pdf_path) อยู่แล้ว)
        self._generate_receipt_pdf_and_save(order["order_id"])

        # ❌ ไม่เปิดสลิปอีกต่อไป
        # if payment == "qr" and slip_path and os.path.exists(slip_path):
        #     self._open_file(slip_path)

        self.cart.clear(); self.cart_count.set(0)
        total_label.configure(text=f"รวมทั้งสิ้น: {fmt_money(0)}")
        self.render(self.show_order_detail, order["order_id"], clear_stack=True)
        self.notify(f"สั่งซื้อสำเร็จ • เลขที่ {order['order_code']} • ยอด {fmt_money(order['amount'])}", "#065f46")

    # --------- PDF RECEIPT ----------

    def _open_file(self, path: str):
        try:
            if not os.path.exists(path):
                messagebox.showerror("Open file", f"ไม่พบไฟล์:\n{path}")
                return
            os.startfile(path)  # Windows เท่านั้น
        except Exception as e:
            messagebox.showwarning("Open file", f"เปิดไฟล์ไม่สำเร็จ:\n{path}\n\n{e}")


    def _generate_receipt_pdf_and_save(self, order_id):
        od = self.db.get_order(order_id)
        if not od:
            messagebox.showerror("Receipt", "ไม่พบคำสั่งซื้อสำหรับทำใบเสร็จ"); return

        subtotal = sum(float(it["line_total"]) for it in od["items"])
        vat = round(subtotal * VAT_RATE, 2)
        grand = subtotal + vat

        receipts_dir = ensure_dir(os.path.join(os.path.dirname(DB_FILE), "receipts"))
        rcpt_code = "RCPT-" + short_id(8)
        pdf_path = os.path.join(receipts_dir, f"{rcpt_code}.pdf")

        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.pdfgen import canvas
            from reportlab.lib.units import mm
            from reportlab.lib.utils import ImageReader
        except Exception:
            messagebox.showwarning("Receipt PDF",
                                "ยังไม่ได้ติดตั้ง reportlab\nกรุณารัน: pip install reportlab")
            return

        c = canvas.Canvas(pdf_path, pagesize=A4)
        W, H = A4

        y = H - 30*mm
        c.setFont("Helvetica-Bold", 18)
        c.drawString(20*mm, y, "TIMELESS FOCUS")
        c.setFont("Helvetica", 11)
        y -= 6*mm
        c.drawString(20*mm, y, f"Receipt: {rcpt_code}")
        y -= 5*mm
        c.drawString(20*mm, y, f"Order: {od['order_code']}   Date: {od['created_at']}")

        y -= 10*mm
        c.setFont("Helvetica-Bold", 12)
        c.drawString(20*mm, y, "Customer")
        c.setFont("Helvetica", 11)
        y -= 5*mm
        c.drawString(20*mm, y, f"Name: {od.get('customer_name','-')}")
        y -= 5*mm
        c.drawString(20*mm, y, f"Phone: {od.get('phone','-')}")
        if od.get("address",""):
            y -= 5*mm
            c.drawString(20*mm, y, f"Address: {od.get('address','-')}")
        if od.get("note",""):
            y -= 5*mm
            c.drawString(20*mm, y, f"Note: {od.get('note','-')}")

        y -= 8*mm
        c.setFont("Helvetica-Bold", 12)
        c.drawString(20*mm, y, "Order Info")
        c.setFont("Helvetica", 11)
        y -= 5*mm
        c.drawString(20*mm, y, f"Fulfillment: {od.get('fulfillment','-')}")
        y -= 5*mm
        c.drawString(20*mm, y, f"Payment: {od.get('payment','-')}")

        y -= 10*mm
        c.setFont("Helvetica-Bold", 12)
        c.drawString(20*mm, y, "Items")
        y -= 6*mm
        c.setFont("Helvetica-Bold", 11)
        c.drawString(20*mm, y, "Product")
        c.drawRightString(140*mm, y, "Qty")
        c.drawRightString(170*mm, y, "Price")
        c.drawRightString(190*mm, y, "Total")
        c.line(20*mm, y-2, 190*mm, y-2)
        y -= 7*mm
        c.setFont("Helvetica", 11)

        for it in od["items"]:
            if y < 40*mm:
                c.showPage()
                y = H - 20*mm
                c.setFont("Helvetica-Bold", 11)
                c.drawString(20*mm, y, "Product")
                c.drawRightString(140*mm, y, "Qty")
                c.drawRightString(170*mm, y, "Price")
                c.drawRightString(190*mm, y, "Total")
                c.line(20*mm, y-2, 190*mm, y-2)
                y -= 7*mm
                c.setFont("Helvetica", 11)

            c.drawString(20*mm, y, str(it["name"]))
            c.drawRightString(140*mm, y, str(it["qty"]))
            c.drawRightString(170*mm, y, f"{float(it['price']):,.2f}")
            c.drawRightString(190*mm, y, f"{float(it['line_total']):,.2f}")
            y -= 6*mm

        y -= 4*mm
        c.line(120*mm, y, 190*mm, y)
        y -= 6*mm
        c.setFont("Helvetica-Bold", 11)
        c.drawRightString(170*mm, y, "Subtotal")
        c.setFont("Helvetica", 11)
        c.drawRightString(190*mm, y, f"{subtotal:,.2f}")
        y -= 6*mm
        c.setFont("Helvetica-Bold", 11)
        c.drawRightString(170*mm, y, "VAT 7%")
        c.setFont("Helvetica", 11)
        c.drawRightString(190*mm, y, f"{vat:,.2f}")
        y -= 6*mm
        c.setFont("Helvetica-Bold", 12)
        c.drawRightString(170*mm, y, "Grand Total")
        c.setFont("Helvetica-Bold", 12)
        c.drawRightString(190*mm, y, f"{grand:,.2f}")

        # แนบรูปสลิปในไฟล์ PDF ได้ตามเดิม (ถ้ามี) แต่ “ไม่เด้ง” แยกต่างหาก
        if od.get("payment") == "qr" and od.get("slip_image") and os.path.exists(od["slip_image"]):
            try:
                y -= 18*mm
                c.setFont("Helvetica-Bold", 12)
                c.drawString(20*mm, y, "Payment Slip")
                y -= 2*mm
                c.setFont("Helvetica", 11)
                c.drawString(20*mm, y, os.path.basename(od["slip_image"]))
                y -= 2*mm
                c.drawImage(ImageReader(od["slip_image"]), 20*mm, y-60*mm, width=60*mm, height=60*mm,
                            preserveAspectRatio=True, mask='auto')
            except Exception:
                pass

        c.showPage()
        c.save()

        # บันทึกลง DB
        from store_db import ensure_dir as _ensure
        _ensure(os.path.dirname(pdf_path))
        self.db.save_receipt_row(rcpt_code, od, subtotal, vat, grand, pdf_path)

        # แสดง path เผื่ออาจารย์อยากรู้ว่ามันวางไว้ไหน
        messagebox.showinfo("Receipt", f"บันทึกใบเสร็จแล้ว:\n{pdf_path}")

        # >>> เปิดไฟล์ใบเสร็จทันที (เด้งเฉพาะ PDF) <<<
        self._open_file(pdf_path)


    # =============== CONTACT (with Developer block) ===============
    def show_contact_page(self):
        admin = self.db.get_admin()

        body = ctk.CTkFrame(self.page); body.grid(row=0, column=0, columnspan=4, sticky="nsew", padx=12, pady=12)
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=1)

        left = ctk.CTkFrame(body, fg_color="#e5e7eb", corner_radius=12)
        left.grid(row=0, column=0, sticky="nsew", padx=(0,8))
        ctk.CTkLabel(left, text="ติดต่อเรา", font=ctk.CTkFont(size=18, weight="bold")).pack(anchor="w", padx=16, pady=(16,8))

        ctk.CTkLabel(left, text="ชื่อของคุณ").pack(anchor="w", padx=16)
        name_var = tk.StringVar(); ctk.CTkEntry(left, textvariable=name_var, width=360).pack(anchor="w", padx=16, pady=(0,8))

        ctk.CTkLabel(left, text="อีเมล").pack(anchor="w", padx=16)
        email_var = tk.StringVar(value=self.user.get("email","")); ctk.CTkEntry(left, textvariable=email_var, width=360).pack(anchor="w", padx=16, pady=(0,8))

        ctk.CTkLabel(left, text="ข้อความ").pack(anchor="w", padx=16)
        msg = ctk.CTkTextbox(left, width=520, height=160); msg.pack(anchor="w", padx=16, pady=(0,12))
        ctk.CTkButton(left, text="ส่งข้อความ",command=lambda: self._submit_contact(name_var, email_var, msg),width=120).pack(anchor="e", padx=16, pady=(0,16))

        right = ctk.CTkFrame(body, fg_color="#e5e7eb", corner_radius=12)
        right.grid(row=0, column=1, sticky="nsew", padx=(8,0))
        ctk.CTkLabel(right, text="ผู้พัฒนา", font=ctk.CTkFont(size=18, weight="bold")).pack(anchor="w", padx=16, pady=(16,8))

        avatar = None
        if admin and admin.get("profile_image") and os.path.exists(admin["profile_image"]):
            im = Image.open(admin["profile_image"]).convert("RGB"); im.thumbnail((260,260), Image.LANCZOS)
            self._img_cache["dev_avatar"] = ImageTk.PhotoImage(im)
            avatar = self._img_cache["dev_avatar"]

        avatar_box = ctk.CTkFrame(right, fg_color="#dddddd", corner_radius=12)
        avatar_box.pack(fill="x", padx=16, pady=(0,12))
        ctk.CTkLabel(avatar_box, image=avatar, text=("" if avatar else "(ยังไม่มีรูปผู้พัฒนา)"),
                     height=260).pack(padx=16, pady=16)

        info = ctk.CTkFrame(right, fg_color="#dddddd", corner_radius=12)
        info.pack(fill="x", padx=16, pady=(0,16))

        def crow(k, v):
            r = ctk.CTkFrame(info, fg_color="transparent"); r.pack(fill="x", padx=12, pady=6)
            ctk.CTkLabel(r, text=k, width=120, anchor="w").pack(side="left")
            ctk.CTkLabel(r, text=v or "-").pack(side="left")

        admin_name = admin["username"] if admin else "-"
        ctk.CTkLabel(info, text=f"ข้อมูลใช้งาน (Admin): {admin_name}", font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", padx=12, pady=(12,4))
        crow("LINE", admin.get("contact_line","") if admin else "-")
        crow("Facebook", admin.get("contact_fb","") if admin else "-")
        crow("Instagram", admin.get("contact_ig","") if admin else "-")

        self.notify("ติดต่อเรา")

    def _submit_contact(self, name_var, email_var, msg_widget):
        name = (name_var.get() or "").strip()
        email = (email_var.get() or "").strip()
        message = (msg_widget.get("1.0", "end") or "").strip()

        if not name:
            name = self.user.get("username", "").strip()

        if not message:
            self.notify("กรุณาพิมพ์ข้อความก่อนส่ง", "#7c2d12"); return
        if not email:
            self.notify("กรุณากรอกอีเมล", "#7c2d12"); return

        try:
            self.db.create_contact_message(self.user.get("id", 0), name, email, message)
            name_var.set("")
            msg_widget.delete("1.0", "end")
            self.notify("ส่งข้อความเรียบร้อย • แอดมินจะตรวจสอบให้เร็วที่สุด", "#065f46")
        except Exception as e:
            self.notify(f"ส่งข้อความไม่สำเร็จ: {e}", "#7c2d12")

    # =============== PROFILE (view/edit) ===============
    def show_user_page(self):
        if not hasattr(self, "_profile_editing"):
            self._profile_editing = False
            self._profile_email_original = self.user.get("email", "")
            self._profile_phone_original = self.user.get("phone", "")
            self._profile_new_avatar = None

        self._clear_page()
        self.page.grid_columnconfigure(0, weight=3)
        self.page.grid_columnconfigure(1, weight=2)

        left = ctk.CTkFrame(self.page, fg_color="#eef0f3", corner_radius=12)
        left.grid(row=0, column=0, sticky="nsew", padx=(12, 8), pady=12)
        left.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(left, text="โปรไฟล์ผู้ใช้",
                     font=ctk.CTkFont(size=16, weight="bold"),
                     text_color=INK).pack(anchor="w", padx=16, pady=(14, 8))

        info = ctk.CTkFrame(left, fg_color="#dddddd", corner_radius=10)
        info.pack(fill="x", padx=16, pady=(0, 12))

        row1 = ctk.CTkFrame(info, fg_color="transparent"); row1.pack(fill="x", padx=12, pady=6)
        ctk.CTkLabel(row1, text=f"ชื่อผู้ใช้ : {self.user.get('username','')}",
                     font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w")

        row2 = ctk.CTkFrame(info, fg_color="transparent"); row2.pack(fill="x", padx=12, pady=6)
        ctk.CTkLabel(row2, text="อีเมล", width=120, anchor="w").pack(side="left")
        self._profile_email_var = tk.StringVar(value=self.user.get("email",""))
        self._profile_email_ent = ctk.CTkEntry(row2, textvariable=self._profile_email_var)
        self._profile_email_ent.pack(side="left", fill="x", expand=True)

        row3 = ctk.CTkFrame(info, fg_color="transparent"); row3.pack(fill="x", padx=12, pady=6)
        ctk.CTkLabel(row3, text="เบอร์โทร", width=120, anchor="w").pack(side="left")
        self._profile_phone_var = tk.StringVar(value=self.user.get("phone",""))
        self._profile_phone_ent = ctk.CTkEntry(row3, textvariable=self._profile_phone_var)
        self._profile_phone_ent.pack(side="left", fill="x", expand=True)

        btn_bar = ctk.CTkFrame(left, fg_color="transparent"); btn_bar.pack(fill="x", padx=16, pady=(4, 10))
        self._btn_edit   = ctk.CTkButton(btn_bar, text="แก้ไขข้อมูล", width=120,
                                         command=lambda: self._toggle_profile_edit(True))
        self._btn_cancel = ctk.CTkButton(btn_bar, text="ยกเลิก", width=110,
                                         fg_color="#111827", hover_color="#0b1220",
                                         command=lambda: self._toggle_profile_edit(False))
        self._btn_save   = ctk.CTkButton(btn_bar, text="บันทึกข้อมูล", width=130,
                                         command=self._profile_save)
        self._btn_edit.pack(side="left")

        # ----- ปุ่มออกจากระบบมุมล่างซ้ายของหน้า -----
        self.page.grid_rowconfigure(0, weight=1)
        self.page.grid_rowconfigure(1, weight=0)

        bottom_bar = ctk.CTkFrame(self.page, fg_color=BG_COLOR)
        bottom_bar.grid(row=1, column=0, columnspan=2, sticky="w", padx=16, pady=(0, 14))

        ctk.CTkButton(
            bottom_bar, text="⎋ ออกจากระบบ", width=150,
            fg_color="#ef4444", hover_color="#dc2626", text_color="white",
            command=self._do_logout
        ).pack(side="left")

        avatar_box = ctk.CTkFrame(left, fg_color="#dddddd", corner_radius=10)
        avatar_box.pack(fill="x", padx=16, pady=(0, 14))
        ctk.CTkLabel(avatar_box, text="รูปโปรไฟล์ของฉัน",
                     font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", padx=12, pady=(10, 6))

        img_wrap = ctk.CTkFrame(avatar_box, fg_color="#eeeeee", corner_radius=12, height=260)
        img_wrap.pack(fill="x", padx=12, pady=(0, 10))
        img_wrap.pack_propagate(False)

        avatar_path = self.user.get("profile_image") or ""
        avatar_img = None
        if avatar_path and os.path.exists(avatar_path):
            im = Image.open(avatar_path).convert("RGB"); im.thumbnail((300,300), Image.LANCZOS)
            self._img_cache["prof_avatar"] = ImageTk.PhotoImage(im)
            avatar_img = self._img_cache["prof_avatar"]

        self._avatar_preview = ctk.CTkLabel(img_wrap, image=avatar_img,
                                            text=("" if avatar_img else "(ยังไม่มีรูปโปรไฟล์)"), height=240)
        self._avatar_preview.pack(pady=10)

        self._btn_pick_avatar = ctk.CTkButton(avatar_box, text="เปลี่ยนรูป", width=120,
                                              command=self._profile_pick_image)

        right = ctk.CTkFrame(self.page, fg_color="#eef0f3", corner_radius=12)
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 12), pady=12)
        right.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(right, text="ประวัติการสั่งซื้อ",
                     font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=16, pady=(14, 8))

        hist = ctk.CTkScrollableFrame(right, fg_color="#dddddd", corner_radius=10)
        hist.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        hist.grid_columnconfigure(0, weight=1)

        orders = self.db.list_orders_of_user(int(self.user.get("id",0)))

        if not orders:
            ctk.CTkLabel(hist, text="(ยังไม่มีคำสั่งซื้อ)",
                         text_color="#6b7280").pack(pady=12, padx=12, anchor="w")
        else:
            for od in orders:
                oid, code, created, fulfill, pay, amt, status = (
                    od["id"], od["order_code"], od["created_at"], od["fulfillment"],
                    od["payment"], od["amount"], od["status"]
                )
                card = ctk.CTkFrame(hist, fg_color="#ffffff", corner_radius=12)
                card.pack(fill="x", padx=10, pady=8)
                card.grid_columnconfigure(0, weight=1)

                title = f"{code} • {created or ''}"
                ctk.CTkLabel(card, text=title,
                             font=ctk.CTkFont(size=13, weight="bold")).grid(row=0, column=0, sticky="w", padx=12, pady=(10,2))
                meta  = f"วิธีรับสินค้า: {fulfill or '-'}  •  ชำระ: {pay or '-'}"
                ctk.CTkLabel(card, text=meta, text_color="#374151").grid(row=1, column=0, sticky="w", padx=12)
                ctk.CTkLabel(card, text=f"สถานะ: {status or '-'}  |  ยอดรวม: {fmt_money(float(amt or 0))}",
                             text_color="#111827").grid(row=2, column=0, sticky="w", padx=12, pady=(0,10))

                ctk.CTkButton(card, text="ดูรายละเอียด", width=120,
                              command=lambda _oid=oid: self.navigate(self.show_order_detail, _oid)
                              ).grid(row=0, column=1, rowspan=3, sticky="e", padx=12)

        self._toggle_profile_edit(False)
        self.notify("ข้อมูลผู้ใช้")

    def _toggle_profile_edit(self, editing: bool):
        self._profile_editing = bool(editing)
        state = "normal" if self._profile_editing else "disabled"
        try:
            self._profile_email_ent.configure(state=state)
            self._profile_phone_ent.configure(state=state)
        except Exception:
            pass
        for btn in (self._btn_edit, self._btn_cancel, self._btn_save, self._btn_pick_avatar):
            try: btn.pack_forget()
            except: pass
        if self._profile_editing:
            self._btn_cancel.pack(side="left")
            self._btn_save.pack(side="left", padx=(8,0))
            self._btn_pick_avatar.pack(pady=(0, 12))
        else:
            self._profile_email_var.set(self.user.get("email",""))
            self._profile_phone_var.set(self.user.get("phone",""))
            self._btn_edit.pack(side="left")

    def _profile_pick_image(self):
        if not self._profile_editing:
            return
        fp = filedialog.askopenfilename(
            title="เลือกไฟล์รูปโปรไฟล์",
            filetypes=[("Images","*.png;*.jpg;*.jpeg;*.webp;*.bmp;*.gif")]
        )
        if fp:
            try:
                im = Image.open(fp).convert("RGB"); im.thumbnail((300,300), Image.LANCZOS)
                self._img_cache["prof_avatar"] = ImageTk.PhotoImage(im)
                self._avatar_preview.configure(image=self._img_cache["prof_avatar"], text="")
                # บันทึกทันที
                self.db.set_user_avatar(int(self.user["id"]), fp)
                self.user["profile_image"] = fp
                self.notify("อัปเดตรูปโปรไฟล์แล้ว", "#065f46")
            except Exception:
                self.notify("ไม่สามารถโหลดรูปนี้ได้", "#7c2d12")

    def _profile_save(self):
        email = self._profile_email_var.get().strip()
        phone = self._profile_phone_var.get().strip()

        try:
            self.db.update_user_profile(int(self.user["id"]), email, phone, None)
            self.user["email"] = email
            self.user["phone"] = phone
            self.notify("บันทึกข้อมูลแล้ว", "#065f46")
        except Exception as e:
            self.notify(f"บันทึกไม่สำเร็จ: {e}", "#7c2d12")

        self._toggle_profile_edit(False)
        self.render(self.show_user_page, clear_stack=True)

    # =============== ORDER DETAIL ===============
    def show_order_detail(self, order_id):
        od = self.db.get_order(order_id)
        if not od:
            self.notify("ไม่พบคำสั่งซื้อ", "#7c2d12"); return

        c = ctk.CTkFrame(self.page, fg_color=BG_COLOR)
        c.grid(row=0, column=0, columnspan=4, sticky="nsew", padx=12, pady=12)
        c.grid_columnconfigure(0, weight=1)

        head = ctk.CTkFrame(c, fg_color="#e5e7eb", corner_radius=12)
        head.pack(fill="x", pady=(0,8))
        ctk.CTkLabel(head, text=f"รายละเอียดคำสั่งซื้อ • {od['order_code']}",
                     font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w", padx=16, pady=10)

        meta = f"วันที่: {od['created_at']}   |   รับสินค้า: {od['fulfillment']}   •   ชำระ: {od['payment']}   •   สถานะ: {od['status']}"
        ctk.CTkLabel(c, text=meta, text_color="#6b7280").pack(anchor="w", padx=16, pady=(0,8))
        buyer = f"ชื่อลูกค้า: {od.get('customer_name','-')}   •   โทร: {od.get('phone','-')}"
        ctk.CTkLabel(c, text=buyer, text_color="#6b7280").pack(anchor="w", padx=16, pady=(0,4))
        if od.get("address",""):
            ctk.CTkLabel(c, text=f"ที่อยู่: {od.get('address','-')}", text_color="#6b7280").pack(anchor="w", padx=16, pady=(0,4))
        if od.get("note",""):
            ctk.CTkLabel(c, text=f"หมายเหตุ: {od.get('note','-')}", text_color="#6b7280").pack(anchor="w", padx=16, pady=(0,4))

        ctk.CTkButton(c, text="← กลับไปหน้าร้าน", width=140,
                      command=lambda: self.render(self.show_all, clear_stack=True)).pack(anchor="e", padx=16, pady=(0,8))

        box = ctk.CTkScrollableFrame(c, fg_color="#ffffff", corner_radius=12, height=320)
        box.pack(fill="both", expand=True)

        header = ctk.CTkFrame(box, fg_color="#f3f4f6", corner_radius=8)
        header.pack(fill="x", padx=12, pady=(12,4))
        for i,w in enumerate([80, 360, 80, 120, 120]):
            header.grid_columnconfigure(i, weight=0 if i in (0,2) else 1)
        ctk.CTkLabel(header, text="รูป", width=80).grid(row=0, column=0, padx=8, pady=8)
        ctk.CTkLabel(header, text="สินค้า").grid(row=0, column=1, sticky="w", padx=8)
        ctk.CTkLabel(header, text="จำนวน", width=80).grid(row=0, column=2)
        ctk.CTkLabel(header, text="ราคาต่อชิ้น").grid(row=0, column=3, sticky="e", padx=8)
        ctk.CTkLabel(header, text="รวมย่อย").grid(row=0, column=4, sticky="e", padx=8)

        subtotal = 0.0
        for it in od["items"]:
            p = self.db.get_product(it["product_id"])
            subtotal += float(it["line_total"])
            row = ctk.CTkFrame(box, fg_color="#ffffff", corner_radius=8)
            row.pack(fill="x", padx=12, pady=4)
            row.grid_columnconfigure(1, weight=1)

            ph = None
            if p and p.get("image") and os.path.exists(p["image"]):
                im = Image.open(p["image"]).resize((72,72), Image.LANCZOS)
                key = f"od_{p['id']}"; self._img_cache[key] = ImageTk.PhotoImage(im); ph = self._img_cache[key]
            ctk.CTkLabel(row, image=ph, text="(ไม่มีรูป)" if ph is None else "").grid(row=0, column=0, padx=8, pady=6)
            ctk.CTkLabel(row, text=it["name"]).grid(row=0, column=1, sticky="w")
            ctk.CTkLabel(row, text=str(it["qty"])).grid(row=0, column=2)
            ctk.CTkLabel(row, text=fmt_money(it["price"])).grid(row=0, column=3, sticky="e", padx=8)
            ctk.CTkLabel(row, text=fmt_money(it["line_total"])).grid(row=0, column=4, sticky="e", padx=8)

        vat = round(subtotal * VAT_RATE, 2)
        grand = subtotal + vat

        footer = ctk.CTkFrame(c, fg_color="transparent"); footer.pack(fill="x", pady=8)
        footer.grid_columnconfigure(0, weight=1)
        def fr(label, val):
            r = ctk.CTkFrame(footer, fg_color="transparent"); r.pack(anchor="e")
            ctk.CTkLabel(r, text=label, width=160, anchor="e").pack(side="left")
            ctk.CTkLabel(r, text=fmt_money(val), width=140, anchor="e",
                         font=ctk.CTkFont(size=13, weight="bold")).pack(side="left", padx=(8,0))
        fr("ราคาสินค้ารวม", subtotal)
        fr("VAT 7%", vat)
        fr("รวมสุทธิ", grand)

        if od.get("payment") == "qr" and od.get("slip_image") and os.path.exists(od["slip_image"]):
            slip_block = ctk.CTkFrame(c, fg_color="#e5e7eb", corner_radius=12)
            slip_block.pack(fill="x", pady=(4,8))
            ctk.CTkLabel(slip_block, text="สลิปโอนเงิน", font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w", padx=16, pady=(10,4))
            try:
                im = Image.open(od["slip_image"]).convert("RGB"); im.thumbnail((300,300), Image.LANCZOS)
                self._img_cache["od_slip"] = ImageTk.PhotoImage(im)
                ctk.CTkLabel(slip_block, image=self._img_cache["od_slip"], text="").pack(anchor="w", padx=16, pady=(0,12))
            except Exception:
                ctk.CTkLabel(slip_block, text="(ไม่สามารถแสดงรูปสลิปได้)").pack(anchor="w", padx=16, pady=(0,12))

        btns = ctk.CTkFrame(c, fg_color="transparent"); btns.pack(fill="x", pady=(4,0))
        ctk.CTkButton(btns, text="สร้าง/บันทึกใบเสร็จ (PDF) อีกครั้ง",
                      command=lambda oid=order_id: self._generate_receipt_pdf_and_save(oid), width=220).pack(side="left", padx=12)

        self.notify("รายละเอียดคำสั่งซื้อ")

    # ---------------- Wishlist / Cart helpers ----------------
    def toggle_wishlist(self, pid):
        if pid in self.wishlist:
            self.wishlist.remove(pid)
            self.notify("นำออกจากถูกใจ", "#0f172a")
        else:
            self.wishlist.add(pid)
            self.notify("เพิ่มในรายการถูกใจแล้ว", "#065f46")
        self.wishlist_count.set(len(self.wishlist))

    def add_to_cart(self, pid, qty=1):
        p = self.db.get_product(pid)
        if not p: return
        if int(p["stock"])<=0 or p["out_of_stock"]:
            self.notify("สินค้าหมดแล้ว", "#7c2d12"); return
        self.cart[pid] = self.cart.get(pid, 0) + qty
        self.cart_count.set(sum(self.cart.values()))
        self.notify(f'เพิ่มลงตะกร้า: {p["name"]}', "#065f46")

# ---- Standalone test (optional) ----
if __name__ == "__main__":
    ctk.set_appearance_mode("light"); ctk.set_default_color_theme("blue")
    root = ctk.CTk()
    root.title(APP_TITLE); 
    try: root.state("zoomed")
    except: root.geometry(f"{BASE_W}x{BASE_H}")
    # ทดสอบด้วย user เดโฟลต์ (แก้ให้ตรงอีเมลใน DB ของคุณ)
    db = DB(DB_FILE)
    u = db.get_user_by_email("focus001@gmail.com") or db.get_user_by_username("focus001")
    if not u:
        messagebox.showerror("Test", "ไม่พบผู้ใช้ทดสอบใน DB")
    else:
        CustomerFrame(root, user=u)
        root.mainloop()
