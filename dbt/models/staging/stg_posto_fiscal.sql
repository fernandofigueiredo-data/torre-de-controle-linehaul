select rota_id, nome as posto_nome, lat, lon
from {{ source('raw', 'posto_fiscal') }}
