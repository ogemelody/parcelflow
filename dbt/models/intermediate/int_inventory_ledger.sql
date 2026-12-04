with latest_batch as (
    select * exclude (batch_rank)
    from (
        select
            product_id,
            batch_id,
            product_category,
            warehouse_id,
            best_before_date,
            row_number() over (
                partition by product_id, batch_id, warehouse_id
                order by contract_version desc, ingested_at desc
            ) as batch_rank
        from {{ ref('stg_receipt_record_history') }}
    )
    where batch_rank = 1
),
receipt_movements as (
    select
        event_id,
        event_type,
        product_id,
        batch_id,
        product_category,
        warehouse_id,
        best_before_date,
        quantity_eaches,
        reserved_delta_eaches,
        event_at,
        reference_id,
        reason_code,
        source_file_hash
    from {{ ref('int_inventory_receipt_movements') }}
),
operational_movements as (
    select
        e.event_id,
        e.event_type,
        e.product_id,
        e.batch_id,
        b.product_category,
        e.warehouse_id,
        b.best_before_date,
        e.quantity_eaches,
        e.reserved_delta_eaches,
        e.event_at,
        e.reference_id,
        e.reason_code,
        cast(null as varchar) as source_file_hash
    from {{ ref('stg_inventory_events') }} e
    join latest_batch b using (product_id, batch_id, warehouse_id)
)
select * from receipt_movements
union all
select * from operational_movements

