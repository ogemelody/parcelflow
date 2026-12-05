select l.*
from {{ ref('mart_inventory_ledger') }} l
join {{ ref('stg_receipt_quarantine_history') }} q
  on l.event_id = q.source_record_hash

