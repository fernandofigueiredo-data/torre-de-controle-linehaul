-- Uma linha por viagem: quanto do atraso veio de cada etapa. As quatro parcelas somam exatamente o atraso.
-- A viagem "normal" sai até a tolerância, não para na via e espera só a manobra. O que ela passa do TT é do prazo.
with parcelas as (
    select
        viagem_id, data_operacao, rota_id, no_prazo, tt_oficial_min, atraso_min,
        greatest(saida_atraso_min - {{ var('tolerancia_saida_min') }}, 0) as etapa_saida_min,
        parada_fiscal_min + parada_incidente_min + parada_fora_rota_min + parada_nao_prevista_min as etapa_estrada_min,
        greatest(fila_min - {{ var('manobra_min') }}, 0) as etapa_doca_min  -- nulo se o GPS não viu a chegada
    from {{ ref('fct_viagem') }}
),
com_prazo as (
    select *, atraso_min - etapa_saida_min - etapa_estrada_min - etapa_doca_min as etapa_prazo_min
    from parcelas
)
select
    viagem_id, data_operacao, rota_id, no_prazo, tt_oficial_min, atraso_min,
    etapa_prazo_min, etapa_saida_min, etapa_estrada_min, etapa_doca_min,
    atraso_min + tt_oficial_min      as total_min,          -- da saída planejada ao início da descarga
    etapa_prazo_min + tt_oficial_min as viagem_normal_min,  -- a mesma viagem com tudo dentro do normal
    case
        when no_prazo then 'no_prazo'
        when etapa_prazo_min is null then 'sem_gps'
        else (array['prazo', 'saida', 'estrada', 'doca'])[
            array_position(
                array[etapa_prazo_min, etapa_saida_min, etapa_estrada_min, etapa_doca_min],
                greatest(etapa_prazo_min, etapa_saida_min, etapa_estrada_min, etapa_doca_min))]
    end as etapa_do_atraso
from com_prazo
