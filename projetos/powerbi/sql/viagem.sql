-- Indicadores de sim ou não viram 0 ou 1 para o DAX somar.
select
    viagem_id                          as "Viagem",
    data_operacao                      as "Data",
    onda                               as "Onda",
    rota_id                            as "rota_id",
    transportadora_id                  as "transportadora_id",
    placa                              as "Placa",
    no_prazo::int                      as "no_prazo",
    no_prazo_net::int                  as "no_prazo_net",
    saiu_no_horario::int               as "saiu_no_horario",
    (parada_fora_rota_min > 0)::int    as "fora_rota",
    (transito_min > tt_oficial_min)::int as "acima_tt",
    tt_oficial_min                     as "tt_oficial_min",
    transito_min::float8               as "transito_min",
    atraso_min::float8                 as "atraso_min",
    saida_atraso_min::float8           as "saida_atraso_min",
    (parada_fiscal_min + parada_incidente_min + parada_fora_rota_min
        + parada_nao_prevista_min)::float8 as "paradas_min",
    excesso_movimento_min::float8      as "excesso_movimento_min",
    fila_min::float8                   as "fila_min",
    case causa_provavel
        when 'no_prazo'            then 'No prazo'
        when 'saida_atrasada'      then 'Saída atrasada'
        when 'retencao_fiscal'     then 'Retenção fiscal'
        when 'incidente_via'       then 'Acidente na via'
        when 'desvio_rotograma'    then 'Desvio de rota'
        when 'parada_nao_prevista' then 'Parada não prevista'
        when 'fila_descarga'       then 'Fila no hub'
        when 'transito_ou_tt'      then 'Trânsito ou TT curto'
    end                                as "Causa provável"
from mart.fct_viagem
order by viagem_id
