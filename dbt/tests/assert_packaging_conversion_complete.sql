select *
from {{ ref('int_receipt_history_in_eaches') }}
where conversion_factor is null
   or conversion_factor <= 0
   or quantity_eaches is null

