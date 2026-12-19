-- Quanto custam as horas paradas, por rota? Janeiro a setembro, o período do painel.
-- Parado = retenção fiscal, acidente, fora da rota, parada não prevista e espera no hub além de 10 min de manobra.
-- Hora parada = capacidade x R$ 2,41 por tonelada-hora, o valor que a ANTT atualizou em abril de 2025 para o
-- tempo extra de carga e descarga (Lei 11.442, art. 11). Aqui ele serve só de referência de preço:
-- a lei cobra após 5 horas de espera, e nenhuma viagem do período chega a isso.
with premissa as (
    select 25.0  as capacidade_t,        -- hipótese: carreta de 25 toneladas
           2.41  as reais_tonelada_hora,
           10    as manobra_min
),
horas as (
    select
        v.rota_id,
        count(*)                                                        as viagens,
        sum(v.parada_fiscal_min) / 60                                   as fiscal,
        sum(v.parada_incidente_min) / 60                                as acidente,
        sum(v.parada_fora_rota_min) / 60                                as fora_da_rota,
        sum(v.parada_nao_prevista_min) / 60                             as nao_prevista,
        sum(greatest(coalesce(v.fila_min, 0) - p.manobra_min, 0)) / 60  as fila_no_hub
    from mart.fct_viagem v
    cross join premissa p
    where v.data_operacao <= date '2025-09-30'
    group by v.rota_id
),
total as (
    select *, fiscal + acidente + fora_da_rota + nao_prevista + fila_no_hub as paradas from horas
)
select
    r.hub_nome                                                              as rota,
    t.viagens,
    round(t.fiscal)                                                         as fiscal_h,
    round(t.acidente)                                                       as acidente_h,
    round(t.fora_da_rota)                                                   as fora_da_rota_h,
    round(t.nao_prevista)                                                   as nao_prevista_h,
    round(t.fila_no_hub)                                                    as fila_no_hub_h,
    round(t.paradas)                                                        as total_h,
    round(60 * t.paradas / t.viagens, 1)                                    as min_por_viagem,
    round(t.paradas * p.capacidade_t * p.reais_tonelada_hora)               as custo_reais,
    round(100 * t.paradas / sum(t.paradas) over (), 1)                      as pct_do_total
from total t
join mart.dim_rota r using (rota_id)
cross join premissa p
order by total_h desc;
