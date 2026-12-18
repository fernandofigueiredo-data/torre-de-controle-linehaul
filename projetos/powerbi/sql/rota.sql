select
    rota_id                            as "rota_id",
    hub_nome                           as "Rota",
    uf                                 as "UF",
    km_rotograma::float8               as "Km",
    tt_oficial_min                     as "TT oficial (min)"
from mart.dim_rota
order by rota_id
