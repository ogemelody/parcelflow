with thresholds as (
    select * from {{ source('raw', 'monitoring_thresholds') }} limit 1
)
select
    a.ingestion_run_id,
    a.source_file_hash,
    cast(a.ingested_at as timestamp) as evaluated_at,
    cast(a.source_max_received_at as timestamp) as source_max_received_at,
    a.received_units,
    a.accepted_units,
    a.quarantined_units,
    a.correction_records,
    a.archive_already_existed as replay_detected,
    a.quarantined_units / nullif(a.received_units, 0)::double as quarantine_rate,
    date_diff(
        'minute',
        cast(a.source_max_received_at as timestamp),
        cast(a.ingested_at as timestamp)
    ) as freshness_minutes,
    case
        when a.received_units < t.min_received_units then 'FAIL_VOLUME_LOW'
        when a.received_units > t.max_received_units then 'FAIL_VOLUME_HIGH'
        when a.quarantined_units / nullif(a.received_units, 0)::double
             > t.max_quarantine_rate then 'FAIL_QUARANTINE_RATE'
        when date_diff(
            'minute',
            cast(a.source_max_received_at as timestamp),
            cast(a.ingested_at as timestamp)
        ) > t.max_freshness_minutes then 'FAIL_STALE'
        when a.accepted_units + a.quarantined_units <> a.received_units
             then 'FAIL_RECONCILIATION'
        else 'PASS'
    end as health_status
from {{ source('raw', 'ingestion_audit') }} a
cross join thresholds t

