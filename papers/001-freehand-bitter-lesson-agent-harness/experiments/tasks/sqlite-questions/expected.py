import sqlite3

REV = "oi.quantity * p.price * (1 - oi.discount)"


def expected(path="/workspace/shop.db"):
    c = sqlite3.connect(path).cursor()
    base = "FROM orders o JOIN order_items oi ON oi.order_id = o.id JOIN products p ON p.id = oi.product_id"
    top_country = c.execute(f"SELECT cu.country, SUM({REV}) s {base} JOIN customers cu ON cu.id = o.customer_id "
                            "WHERE o.status='paid' GROUP BY cu.country ORDER BY s DESC LIMIT 1").fetchone()[0]
    top_cat = c.execute(f"SELECT p.category, SUM({REV}) s {base} WHERE o.status='paid' "
                        "AND o.order_date BETWEEN '2026-07-01' AND '2026-09-30' GROUP BY p.category ORDER BY s DESC LIMIT 1").fetchone()[0]
    repeat = c.execute("SELECT COUNT(*) FROM (SELECT customer_id FROM orders WHERE status='paid' "
                       "GROUP BY customer_id HAVING COUNT(*) >= 10)").fetchone()[0]
    avg = c.execute(f"SELECT AVG(t) FROM (SELECT SUM({REV}) t {base} WHERE o.status='paid' GROUP BY o.id)").fetchone()[0]
    return {"top_country": top_country, "top_category_q3": top_cat, "repeat_customers": repeat,
            "avg_paid_order_value": round(avg, 2)}
