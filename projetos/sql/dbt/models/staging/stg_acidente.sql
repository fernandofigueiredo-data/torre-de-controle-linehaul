select acidente_id, fonte, data_hora, rodovia, km, lat, lon, gravidade, rota_id
from {{ source('raw', 'acidente') }}
