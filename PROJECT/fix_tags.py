import sqlite3, os

# ===== Path to your database =====
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE  = os.path.join(BASE_DIR, "watch_store.db")

# ===== Connect and fix tags =====
con = sqlite3.connect(DB_FILE)
cur = con.cursor()

sql_script = """
UPDATE products SET tag = TRIM(tag);

UPDATE products SET tag = 'NEW ARRIVALS'
WHERE UPPER(tag) IN ('NEW','NEW_ARRIVALS','NEWARRIVALS','NEW ARRIVAL');

UPDATE products SET tag = 'BEST SELLERS'
WHERE UPPER(tag) IN ('BEST','BEST_SELLERS','BESTSELLERS','BEST SELLER');

UPDATE products SET tag = 'ALL'
WHERE tag IS NULL OR TRIM(tag)='';
"""

cur.executescript(sql_script)
con.commit()
con.close()

print("✅ อัปเดตแท็กสินค้าเรียบร้อยแล้ว!")
