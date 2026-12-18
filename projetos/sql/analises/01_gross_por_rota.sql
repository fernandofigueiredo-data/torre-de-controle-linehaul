-- Pergunta 1: quais rotas estão abaixo da meta de 90% de GROSS?
-- "além da meta" = atrasos que passam dos 10% tolerados; junta gravidade e volume.
select
    r.hub_nome                                                   as rota,
    count(*)                                                     as viagens,
    round(100 * avg(v.no_prazo::int), 1)                         as gross_pct,
    round(100 * avg(v.no_prazo_net::int), 1)                     as net_pct,
    case when avg(v.no_prazo::int) < 0.88 then 'crítica'
         when avg(v.no_prazo::int) < 0.90 then 'ofensora'
         else 'ok' end                                           as faixa,
    greatest(round(count(*) filter (where not v.no_prazo) - 0.1 * count(*)), 0) as atrasos_alem_da_meta
from mart.fct_viagem v
join mart.dim_rota r using (rota_id)
group by r.hub_nome
order by gross_pct;
