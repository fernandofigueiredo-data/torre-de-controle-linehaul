-- Prazo + saída + estrada + doca têm de dar o atraso, e toda viagem atrasada com GPS precisa de uma etapa positiva.
select *
from {{ ref('fct_viagem_etapa') }}
where abs(etapa_prazo_min + etapa_saida_min + etapa_estrada_min + etapa_doca_min - atraso_min) > 0.01
   or (not no_prazo and etapa_prazo_min is not null
       and greatest(etapa_prazo_min, etapa_saida_min, etapa_estrada_min, etapa_doca_min) <= 0)
   or no_prazo <> (atraso_min <= 0)
