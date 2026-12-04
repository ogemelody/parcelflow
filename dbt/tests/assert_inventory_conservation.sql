with ledger as (
    select
        product_id,
        batch_id,
        warehouse_id,
        sum(quantity_eaches) as ledger_on_hand,
        sum(reserved_delta_eaches) as ledger_reserved,
        sum(quantity_eaches) - sum(reserved_delta_eaches) as ledger_available
    from {{ ref('mart_inventory_ledger') }}
    group by 1, 2, 3
)
select
    l.product_id,
    l.batch_id,
    l.warehouse_id,
    l.ledger_on_hand,
    l.ledger_reserved,
    l.ledger_available,
    b.on_hand_eaches,
    b.reserved_eaches,
    b.balance_eaches
from ledger l
full outer join {{ ref('mart_inventory_balance') }} b
    using (product_id, batch_id, warehouse_id)
where coalesce(l.ledger_on_hand, 0) <> coalesce(b.on_hand_eaches, 0)
   or coalesce(l.ledger_reserved, 0) <> coalesce(b.reserved_eaches, 0)
   or coalesce(l.ledger_available, 0) <> coalesce(b.balance_eaches, 0)

