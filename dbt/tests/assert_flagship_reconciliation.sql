select *
from {{ ref('mart_receipt_reconciliation') }}
where delivery_id = 'DEL-2026-1203'
  and not (
    expected_units = 800
    and quarantined_units = 50
    and confirmed_units = validated_units + quarantined_units
    and receipt_variance_units = confirmed_units - expected_units
  )

