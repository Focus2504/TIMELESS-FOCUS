# db.py
import sqlite3

def get_db(db_path: str):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    # เปิด foreign_keys เผื่อคุณใช้ FK อยู่
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
    except:
        pass
    return conn

def ensure_minimal_users(conn):
    """
    สร้างตาราง users ถ้ายังไม่มี + ใส่ตัวอย่าง admin/customer (ครั้งแรกเท่านั้น)
    จะไม่ทับข้อมูลเดิมถ้าคุณมีอยู่แล้ว
    """
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users(
            id TEXT PRIMARY KEY,
            username TEXT UNIQUE,
            password TEXT,
            role TEXT
        )
    """)
    # มีผู้ใช้แล้ว? ข้าม
    cur = conn.execute("SELECT COUNT(*) AS c FROM users")
    if cur.fetchone()["c"] > 0:
        return
    # demo สมมติ: admin/admin123 , user/user123
    conn.execute("INSERT OR IGNORE INTO users(id, username, password, role) VALUES(?,?,?,?)",
                 ("admin-1", "admin", "admin123", "admin"))
    conn.execute("INSERT OR IGNORE INTO users(id, username, password, role) VALUES(?,?,?,?)",
                 ("user-1", "user", "user123", "customer"))
    conn.commit()

def find_user(conn, username: str, password: str):
    cur = conn.execute(
        "SELECT * FROM users WHERE username=? AND password=? LIMIT 1",
        (username, password)
    )
    row = cur.fetchone()
    return dict(row) if row else None
