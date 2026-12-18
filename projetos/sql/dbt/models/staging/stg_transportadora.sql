select transportadora_id, nome as transportadora_nome
from {{ source('raw', 'transportadora') }}
