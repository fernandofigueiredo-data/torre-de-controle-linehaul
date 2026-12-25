-- Prazo Certo: a resposta mais recente de cada rota, com os 90 dias antes da última carga.
select
    rota_id                                  as "rota_id",
    referencia - 1                           as "ultimo_dia",
    upper(left(texto, 1)) || substr(texto, 2) as "Resposta",
    initcap(firmeza)                         as "Firmeza",
    viagens::int                             as "viagens",
    atrasos::int                             as "atrasos",
    round(gross_se_resolver * viagens)::int  as "no_prazo_se_resolver",
    tt_oficial_min::int                      as "prazo_hoje_min",
    prazo_sugerido_min                       as "prazo_sugerido_min"
from mart.mart_prazo_certo p
cross join lateral (
    select concat_ws(' e ', n1.nome, n2.nome) as texto
    from (values ('dentro_do_esperado', 'dentro do esperado'), ('prazo', 'prazo'), ('saida', 'saída'),
                 ('estrada', 'estrada'), ('doca', 'doca'), ('sem_gps', 'sem GPS')) n1(chave, nome)
    left join (values ('prazo', 'prazo'), ('saida', 'saída'), ('estrada', 'estrada'), ('doca', 'doca')) n2(chave, nome)
      on n2.chave = p.segunda_resposta
    where n1.chave = p.resposta
) t
where atual
order by rota_id
