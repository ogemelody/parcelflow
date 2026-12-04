select *
from {{ ref('stg_inventory_events') }}
where event_type not in (
    'RETURN',
    'PRODUCTION_RESERVATION',
    'PRODUCTION_CONSUMPTION',
    'DONATION',
    'PHYSICAL_ADJUSTMENT'
)
or (event_type = 'RETURN' and quantity_eaches <= 0)
or (event_type = 'PRODUCTION_RESERVATION'
    and (quantity_eaches <> 0 or reserved_delta_eaches <= 0))
or (event_type = 'PRODUCTION_CONSUMPTION'
    and (quantity_eaches >= 0 or reserved_delta_eaches > 0))
or (event_type = 'DONATION' and quantity_eaches >= 0)
or (event_type in ('RETURN', 'DONATION', 'PHYSICAL_ADJUSTMENT')
    and reserved_delta_eaches <> 0)

