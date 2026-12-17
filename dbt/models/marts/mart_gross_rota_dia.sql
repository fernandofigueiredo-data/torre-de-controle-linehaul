-- GROSS e NET por dia, rota e transportadora. Fonte única do indicador; o Power BI refaz a conta em DAX.
select
    data_operacao,
    rota_id,
    hub_id,
    transportadora_id,
    count(*)                                   as viagens,
    count(*) filter (where no_prazo)           as viagens_no_prazo,
    count(*) filter (where no_prazo_net)       as viagens_no_prazo_net,
    round(avg(no_prazo::int)::numeric, 4)      as gross,
    round(avg(no_prazo_net::int)::numeric, 4)  as net,
    case
        when avg(no_prazo::int) >= 0.90 then 'ok (>=90%)'
        when avg(no_prazo::int) >= 0.88 then 'ofensora (88-90%)'
        else 'critica (<88%)'
    end                                        as faixa_gross,
    round(avg(saiu_no_horario::int)::numeric, 4) as pontualidade_saida,
    round(avg(aderencia_tt)::numeric, 3)       as aderencia_tt_media,
    percentile_cont(0.5) within group (order by fila_min) as fila_mediana_min
from {{ ref('fct_viagem') }}
group by 1, 2, 3, 4
