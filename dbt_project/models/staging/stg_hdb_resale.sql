select
    try_cast(month || '-01' as date) as transaction_month,
    upper(trim(town)) as town,
    upper(trim(flat_type)) as flat_type,
    upper(trim(block)) as block,
    upper(trim(street_name)) as street_name,
    upper(trim(storey_range)) as storey_range,
    try_cast(floor_area_sqm as decimal(8, 2)) as floor_area_sqm,
    upper(trim(flat_model)) as flat_model,
    try_cast(lease_commence_date as integer) as lease_commence_year,
    case
        when trim(remaining_lease) = '' then null
        else
            coalesce(try_cast(nullif(regexp_extract(remaining_lease, '([0-9]+) *year', 1), '') as integer), 0) * 12
            + coalesce(try_cast(nullif(regexp_extract(remaining_lease, '([0-9]+) *month', 1), '') as integer), 0)
    end as remaining_lease_months,
    try_cast(resale_price as decimal(12, 2)) as resale_price,
    _source_file,
    _loaded_at
from {{ source('raw', 'hdb_resale') }}