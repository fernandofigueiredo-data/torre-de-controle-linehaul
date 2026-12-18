select
    parada_id                          as "parada_id",
    viagem_id                          as "Viagem",
    to_char(inicio, 'DD/MM HH24:MI')   as "Início",
    duracao_min::float8                as "duracao_min",
    case tipo_parada
        when 'retencao_fiscal' then 'Retenção fiscal'
        when 'incidente_via'   then 'Acidente na via'
        when 'fora_rota'       then 'Fora da rota'
        when 'nao_prevista'    then 'Parada não prevista'
    end                                as "Tipo de parada",
    case tipo_parada
        when 'retencao_fiscal' then 'Conferir documentos com o fiscal'
        when 'incidente_via'   then 'Avaliar expurgo e rota alternativa'
        when 'fora_rota'       then 'Ligar para o motorista'
        when 'nao_prevista'    then 'Checar quebra e acionar socorro'
    end                                as "Primeira ação"
from mart.fct_parada
order by parada_id
