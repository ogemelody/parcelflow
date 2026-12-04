select
    cast(event_id as varchar) as event_id,
    upper(cast(event_type as varchar)) as event_type,
    cast(product_id as varchar) as product_id,
    cast(batch_id as varchar) as batch_id,
    cast(warehouse_id as varchar) as warehouse_id,
    cast(quantity_eaches as integer) as quantity_eaches,
    cast(reserved_delta_eaches as integer) as reserved_delta_eaches,
    cast(event_at as timestamp) as event_at,
    cast(reference_id as varchar) as reference_id,
    cast(reason_code as varchar) as reason_code
from {{ source('raw', 'inventory_events') }}

