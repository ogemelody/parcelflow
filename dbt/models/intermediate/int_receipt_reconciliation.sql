with expected as (
    select provider_id, delivery_id, product_id, sum(expected_quantity) as expected_units
    from {{ ref('stg_expected_receipts') }}
    group by 1, 2, 3
),
accepted as (
    select provider_id, delivery_id, product_id, sum(quantity_received) as accepted_units
    from {{ ref('stg_warehouse_receipts') }}
    group by 1, 2, 3
),
quarantined as (
    select provider_id, delivery_id, product_id, sum(quantity_received) as quarantined_units
    from {{ ref('stg_receipt_quarantine_current') }}
    group by 1, 2, 3
)
select
    e.provider_id,
    e.delivery_id,
    e.product_id,
    e.expected_units,
    coalesce(a.accepted_units, 0) + coalesce(q.quarantined_units, 0) as confirmed_units,
    coalesce(a.accepted_units, 0) as validated_units,
    coalesce(q.quarantined_units, 0) as quarantined_units,
    (coalesce(a.accepted_units, 0) + coalesce(q.quarantined_units, 0)) - e.expected_units
        as receipt_variance_units
from expected e
left join accepted a using (provider_id, delivery_id, product_id)
left join quarantined q using (provider_id, delivery_id, product_id)

