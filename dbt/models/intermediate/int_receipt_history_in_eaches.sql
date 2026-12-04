select
    h.*,
    c.conversion_factor,
    cast(h.quantity_received * c.conversion_factor as integer) as quantity_eaches
from {{ ref('stg_receipt_record_history') }} h
left join {{ ref('stg_packaging_conversions') }} c
  on h.product_id = c.product_id
 and h.unit_of_measure = c.from_unit
 and c.to_unit = 'EACH'
 and cast(h.received_at as date) between c.effective_from and c.effective_to

