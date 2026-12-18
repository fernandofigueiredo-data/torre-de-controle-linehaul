-- Pergunta 2: por que cada rota atrasa? Participação de cada causa nos atrasos da rota.
with causas as (
    select r.hub_nome as rota, v.causa_provavel, count(*) as atrasos
    from mart.fct_viagem v
    join mart.dim_rota r using (rota_id)
    where not v.no_prazo
    group by 1, 2
)
select
    rota, causa_provavel, atrasos,
    round(100.0 * atrasos / sum(atrasos) over (partition by rota), 1) as pct_dos_atrasos,
    row_number() over (partition by rota order by atrasos desc)       as posicao
from causas
order by rota, posicao;
