-- Por viagem: chegada ao hub estimada pelo GPS e km percorridos até lá.
-- A chegada é interpolada entre o último ping fora do raio do hub e o primeiro dentro.
with primeiro_no_hub as (
    select distinct on (viagem_id)
        viagem_id,
        data_hora     as t_dentro,
        data_hora_ant as t_fora,
        dist_hub_m    as d_dentro,
        {{ distancia_m('lat_ant', 'lon_ant', 'lat', 'lon') }} as passo_m,
        dist_hub_ant_m,
        velocidade_ant_kmh
    from {{ ref('int_telemetria_ping') }}
    where no_hub
    order by viagem_id, data_hora
),
chegada as (
    select
        viagem_id,
        t_dentro - t_fora > interval '10 minutes' as chegada_em_lacuna,
        case
            when t_fora is null or passo_m < 1 then t_dentro
            -- sinal perdido na chegada: projeta a partir do último ping, na velocidade que o caminhão vinha
            when t_dentro - t_fora > interval '10 minutes' and velocidade_ant_kmh > 5 then
                least(t_dentro, t_fora + make_interval(secs => greatest(0, dist_hub_ant_m - {{ var('raio_hub_m') }})
                                                              / (velocidade_ant_kmh / 3.6)))
            -- recua no tempo a fração do último passo que já estava dentro do raio
            else t_dentro - (t_dentro - t_fora) * least(1, greatest(0, ({{ var('raio_hub_m') }} - d_dentro) / passo_m))
        end as chegada_hub_gps
    from primeiro_no_hub
),
trajeto as (
    select
        p.viagem_id,
        sum(p.deslocamento_m) filter (where c.chegada_hub_gps is null or p.data_hora <= c.chegada_hub_gps) / 1000.0 as km_gps,
        count(*)                                        as pings,
        max({{ minutos('p.data_hora', 'p.data_hora_ant') }}) as maior_lacuna_min
    from {{ ref('int_telemetria_ping') }} p
    left join chegada c using (viagem_id)
    group by p.viagem_id
)
select t.viagem_id, c.chegada_hub_gps, coalesce(c.chegada_em_lacuna, false) as chegada_em_lacuna, round(t.km_gps::numeric, 1) as km_gps, t.pings,
       round(t.maior_lacuna_min::numeric, 1) as maior_lacuna_min
from trajeto t
left join chegada c using (viagem_id)
