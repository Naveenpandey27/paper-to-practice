`/workspace/sales.csv` holds one row per order. Revenue for a row is `quantity * unit_price`.
Only rows with `status == "completed"` count. Region names should be treated case-insensitively
(report them in lower case).

Write `/workspace/report.json` with exactly these keys:

- `revenue_by_region`: object mapping region -> total revenue, rounded to 2 decimals
- `top_products`: list of the 3 product ids with the highest total revenue, highest first
- `monthly_revenue`: object mapping `"2026-01"` ... `"2026-12"` -> total revenue, rounded to 2 decimals
- `completed_orders`: number of completed orders
