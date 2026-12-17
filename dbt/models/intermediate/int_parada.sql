-- Paradas detectadas na telemetria (fora do hub), classificadas pelo local:
-- posto fiscal da divisa, acidente registrado no mesmo trecho e horário, fora do rotograma ou não prevista.
with marcado as (
    select
        *,
        row_number() over (partition by viagem_id order by data_hora)
          - row_number() over (partition by viagem_id, parado_na_via order by data_hora) as ilha
    from {{ ref('int_telemetria_ping') }}
),
parada as (
    select
        viagem_id,
        min(rota_id)                as rota_id,
        min(placa)                  as placa,
        min(data_operacao)          as data_operacao,
        -- o 1º ping parado já tem o anterior no mesmo lugar; a chegada e a saída caíram, em média,
        -- no meio do intervalo de 5 min antes e depois
        min(data_hora) - interval '7.5 minutes' as inicio,
        max(data_hora) + interval '2.5 minutes' as fim,
        count(*)                    as pings,
        avg(lat)                    as lat,
        avg(lon)                    as lon
    from marcado
    where parado_na_via
    group by viagem_id, ilha
),
medida as (
    select
        p.*,
        {{ minutos('p.fim', 'p.inicio') }} as duracao_min,
        (select min({{ distancia_m('p.lat', 'p.lon', 'rp.lat', 'rp.lon') }})
           from {{ ref('stg_rota_ponto') }} rp where rp.rota_id = p.rota_id) as dist_rotograma_m,
        (select min({{ distancia_m('p.lat', 'p.lon', 'pf.lat', 'pf.lon') }})
           from {{ ref('stg_posto_fiscal') }} pf where pf.rota_id = p.rota_id) as dist_posto_fiscal_m,
        (select a.acidente_id
           from {{ ref('stg_acidente') }} a
          where a.rota_id = p.rota_id
            and p.inicio between a.data_hora - interval '30 minutes' and a.data_hora + interval '6 hours'
            and {{ distancia_m('p.lat', 'p.lon', 'a.lat', 'a.lon') }} < {{ var('raio_acidente_m') }}
          order by a.data_hora desc
          limit 1) as acidente_id
    from parada p
)
select
    md5(viagem_id || inicio::text)  as parada_id,
    viagem_id,
    data_operacao,
    rota_id,
    placa,
    inicio,
    fim,
    round(duracao_min::numeric, 1)  as duracao_min,
    lat,
    lon,
    round(dist_rotograma_m::numeric) as dist_rotograma_m,
    acidente_id,
    case
        when dist_posto_fiscal_m < {{ var('raio_posto_fiscal_m') }} then 'retencao_fiscal'
        when acidente_id is not null                               then 'incidente_via'
        when dist_rotograma_m > {{ var('dist_fora_rota_m') }}      then 'fora_rota'
        else 'nao_prevista'
    end as tipo_parada
from medida
where duracao_min >= {{ var('parada_min_minutos') }}
