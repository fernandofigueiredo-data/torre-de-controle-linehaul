select data::date as data, nome as feriado_nome, abrangencia
from {{ source('raw', 'feriado') }}
