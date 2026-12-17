WITH costs AS (
    SELECT sale_id, SUM(quantity * unit_cost) AS cogs
    FROM sale_allocations GROUP BY sale_id
), fees AS (
    SELECT sale_id,
        SUM(CASE WHEN category='commission' THEN amount ELSE 0 END) AS commission,
        SUM(CASE WHEN category='logistics' THEN amount ELSE 0 END) AS logistics,
        SUM(CASE WHEN category='advertising' THEN amount ELSE 0 END) AS advertising
    FROM expenses GROUP BY sale_id
)
SELECT s.id, s.date, l.product_id, l.marketplace, s.quantity, s.unit_price,
       c.cogs, f.commission, f.logistics, f.advertising
FROM sales s
JOIN marketplace_listings l ON l.id=s.listing_id
JOIN costs c ON c.sale_id=s.id
JOIN fees f ON f.sale_id=s.id
WHERE s.date BETWEEN :start AND :finish
ORDER BY s.date, s.id
