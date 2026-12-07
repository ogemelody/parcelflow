select
    product_id,
    batch_id,
    warehouse_id,
    best_before_date,
    cast(balance_eaches as integer) as available_eaches,
    cast(fefo_priority as integer) as fefo_priority
from {{ ref('mart_fefo_inventory') }}
where is_allocation_eligible
  and balance_eaches > 0
