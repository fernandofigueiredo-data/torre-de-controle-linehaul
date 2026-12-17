select
    viagem_id,
    placa,
    data_operacao::date as data_operacao,
    data_hora,
    lat,
    lon,
    velocidade_kmh
from {{ source('raw', 'telemetria') }}
