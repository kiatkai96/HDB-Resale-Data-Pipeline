select
    town,
    flat_type,
    cast(extract(year from transaction_month) as integer) as transaction_year,
    round(median(resale_price / floor_area_sqm), 2) as median_price_per_sqm,
    count(*) as n_transactions
from {{ ref('stg_hdb_resale') }}
where transaction_month is not null
    and resale_price is not null
    and floor_area_sqm > 0
group by 1, 2, 3