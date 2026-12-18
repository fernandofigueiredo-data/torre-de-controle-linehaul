-- Pergunta 3: o TT é realista? Folga = TT oficial menos a viagem mediana.
-- A simulação pergunta: com N minutos a mais de TT, quantas viagens ficariam no prazo?
-- Supõe que a operação não muda; mede a régua, não uma melhora na estrada.
select
    r.hub_nome                                                                    as rota,
    max(v.tt_oficial_min)                                                         as tt_oficial_min,
    round((percentile_cont(0.5) within group (order by v.transito_min))::numeric) as transito_mediano_min,
    round((max(v.tt_oficial_min)
           - percentile_cont(0.5) within group (order by v.transito_min))::numeric) as folga_min,
    round(100 * avg(v.no_prazo::int), 1)                                          as gross_hoje,
    round(100 * avg((v.atraso_min <= 5)::int), 1)                                 as gross_com_5_min,
    round(100 * avg((v.atraso_min <= 10)::int), 1)                                as gross_com_10_min
from mart.fct_viagem v
join mart.dim_rota r using (rota_id)
group by r.hub_nome
order by gross_hoje;
