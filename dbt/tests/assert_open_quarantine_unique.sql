select quarantine_record_key
from {{ ref('stg_receipt_quarantine_current') }}
group by 1
having count(*) > 1
