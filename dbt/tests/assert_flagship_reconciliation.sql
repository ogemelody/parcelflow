select *
from {{ ref('mart_receipt_reconciliation') }}
where delivery_id = 'DEL-2026-1203'
  and not (
    expected_units = 800
    and confirmed_units = 500
    and validated_units = 450
    and quarantined_units = 50
    and receipt_variance_units = -300
  )

