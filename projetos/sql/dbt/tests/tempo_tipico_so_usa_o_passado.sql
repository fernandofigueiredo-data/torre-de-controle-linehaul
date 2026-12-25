-- O tempo típico de cada viagem tem de ser a mediana das viagens anteriores da rota, sem o próprio dia nem o futuro.
with esperado as (
    select v.viagem_id, v.movimento_tipico_rota_min, v.tipico_sem_historico, v.tt_oficial_min,
           p.viagens, p.mediana
    from {{ ref('fct_viagem') }} v
    cross join lateral (
        select count(h.movimento_min) as viagens,
               percentile_cont(0.5) within group (order by h.movimento_min) as mediana
        from {{ ref('fct_viagem') }} h
        where h.rota_id = v.rota_id
          and h.data_operacao between v.data_operacao - {{ var('tipico_dias') }} and v.data_operacao - 1
    ) p
    where v.viagem_id like '%7'  -- amostra de uma em cada dez, para o teste ser rápido
)
select * from esperado
where tipico_sem_historico <> (viagens < {{ var('tipico_min_viagens') }})
   or abs(movimento_tipico_rota_min
          - case when viagens < {{ var('tipico_min_viagens') }} then tt_oficial_min else mediana end) > 0.11
