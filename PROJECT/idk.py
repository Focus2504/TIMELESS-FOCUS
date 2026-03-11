import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk

# ----------------- CONFIG -----------------
IMG_PATH = r"c:\Users\fokas\OneDrive\Desktop\python\login.png"
BASE_W, BASE_H = 1366, 768

# สี/ฟอนต์
CLR_PANEL = "#EDF0F3"
CLR_TEXT  = "#111111"
CLR_ACCENT= "#2D2F36"
CLR_ENTRY = "#FFFFFF"
FNT_TITLE = ("Segoe UI", 16, "bold")
FNT_LBL   = ("Segoe UI", 12, "bold")
FNT_TXT   = ("Segoe UI", 12)
FNT_BTN   = ("Segoe UI", 11, "bold")

# ขยับ “ทั้งกรอบ” ลงมาเท่าไหร่ (px อ้างอิงจาก BASE_H)
PANEL_SHIFT_DOWN = 150

# ----------------- ACTIONS -----------------
def login():
    messagebox.showinfo("Login Info",
                        f"Username: {entry_user.get().strip()}\nPassword: {entry_pass.get().strip()}")

def register():
    messagebox.showinfo("Register", "ไปหน้าสมัครสมาชิก")

def reset_password():
    messagebox.showinfo("Reset", "รีเซ็ตรหัสผ่าน")

# ----------------- APP -----------------
root = tk.Tk()
root.title("Timeless Focus")
root.geometry(f"{BASE_W}x{BASE_H}")

# พื้นหลัง
bg_img = Image.open(IMG_PATH)
bg_label = tk.Label(root)
bg_label.place(x=0, y=0, relwidth=1, relheight=1)
def render_background(w, h):
    photo = ImageTk.PhotoImage(bg_img.resize((w, h), Image.LANCZOS))
    bg_label.config(image=photo); bg_label.image = photo

# ---------- กรอบฟอร์ม ----------
panel = tk.Frame(root, bg=CLR_PANEL, highlightthickness=0)

# วิดเจ็ตภายใน (สร้างครั้งเดียว)
title_lbl = tk.Label(panel, text="Sign in", font=FNT_TITLE, fg=CLR_ACCENT, bg=CLR_PANEL)

u_lbl = tk.Label(panel, text="USERNAME", font=FNT_LBL, fg=CLR_TEXT, bg=CLR_PANEL)
entry_user = tk.Entry(panel, font=FNT_TXT, bg=CLR_ENTRY, relief="flat",
                      highlightthickness=1, highlightbackground="#CDD3D8", insertbackground=CLR_TEXT)

p_lbl = tk.Label(panel, text="PASSWORD", font=FNT_LBL, fg=CLR_TEXT, bg=CLR_PANEL)
entry_pass = tk.Entry(panel, font=FNT_TXT, bg=CLR_ENTRY, relief="flat",
                      highlightthickness=1, highlightbackground="#CDD3D8", show="*", insertbackground=CLR_TEXT)

btn_login = tk.Button(panel, text="LOGIN", command=login, font=FNT_BTN,
                      fg="white", bg=CLR_ACCENT, activebackground="#1F2126", relief="flat")
btn_reg   = tk.Button(panel, text="REGISTER", command=register, font=("Segoe UI", 10, "bold"),
                      fg=CLR_ACCENT, bg=CLR_PANEL, activebackground=CLR_PANEL, relief="flat", cursor="hand2")
btn_reset = tk.Button(panel, text="RESET PASSWORD", command=reset_password, font=("Segoe UI", 10, "bold"),
                      fg=CLR_ACCENT, bg=CLR_PANEL, activebackground=CLR_PANEL, relief="flat", cursor="hand2")

