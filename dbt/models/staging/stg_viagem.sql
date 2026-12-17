select
    viagem_id,
    data_operacao::date               as data_operacao,
    onda,
    rota_id,
    hub_id,
    transportadora_id,
    placa,
    saida_planejada,
    saida_real,
    chegada_planejada,
    inicio_descarga,
    fim_descarga,
    tt_oficial_min::int               as tt_oficial_min
from {{ source('raw', 'viagem') }}
