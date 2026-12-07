select *
from {{ ref('mart_planning_inventory_batches') }}
where available_eaches <= 0
   or fefo_priority <= 0
