select q.quarantine_record_key
from {{ ref('stg_receipt_quarantine_current') }} q
join {{ ref('stg_warehouse_receipts') }} r
  on q.quarantine_record_key = r.record_key