# ใช้ grid ภายใน panel เพื่อจัดระยะ “ไม่ทับกัน”
def build_form_layout(sx, sy):
    panel.grid_columnconfigure(0, weight=1)
    panel.grid_columnconfigure(1, weight=1)

    PAD_X   = int(28 * sx)   # margin ซ้าย/ขวาของ panel
    TOP_PAD = int(10 * sy)   # margin บนของ panel
    GAP_LBL_TO_ENTRY = int(10 * sy)   # ช่องว่างระหว่าง label -> entry (กันทับ)
    GAP_FIELDS       = int(26 * sy)   # ช่องว่างระหว่างกลุ่ม USER กับ PASS
    ENTRY_IPADY      = int(10 * sy)   # ความสูงภายในของ entry
    BTN_IPADY        = int(10 * sy)
    GAP_ABOVE_BTN    = int(22 * sy)   # ช่องว่างก่อนปุ่ม LOGIN
    LINKS_GAP        = int(10 * sy)   # ระยะระหว่างปุ่ม LOGIN กับแถวลิงก์

    # ล้างการวางเดิม (กันซ้ำเมื่อ resize)
    for w in panel.grid_slaves():
        w.grid_forget()

    # Title
    title_lbl.grid(row=0, column=0, columnspan=2, sticky="w",
                   padx=PAD_X, pady=(TOP_PAD, int(16*sy)))

    # USERNAME
    u_lbl.grid(row=1, column=0, columnspan=2, sticky="w",
               padx=PAD_X, pady=(0, GAP_LBL_TO_ENTRY))
    entry_user.grid(row=2, column=0, columnspan=2, sticky="ew",
                    padx=PAD_X, ipady=ENTRY_IPADY)

    # ช่องว่างระหว่างฟิลด์
    tk.Frame(panel, bg=CLR_PANEL, height=GAP_FIELDS).grid(row=3, column=0, columnspan=2)

    # PASSWORD
    p_lbl.grid(row=4, column=0, columnspan=2, sticky="w",
               padx=PAD_X, pady=(0, GAP_LBL_TO_ENTRY))
    entry_pass.grid(row=5, column=0, columnspan=2, sticky="ew",
                    padx=PAD_X, ipady=ENTRY_IPADY)

    # ช่องว่างเหนือปุ่ม
    tk.Frame(panel, bg=CLR_PANEL, height=GAP_ABOVE_BTN).grid(row=6, column=0, columnspan=2)

    # LOGIN
    btn_login.grid(row=7, column=0, columnspan=2, sticky="ew",
                   padx=PAD_X, ipady=BTN_IPADY)

    # ลิงก์ด้านล่าง
    # เว้นช่องว่างเล็กน้อย
    tk.Frame(panel, bg=CLR_PANEL, height=LINKS_GAP).grid(row=8, column=0, columnspan=2)

    btn_reg.grid(row=9, column=0, sticky="w", padx=PAD_X, pady=(0, int(10*sy)))
    btn_reset.grid(row=9, column=1, sticky="e", padx=PAD_X, pady=(0, int(10*sy)))

def clamp(v, lo, hi): return max(lo, min(hi, v))

def layout(w, h):
    render_background(w, h)
    sx, sy = w/BASE_W, h/BASE_H

    # ตำแหน่ง/ขนาด “ทั้งกรอบ” (เลื่อนลงทั้งก้อน)
    base_x, base_y = 185, 200 + PANEL_SHIFT_DOWN
    base_w, base_h = 520, 420

    pw = clamp(int(base_w*sx), 380, int(600*sx))
    ph = clamp(int(base_h*sy), 340, int(620*sy))
    px = clamp(int(base_x*sx), 120, int(460*sx))
    py = clamp(int(base_y*sy), 0,   h - ph - 10)

    panel.place(x=px, y=py, width=pw, height=ph)

    # วางเนื้อหาแบบ grid ภายใน (เวอร์ชันที่ “ไม่ทับกัน”)
    build_form_layout(sx, sy)

def on_resize(e):
    if e.widget is root:
        layout(root.winfo_width(), root.winfo_height())

layout(BASE_W, BASE_H)
root.bind("<Configure>", on_resize)
root.mainloop()
