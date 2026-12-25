-- Uma linha por viagem com o atraso decomposto em parcelas que somam exatamente o atraso:
-- atraso = saída atrasada + paradas na via + (tempo em movimento - TT oficial) + fila no hub
with paradas as (
    select
        viagem_id,
        sum(duracao_min) filter (where tipo_parada = 'retencao_fiscal') as parada_fiscal_min,
        sum(duracao_min) filter (where tipo_parada = 'incidente_via')   as parada_incidente_min,
        sum(duracao_min) filter (where tipo_parada = 'fora_rota')       as parada_fora_rota_min,
        sum(duracao_min) filter (where tipo_parada = 'nao_prevista')    as parada_nao_prevista_min,
        count(*) filter (where duracao_min > 30 and tipo_parada <> 'retencao_fiscal') as paradas_longas
    from {{ ref('int_parada') }}
    group by viagem_id
),
base as (
    select
        v.*,
        r.km_rotograma,
        g.chegada_hub_gps,
        g.chegada_em_lacuna,
        g.km_gps,
        g.pings,
        g.maior_lacuna_min,
        {{ minutos('v.inicio_descarga', 'v.chegada_planejada') }} as atraso_min,
        {{ minutos('v.saida_real', 'v.saida_planejada') }}        as saida_atraso_min,
        {{ minutos('g.chegada_hub_gps', 'v.saida_real') }}        as transito_min,
        {{ minutos('v.inicio_descarga', 'g.chegada_hub_gps') }}   as fila_min,
        coalesce(p.parada_fiscal_min, 0)       as parada_fiscal_min,
        coalesce(p.parada_incidente_min, 0)    as parada_incidente_min,
        coalesce(p.parada_fora_rota_min, 0)    as parada_fora_rota_min,
        coalesce(p.parada_nao_prevista_min, 0) as parada_nao_prevista_min,
        coalesce(p.paradas_longas, 0)          as paradas_longas
    from {{ ref('stg_viagem') }} v
    join {{ ref('stg_rota') }} r using (rota_id)
    left join {{ ref('int_viagem_gps') }} g using (viagem_id)
    left join paradas p using (viagem_id)
),
com_movimento as (
    select
        *,
        transito_min - (parada_fiscal_min + parada_incidente_min + parada_fora_rota_min + parada_nao_prevista_min)
            as movimento_min
    from base
),
tipico as (
    -- tempo em movimento típico da rota (mediana), referência para separar trânsito lento de TT mal calibrado.
    -- Usa só dias anteriores ao da viagem: carregar um dia novo não muda a causa de viagens antigas.
    select d.rota_id, d.data_operacao,
           percentile_cont(0.5) within group (order by h.movimento_min) as movimento_tipico_min
    from (select distinct rota_id, data_operacao from com_movimento) d
    join com_movimento h
      on h.rota_id = d.rota_id
     and h.data_operacao < d.data_operacao
     and h.data_operacao >= d.data_operacao - {{ var('tipico_dias') }}
    group by d.rota_id, d.data_operacao
    having count(h.movimento_min) >= {{ var('tipico_min_viagens') }}
),
calc as (
    -- rota ainda sem histórico: a referência é o próprio TT oficial
    select m.*,
           coalesce(t.movimento_tipico_min, m.tt_oficial_min) as movimento_tipico_min,
           t.movimento_tipico_min is null                     as tipico_sem_historico
    from com_movimento m
    left join tipico t using (rota_id, data_operacao)
)
select
    viagem_id, data_operacao, onda, rota_id, hub_id, transportadora_id, placa,
    saida_planejada, saida_real, chegada_planejada, chegada_hub_gps, chegada_em_lacuna, inicio_descarga, fim_descarga,
    tt_oficial_min, km_rotograma, km_gps, pings, maior_lacuna_min,
    round(atraso_min::numeric, 1)              as atraso_min,
    inicio_descarga <= chegada_planejada       as no_prazo,
    -- NET: atraso que some se tirarmos o tempo parado em acidente registrado (expurgo)
    inicio_descarga <= chegada_planejada
        or (parada_incidente_min > 0 and atraso_min <= parada_incidente_min) as no_prazo_net,
    round(saida_atraso_min::numeric, 1)        as saida_atraso_min,
    saida_atraso_min <= {{ var('tolerancia_saida_min') }} as saiu_no_horario,
    round(transito_min::numeric, 1)            as transito_min,
    round((transito_min / tt_oficial_min)::numeric, 3) as aderencia_tt,
    round(movimento_min::numeric, 1)           as movimento_min,
    round((movimento_min - tt_oficial_min)::numeric, 1) as excesso_movimento_min,
    round(movimento_tipico_min::numeric, 1)    as movimento_tipico_rota_min,
    tipico_sem_historico,
    round(fila_min::numeric, 1)                as fila_min,
    parada_fiscal_min, parada_incidente_min, parada_fora_rota_min, parada_nao_prevista_min, paradas_longas,
    km_gps > km_rotograma * 1.05               as km_acima_rotograma,
    case
        when inicio_descarga <= chegada_planejada then 'no_prazo'
        else (array['saida_atrasada', 'retencao_fiscal', 'incidente_via', 'desvio_rotograma',
                    'parada_nao_prevista', 'fila_descarga', 'transito_ou_tt'])[
            array_position(
                array[saida_atraso_min, parada_fiscal_min, parada_incidente_min, parada_fora_rota_min,
                      parada_nao_prevista_min, fila_min - 10, movimento_min - movimento_tipico_min],
                greatest(saida_atraso_min, parada_fiscal_min, parada_incidente_min, parada_fora_rota_min,
                         parada_nao_prevista_min, fila_min - 10, movimento_min - movimento_tipico_min))]
    end as causa_provavel
from calc
