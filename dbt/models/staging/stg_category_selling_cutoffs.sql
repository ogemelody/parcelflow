select
    upper(cast(product_category as varchar)) as product_category,
    cast(cutoff_days_before_bbd as integer) as cutoff_days_before_bbd
from {{ source('raw', 'category_selling_cutoffs') }}

