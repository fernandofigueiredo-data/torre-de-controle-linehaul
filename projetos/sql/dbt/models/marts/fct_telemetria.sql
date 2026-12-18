{{ config(materialized='view') }}
select viagem_id, placa, data_operacao, data_hora, lat, lon, velocidade_kmh, dist_hub_m, parado_na_via
from {{ ref('int_telemetria_ping') }}
