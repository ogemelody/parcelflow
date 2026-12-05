select *
from {{ ref('mart_inventory_balance') }}
where reserved_eaches < 0
   or reserved_eaches > on_hand_eaches

