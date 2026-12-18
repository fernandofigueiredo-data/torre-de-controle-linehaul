select hub_id, nome as hub_nome, uf, lat, lon, docas::int as docas
from {{ source('raw', 'hub') }}
