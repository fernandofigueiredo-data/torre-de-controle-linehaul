select rota_id, cd_id, hub_id, km_rotograma, tt_oficial_min::int as tt_oficial_min
from {{ source('raw', 'rota') }}
