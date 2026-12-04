select
    product_id,
    warehouse_id,
    'EACH' as unit_of_measure,
    sum(balance_eaches) as available_units,
    min(best_before_date) as earliest_best_before_date
from {{ ref('mart_fefo_inventory') }}
where is_allocation_eligible
group by 1, 2, 3
