select
    data                               as "Data",
    to_char(data, 'YYYY-MM')           as "Mês",
    semana_inicio                      as "Semana",
    coalesce(feriado_nome, '')         as "Feriado",
    coalesce(campanha_nome, '')        as "Campanha"
from mart.dim_calendario
order by data
