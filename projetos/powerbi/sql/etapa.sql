-- Atrasos de cada rota por etapa, na mesma janela da resposta do Prazo Certo.
select
    p.rota_id                          as "rota_id",
    e.etapa                            as "Etapa",
    e.n::int                           as "atrasos"
from mart.mart_prazo_certo p
cross join lateral (values ('Prazo', p.atrasos_prazo), ('Saída', p.atrasos_saida),
                           ('Estrada', p.atrasos_estrada), ('Doca', p.atrasos_doca)) e(etapa, n)
where p.atual and e.n > 0
order by 1, 2
