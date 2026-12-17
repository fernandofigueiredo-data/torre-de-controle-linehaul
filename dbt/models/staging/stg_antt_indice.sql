select data::date as data, veiculos_comerciais, indice_comercial
from {{ source('raw', 'antt_indice') }}
