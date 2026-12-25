-- Refaz a conta de cada resposta só com viagens anteriores à referência e confere que toda rota tem resposta atual.
with esperado as (
    select p.*, h.viagens as viagens_antes, h.atrasos as atrasos_antes, h.prazo as prazo_antes
    from {{ ref('mart_prazo_certo') }} p
    cross join lateral (
        select count(*) as viagens, count(*) filter (where not v.no_prazo) as atrasos,
               ceil(round(percentile_cont({{ var('meta_gross') }}) within group (order by v.total_min)::numeric, 1) / 5) * 5 as prazo
        from {{ ref('fct_viagem_etapa') }} v
        where v.rota_id = p.rota_id
          and v.data_operacao between p.referencia - {{ var('prazo_dias') }} and p.referencia - 1
    ) h
)
select rota_id, 'conta diferente' as problema
from esperado
where viagens <> viagens_antes or atrasos <> atrasos_antes or prazo_operacao_atual_min <> prazo_antes
   or atrasos <> atrasos_prazo + atrasos_saida + atrasos_estrada + atrasos_doca + atrasos_sem_gps
union all
select v.rota_id, 'sem resposta atual'
from {{ ref('fct_viagem_etapa') }} v
cross join (select max(data_operacao) as dia from {{ ref('fct_viagem_etapa') }}) u
where v.data_operacao > u.dia - {{ var('prazo_dias') }}
  and v.rota_id not in (select rota_id from {{ ref('mart_prazo_certo') }} where atual)
group by v.rota_id
having count(*) >= {{ var('prazo_min_viagens') }}
