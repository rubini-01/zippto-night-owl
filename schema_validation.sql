CREATE DATABASE Zippto;

USE Zippto;


SELECT TOP 10 *
FROM dbo.cleaned_orders;


EXEC sp_help 'dbo.cleaned_orders';

--Primary Key Validation---
SELECT
    TABLE_NAME,
    COLUMN_NAME,
    DATA_TYPE,
    IS_NULLABLE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = 'dbo'
ORDER BY TABLE_NAME, ORDINAL_POSITION;


SELECT
    order_id,
    COUNT(*) AS duplicate_count
FROM dbo.cleaned_orders
GROUP BY order_id
HAVING COUNT(*) > 1;


SELECT
    store_id,
    COUNT(*) AS duplicate_count
FROM dbo.stores
GROUP BY store_id
HAVING COUNT(*) > 1;


SELECT
    store_id,
    order_date,
    COUNT(*) AS duplicate_count
FROM dbo.store_nights
GROUP BY store_id, order_date
HAVING COUNT(*) > 1;

----Foreign key validation---
SELECT o.store_id
FROM dbo.cleaned_orders AS o
LEFT JOIN dbo.stores AS s
    ON o.store_id = s.store_id
WHERE s.store_id IS NULL;


---Join Query---
SELECT TOP 10
    o.order_id,
    o.store_id,
    s.city,
    s.night_enabled,
    o.gmv
FROM dbo.cleaned_orders AS o
INNER JOIN dbo.stores AS s
    ON o.store_id = s.store_id;