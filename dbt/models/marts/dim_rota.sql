select r.rota_id, r.cd_id, r.hub_id, h.hub_nome, h.uf, r.km_rotograma, r.tt_oficial_min,
       pf.rota_id is not null as interestadual
from {{ ref('stg_rota') }} r
join {{ ref('stg_hub') }} h using (hub_id)
left join {{ ref('stg_posto_fiscal') }} pf using (rota_id)
