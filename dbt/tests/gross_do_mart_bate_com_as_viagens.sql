-- O total da malha no mart tem de ser igual ao calculado viagem a viagem.
with m as (select sum(viagens) v, sum(viagens_no_prazo) p, sum(viagens_no_prazo_net) n from {{ ref('mart_gross_rota_dia') }}),
     f as (select count(*) v, count(*) filter (where no_prazo) p, count(*) filter (where no_prazo_net) n from {{ ref('fct_viagem') }})
select * from m, f where m.v <> f.v or m.p <> f.p or m.n <> f.n
