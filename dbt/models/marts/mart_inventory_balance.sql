select
    product_id,
    batch_id,
    product_category,
    warehouse_id,
    best_before_date,
    sum(quantity_eaches) as on_hand_eaches,
    sum(reserved_delta_eaches) as reserved_eaches,
    sum(quantity_eaches) - sum(reserved_delta_eaches) as balance_eaches,
    min(event_at) as first_movement_at,
    max(event_at) as latest_movement_at,
    count(*) as movement_count
from {{ ref('int_inventory_ledger') }}
group by 1, 2, 3, 4, 5

