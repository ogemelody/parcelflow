select
    cast(provider_id as varchar) as provider_id,
    cast(delivery_id as varchar) as delivery_id,
    cast(product_id as varchar) as product_id,
    cast(expected_quantity as integer) as expected_quantity,
    cast(unit_of_measure as varchar) as unit_of_measure,
    cast(expected_at as timestamp) as expected_at
from {{ source('raw', 'expected_receipts') }}

