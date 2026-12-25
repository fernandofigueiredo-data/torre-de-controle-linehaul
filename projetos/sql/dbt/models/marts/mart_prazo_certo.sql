-- Prazo Certo: o problema da rota é o prazo, a saída, a estrada ou a doca?
-- Uma resposta por rota em cada data de referência, só com as viagens dos dias anteriores a ela.
-- As referências são o dia 1º de cada mês e o dia seguinte à última carga (coluna "atual").
-- O mês que começa na referência serve de prova: o prazo calculado cobriu 90% das viagens que ainda não tinha visto?
with ultima as (
    select max(data_operacao) + 1 as proxima from {{ ref('fct_viagem_etapa') }}
),
referencias as (
    select distinct date_trunc('month', data_operacao)::date as referencia from {{ ref('fct_viagem_etapa') }}
    union
    select proxima from ultima
),
janela as (
    select f.referencia, v.*
    from referencias f
    join {{ ref('fct_viagem_etapa') }} v
      on v.data_operacao < f.referencia
     and v.data_operacao >= f.referencia - {{ var('prazo_dias') }}
),
resumo as (
    select
        referencia, rota_id,
        max(tt_oficial_min)                                as tt_oficial_min,
        count(*)                                           as viagens,
        count(*) filter (where not no_prazo)               as atrasos,
        avg(no_prazo::int)                                 as gross,
        count(*) filter (where etapa_do_atraso = 'prazo')   as atrasos_prazo,
        count(*) filter (where etapa_do_atraso = 'saida')   as atrasos_saida,
        count(*) filter (where etapa_do_atraso = 'estrada') as atrasos_estrada,
        count(*) filter (where etapa_do_atraso = 'doca')    as atrasos_doca,
        count(*) filter (where etapa_do_atraso = 'sem_gps') as atrasos_sem_gps,
        -- prazo que cobriria a meta, arredondado para cima de 5 em 5 minutos
        ceil(round(percentile_cont({{ var('meta_gross') }}) within group (order by total_min)::numeric, 1) / 5) * 5
            as prazo_operacao_atual_min,
        ceil(round(percentile_cont({{ var('meta_gross') }}) within group (order by viagem_normal_min)::numeric, 1) / 5) * 5
            as prazo_viagem_normal_min
    from janela
    group by referencia, rota_id
    having count(*) >= {{ var('prazo_min_viagens') }}
),
ordem as (
    select r.referencia, r.rota_id, e.etapa, e.n,
           row_number() over (partition by r.referencia, r.rota_id order by e.n desc, e.prioridade) as posicao
    from resumo r
    cross join lateral (values ('prazo', r.atrasos_prazo, 1), ('saida', r.atrasos_saida, 2),
                               ('estrada', r.atrasos_estrada, 3), ('doca', r.atrasos_doca, 4)) e(etapa, n, prioridade)
),
etapas as (
    select referencia, rota_id,
           max(etapa) filter (where posicao = 1) as maior_etapa,
           max(n)     filter (where posicao = 1) as maior_n,
           max(etapa) filter (where posicao = 2) as segunda_etapa,
           max(n)     filter (where posicao = 2) as segunda_n
    from ordem
    group by referencia, rota_id
),
resposta as (
    select r.*,
           case when e.maior_n > 0 then e.maior_etapa end as maior_etapa,
           e.maior_n, e.segunda_n,
           case when r.gross >= {{ var('meta_gross') }} then 'dentro_do_esperado'
                when e.maior_n = 0 then 'sem_gps'
                else e.maior_etapa end as resposta,
           -- a segunda etapa só aparece quando a primeira explica menos da metade dos atrasos
           case when r.gross < {{ var('meta_gross') }} and e.maior_n < 0.5 * r.atrasos and e.segunda_n > 0
                then e.segunda_etapa end as segunda_resposta
    from resumo r
    join etapas e using (referencia, rota_id)
),
se_resolver as (
    -- viagens que entrariam no prazo se só a etapa principal voltasse ao normal (ou se o prazo cobrisse a meta)
    select j.referencia, j.rota_id,
           avg(case p.maior_etapa
                   when 'prazo'   then j.total_min <= greatest(p.tt_oficial_min, p.prazo_operacao_atual_min)
                   when 'saida'   then j.atraso_min - j.etapa_saida_min <= 0
                   when 'estrada' then j.atraso_min - j.etapa_estrada_min <= 0
                   when 'doca'    then j.atraso_min - coalesce(j.etapa_doca_min, 0) <= 0
                   else j.no_prazo end::int) as gross_se_resolver
    from janela j
    join resposta p using (referencia, rota_id)
    group by j.referencia, j.rota_id
),
prova as (
    select p.referencia, p.rota_id,
           count(*)                                             as viagens_prova,
           avg((v.total_min <= p.prazo_operacao_atual_min)::int) as cobertura_prova
    from resposta p
    join {{ ref('fct_viagem_etapa') }} v
      on v.rota_id = p.rota_id
     and v.data_operacao >= p.referencia
     and v.data_operacao < (p.referencia + interval '1 month')::date
    group by p.referencia, p.rota_id
)
select
    p.referencia,
    p.referencia = u.proxima as atual,
    p.rota_id,
    p.resposta,
    p.segunda_resposta,
    -- firme: a distância da meta e a vantagem da etapa principal são maiores que a variação normal do acaso
    case when abs(p.gross - {{ var('meta_gross') }})
                  >= sqrt({{ var('meta_gross') }} * (1 - {{ var('meta_gross') }}) / p.viagens)
              and (p.gross >= {{ var('meta_gross') }} or p.maior_n - p.segunda_n >= sqrt(p.maior_n + p.segunda_n))
         then 'firme' else 'provisória' end as firmeza,
    p.maior_etapa,
    p.viagens,
    p.atrasos,
    round(p.gross::numeric, 4)             as gross,
    round(s.gross_se_resolver::numeric, 4) as gross_se_resolver,
    p.atrasos_prazo, p.atrasos_saida, p.atrasos_estrada, p.atrasos_doca, p.atrasos_sem_gps,
    p.tt_oficial_min,
    p.prazo_operacao_atual_min::int as prazo_operacao_atual_min,
    p.prazo_viagem_normal_min::int  as prazo_viagem_normal_min,
    -- só sugere mexer no prazo quando ele é parte do problema: aumentar o resto esconderia a causa
    case when 'prazo' in (p.resposta, coalesce(p.segunda_resposta, ''))
         then greatest(p.prazo_operacao_atual_min, p.tt_oficial_min)::int end as prazo_sugerido_min,
    coalesce(t.viagens_prova, 0)         as viagens_prova,
    round(t.cobertura_prova::numeric, 4) as cobertura_prova
from resposta p
cross join ultima u
join se_resolver s using (referencia, rota_id)
left join prova t using (referencia, rota_id)
