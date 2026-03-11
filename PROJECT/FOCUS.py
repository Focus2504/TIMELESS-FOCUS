import tkinter as tk
from tkinter import messagebox
from datetime import datetime
from zoneinfo import ZoneInfo

# ฟังก์ชันกดปุ่ม LOGIN
def login():
    username = entry_user.get()
    password = entry_pass.get()
    messagebox.showinfo("Login Info", f"Username: {username}\nPassword: {password}")

# ฟังก์ชันกดปุ่ม REGISTER
def register():
    messagebox.showinfo("Register", "ไปหน้าสมัครสมาชิก")

# ฟังก์ชันกดปุ่ม RESET PASSWORD
def reset_password():
    messagebox.showinfo("Reset", "รีเซ็ตรหัสผ่าน")

# ฟังก์ชันอัปเดตเวลาไทย
def update_time():
    tz = ZoneInfo("Asia/Bangkok")
    now = datetime.now(tz)
    label_time.config(text=now.strftime("%d/%m/%y %H:%M:%S"))
    root.after(1000, update_time)

# GUI
root = tk.Tk()
root.title("Timeless Focus")
root.geometry("1920x1080")   # ปรับตามขนาดรูปภาพของคุณ

# ---- ตั้งขนาดหน้าต่างที่ต้องการให้ภาพพอดี ----
TARGET_W, TARGET_H = 1920, 1080
root.geometry(f"{TARGET_W}x{TARGET_H}")

# ---- โหลดภาพ (ต้องเป็น .png หรือ .gif) ----
bg_photo = tk.PhotoImage(file=r"c:\Users\fokas\OneDrive\Desktop\python\FOCUS Watch 3.png")

# ---- คำนวณอัตราย่อแบบจำนวนเต็มให้พอดีกรอบ ----
w, h = bg_photo.width(), bg_photo.height()
fx = (w + TARGET_W - 1) // TARGET_W   # ปัดขึ้น
fy = (h + TARGET_H - 1) // TARGET_H
factor = max(fx, fy, 1)

# ถ้ารูปใหญ่กว่า ก็ย่อลง
if factor > 1:
    bg_photo = bg_photo.subsample(factor, factor)

# วางภาพ (ไม่ต้อง relwidth/relheight เพราะรูปถูกย่อให้พอดีแล้ว)
bg_label = tk.Label(root, image=bg_photo)
bg_label.image = bg_photo
bg_label.place(x=0, y=0)
# ดึงขนาดของรูปจริง
w = bg_photo.width()
h = bg_photo.height()

# ตั้งขนาดหน้าต่างตามรูป
root.geometry(f"{w}x{h}")

# USERNAME Label
tk.Label(root, text="USERNAME", fg="white", bg="black", font=("Arial", 12, "bold")).place(x=200, y=250)

# USERNAME Entry
entry_user = tk.Entry(root, width=30, font=("Arial", 12))
entry_user.place(x=200, y=280)

# PASSWORD Label
tk.Label(root, text="PASSWORD", fg="white", bg="black", font=("Arial", 12, "bold")).place(x=200, y=340)

# PASSWORD Entry
entry_pass = tk.Entry(root, width=30, show="*", font=("Arial", 12))
entry_pass.place(x=200, y=370)

# ปุ่ม LOGIN
tk.Button(root, text="LOGIN", command=login, font=("Arial", 12, "bold")).place(x=200, y=420)

# ปุ่ม REGISTER
tk.Button(root, text="REGISTER", command=register, font=("Arial", 10)).place(x=280, y=420)

# ปุ่ม RESET PASSWORD
tk.Button(root, text="RESET PASSWORD", command=reset_password, font=("Arial", 10)).place(x=380, y=420)

# แสดงเวลาไทย
label_time = tk.Label(root, text="", fg="yellow", bg="black", font=("Arial", 12, "bold"))
label_time.place(x=1100, y=700)  # เอาไว้ขวาล่าง

root.mainloop()