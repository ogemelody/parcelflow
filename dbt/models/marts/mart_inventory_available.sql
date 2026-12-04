select
    product_id,
    warehouse_id,
    unit_of_measure,
    sum(quantity_received) as available_units,
    min(best_before_date) as earliest_best_before_date
from {{ ref('stg_warehouse_receipts') }}
group by 1, 2, 3

