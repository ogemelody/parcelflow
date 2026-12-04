select
    cast(product_id as varchar) as product_id,
    upper(cast(from_unit as varchar)) as from_unit,
    upper(cast(to_unit as varchar)) as to_unit,
    cast(conversion_factor as decimal(18, 6)) as conversion_factor,
    cast(effective_from as date) as effective_from,
    cast(effective_to as date) as effective_to
from {{ source('raw', 'packaging_conversions') }}

