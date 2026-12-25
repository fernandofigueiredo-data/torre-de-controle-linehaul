-- Pergunta 6: o problema de cada rota é o prazo, a saída, a estrada ou a doca?
-- Lê os 90 dias antes da última carga. "Se resolver" supõe que só a etapa principal volte ao normal.
select
    r.hub_nome                                            as rota,
    p.resposta || coalesce(' e ' || p.segunda_resposta, '') as resposta,
    p.firmeza,
    p.viagens,
    p.atrasos,
    round(100.0 * (p.viagens - p.atrasos) / p.viagens, 1) as gross_pct,
    p.maior_etapa,
    round(100.0 * round(p.gross_se_resolver * p.viagens) / p.viagens, 1) as gross_se_resolver_pct,
    p.tt_oficial_min                                      as prazo_hoje_min,
    p.prazo_sugerido_min,
    p.prazo_operacao_atual_min,
    p.prazo_viagem_normal_min
from mart.mart_prazo_certo p
join mart.dim_rota r using (rota_id)
where p.atual
order by p.gross;
