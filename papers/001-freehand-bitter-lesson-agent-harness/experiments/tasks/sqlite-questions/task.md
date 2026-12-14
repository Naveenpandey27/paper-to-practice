`/workspace/shop.db` is a SQLite database (tables: customers, products, orders, order_items).
Line revenue is `quantity * price * (1 - discount)`. Only orders with `status = 'paid'` count as sales.

Write `/workspace/answer.json` with:
- `top_country`: the customer country with the highest total sales revenue
- `top_category_q3`: the product category with the highest sales revenue for orders dated in July-September 2026
- `repeat_customers`: number of customers with at least 10 paid orders
- `avg_paid_order_value`: average revenue per paid order, rounded to 2 decimals
