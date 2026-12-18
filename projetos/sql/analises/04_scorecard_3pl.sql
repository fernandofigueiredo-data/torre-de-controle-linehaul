-- Pergunta 4: qual transportadora precisa de plano de ação?
-- GROSS não é comparação direta (as rotas são diferentes); saída, desvio e parada dependem menos da rota.
with paradas as (
    select v.transportadora_id, count(*) as nao_previstas
    from mart.fct_parada p
    join mart.fct_viagem v using (viagem_id)
    where p.tipo_parada = 'nao_prevista'
    group by 1
)
select
    t.transportadora_nome                                         as transportadora,
    count(*)                                                      as viagens,
    round(100 * avg(v.no_prazo::int), 1)                          as gross_pct,
    round(100 * avg(v.saiu_no_horario::int), 1)                   as saida_no_horario_pct,
    round(100 * avg((v.parada_fora_rota_min > 0)::int), 1)        as viagens_com_desvio_pct,
    round(1000.0 * coalesce(max(p.nao_previstas), 0) / count(*), 1) as paradas_nao_previstas_por_mil
from mart.fct_viagem v
join mart.dim_transportadora t using (transportadora_id)
left join paradas p using (transportadora_id)
group by t.transportadora_nome
order by saida_no_horario_pct;
