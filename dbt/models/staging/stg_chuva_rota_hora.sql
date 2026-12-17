select rota_id, data_hora, chuva_mm, estacao
from {{ source('raw', 'chuva_rota_hora') }}
