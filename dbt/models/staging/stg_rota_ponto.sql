select rota_id, seq::int as seq, frac_rota, lat, lon
from {{ source('raw', 'rota_ponto') }}
