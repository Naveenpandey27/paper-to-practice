import random
import sqlite3

rng = random.Random(42)
db = sqlite3.connect("/workspace/shop.db")
c = db.cursor()
c.executescript("""
CREATE TABLE customers(id INTEGER PRIMARY KEY, name TEXT, country TEXT, signup_date TEXT);
CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT, category TEXT, price REAL);
CREATE TABLE orders(id INTEGER PRIMARY KEY, customer_id INTEGER, order_date TEXT, status TEXT);
CREATE TABLE order_items(order_id INTEGER, product_id INTEGER, quantity INTEGER, discount REAL);
""")
countries = ["DE", "FR", "IN", "US", "BR", "JP", "KE"]
cats = ["books", "garden", "kitchen", "toys", "tools", "audio"]
for i in range(1, 3001):
    c.execute("INSERT INTO customers VALUES (?,?,?,?)", (i, f"cust{i}", rng.choice(countries),
              f"2025-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}"))
for i in range(1, 401):
    c.execute("INSERT INTO products VALUES (?,?,?,?)", (i, f"prod{i}", rng.choice(cats), round(rng.uniform(2, 400), 2)))
oid = 0
for _ in range(20000):
    oid += 1
    c.execute("INSERT INTO orders VALUES (?,?,?,?)", (oid, rng.randint(1, 3000),
              f"2026-{rng.randint(1, 11):02d}-{rng.randint(1, 28):02d}", rng.choices(["paid", "refunded", "pending"], [85, 8, 7])[0]))
    for _ in range(rng.randint(1, 4)):
        c.execute("INSERT INTO order_items VALUES (?,?,?,?)", (oid, rng.randint(1, 400), rng.randint(1, 5),
                  rng.choice([0, 0, 0, 0.1, 0.2])))
db.commit()
