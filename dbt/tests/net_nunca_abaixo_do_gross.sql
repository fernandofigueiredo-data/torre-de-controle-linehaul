select * from {{ ref('mart_gross_rota_dia') }} where net < gross
