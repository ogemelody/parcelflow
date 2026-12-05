with versioned as (
    select
        *,
        lag(quantity_eaches, 1, 0) over (
            partition by record_key
            order by contract_version, ingested_at, source_record_hash
        ) as previous_quantity_eaches,
        row_number() over (
            partition by record_key
            order by contract_version, ingested_at, source_record_hash
        ) as payload_version
    from {{ ref('int_receipt_history_in_eaches') }}
)
select
    source_record_hash as event_id,
    case when payload_version = 1 then 'RECEIPT' else 'RECEIPT_CORRECTION' end as event_type,
    product_id,
    batch_id,
    product_category,
    warehouse_id,
    best_before_date,
    quantity_eaches - previous_quantity_eaches as quantity_eaches,
    0 as reserved_delta_eaches,
    received_at as event_at,
    delivery_id as reference_id,
    case when payload_version = 1 then 'VALIDATED_RECEIPT' else 'PROVIDER_CORRECTION' end
        as reason_code,
    source_file_hash,
    record_key,
    payload_version
from versioned
where quantity_eaches - previous_quantity_eaches <> 0

