select
    cast(quarantine_record_key as varchar) as quarantine_record_key,
    cast(provider_id as varchar) as provider_id,
    cast(delivery_id as varchar) as delivery_id,
    cast(line_id as varchar) as line_id,
    cast(product_id as varchar) as product_id,
    cast(quantity_received as integer) as quantity_received,
    cast(reason_code as varchar) as reason_code,
    cast(reason_detail as varchar) as reason_detail,
    cast(source_record_hash as varchar) as source_record_hash,
    cast(source_file_hash as varchar) as source_file_hash,
    cast(raw_payload as varchar) as raw_payload,
    cast(contract_version as integer) as contract_version,
    cast(ingestion_run_id as varchar) as ingestion_run_id,
    cast(ingested_at as timestamp) as ingested_at
from {{ source('raw', 'receipt_quarantine_history') }}
