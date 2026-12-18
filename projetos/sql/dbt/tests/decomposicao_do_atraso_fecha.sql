-- As parcelas somam o atraso (tolerância de arredondamento).
select viagem_id, atraso_min
from {{ ref('fct_viagem') }}
where chegada_hub_gps is not null
  and abs(atraso_min - (saida_atraso_min + parada_fiscal_min + parada_incidente_min + parada_fora_rota_min
                        + parada_nao_prevista_min + excesso_movimento_min + fila_min)) > 0.5
