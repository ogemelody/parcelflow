select
    cast(record_key as varchar) as record_key,
    cast(source_record_hash as varchar) as source_record_hash,
    cast(source_file_hash as varchar) as source_file_hash,
    cast(provider_id as varchar) as provider_id,
    cast(delivery_id as varchar) as delivery_id,
    cast(line_id as varchar) as line_id,
    cast(product_id as varchar) as product_id,
    cast(product_name as varchar) as product_name,
    cast(batch_id as varchar) as batch_id,
    cast(product_category as varchar) as product_category,
    cast(country_of_origin as varchar) as country_of_origin,
    cast(storage_condition as varchar) as storage_condition,
    cast(quantity_received as integer) as quantity_received,
    cast(unit_of_measure as varchar) as unit_of_measure,
    cast(best_before_date as date) as best_before_date,
    cast(warehouse_id as varchar) as warehouse_id,
    cast(received_at as timestamp) as received_at,
    cast(contract_version as integer) as contract_version,
    cast(schema_change_type as varchar) as schema_change_type,
    cast(ingestion_run_id as varchar) as ingestion_run_id,
    cast(ingested_at as timestamp) as ingested_at
from {{ source('raw', 'receipt_record_history') }}

