with evaluated as (
    select
        b.*,
        c.cutoff_days_before_bbd,
        cast('{{ var("inventory_as_of_date", "2026-12-04") }}' as date) as inventory_as_of_date,
        date_diff(
            'day',
            cast('{{ var("inventory_as_of_date", "2026-12-04") }}' as date),
            b.best_before_date
        ) as remaining_shelf_life_days,
        b.balance_eaches > 0
          and b.best_before_date >= cast('{{ var("inventory_as_of_date", "2026-12-04") }}' as date)
              + c.cutoff_days_before_bbd as is_allocation_eligible
    from {{ ref('mart_inventory_balance') }} b
    left join {{ ref('stg_category_selling_cutoffs') }} c using (product_category)
)
select
    *,
    case
        when is_allocation_eligible then row_number() over (
            partition by product_id, warehouse_id
            order by
                case when is_allocation_eligible then best_before_date else date '9999-12-31' end,
                batch_id
        )
    end as fefo_priority
from evaluated

