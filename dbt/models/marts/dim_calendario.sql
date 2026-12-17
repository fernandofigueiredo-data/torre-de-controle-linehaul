with dias as (
    select generate_series(
        (select min(data_operacao) from {{ ref('stg_viagem') }}),
        (select max(data_operacao) from {{ ref('stg_viagem') }}),
        interval '1 day')::date as data
)
select
    d.data,
    extract(isodow from d.data)::int            as dia_semana_num,
    to_char(d.data, 'TMDy')                      as dia_semana,
    date_trunc('week', d.data)::date             as semana_inicio,
    date_trunc('month', d.data)::date            as mes_inicio,
    f.feriado_nome,
    f.feriado_nome is not null                   as feriado,
    c.nome                                       as campanha_nome,
    exists (select 1 from {{ ref('datas_campanha') }} c2
             where d.data between c2.data + 1 and c2.data + 3) as pos_campanha,
    a.indice_comercial                           as indice_caminhoes_br050
from dias d
left join {{ ref('stg_feriado') }} f on f.data = d.data
left join {{ ref('datas_campanha') }} c on c.data = d.data
left join {{ ref('stg_antt_indice') }} a on a.data = d.data
