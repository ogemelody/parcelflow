select *
from {{ ref('mart_inventory_balance') }}
where balance_eaches < 0

