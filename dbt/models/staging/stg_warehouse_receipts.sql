select
    cast(record_key as varchar) as record_key,
    cast(provider_id as varchar) as provider_id,
    cast(delivery_id as varchar) as delivery_id,
    cast(line_id as varchar) as line_id,
    cast(product_id as varchar) as product_id,
    cast(product_name as varchar) as product_name,
    cast(quantity_received as integer) as quantity_received,
    cast(unit_of_measure as varchar) as unit_of_measure,
    cast(best_before_date as date) as best_before_date,
    cast(warehouse_id as varchar) as warehouse_id,
    cast(received_at as timestamp) as received_at,
    cast(source_record_hash as varchar) as source_record_hash,
    cast(source_file_hash as varchar) as source_file_hash,
    cast(contract_version as integer) as contract_version,
    cast(ingestion_run_id as varchar) as ingestion_run_id
from {{ source('raw', 'warehouse_receipts') }}

