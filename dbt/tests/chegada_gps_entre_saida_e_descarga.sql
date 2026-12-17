select viagem_id from {{ ref('fct_viagem') }}
where chegada_hub_gps < saida_real or chegada_hub_gps > inicio_descarga + interval '5 minutes'
