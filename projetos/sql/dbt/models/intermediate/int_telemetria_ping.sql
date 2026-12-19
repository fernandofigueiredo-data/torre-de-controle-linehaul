-- Cada ping com o deslocamento desde o ping anterior e a distância até o hub de destino.
-- "Parado" = andou menos que `parado_m` (150 m) em relação ao ping anterior (mais robusto que a velocidade instantânea).
with base as (
    select
        t.viagem_id,
        t.placa,
        t.data_operacao,
        t.data_hora,
        t.lat,
        t.lon,
        t.velocidade_kmh,
        v.rota_id,
        lag(t.lat) over w   as lat_ant,
        lag(t.lon) over w   as lon_ant,
        lag(t.data_hora) over w as data_hora_ant,
        lag(t.velocidade_kmh) over w as velocidade_ant_kmh,
        {{ distancia_m('t.lat', 't.lon', 'h.lat', 'h.lon') }} as dist_hub_m
    from {{ ref('stg_telemetria') }} t
    join {{ ref('stg_viagem') }} v using (viagem_id)
    join {{ ref('stg_hub') }} h on h.hub_id = v.hub_id
    window w as (partition by t.viagem_id order by t.data_hora)
)
select
    *,
    lag(dist_hub_m) over (partition by viagem_id order by data_hora) as dist_hub_ant_m,
    coalesce({{ distancia_m('lat_ant', 'lon_ant', 'lat', 'lon') }}, 0) as deslocamento_m,
    dist_hub_m < {{ var('raio_hub_m') }} as no_hub,
    lat_ant is not null
        and {{ distancia_m('lat_ant', 'lon_ant', 'lat', 'lon') }} < {{ var('parado_m') }}
        and dist_hub_m >= {{ var('raio_hub_m') }} as parado_na_via
from base
