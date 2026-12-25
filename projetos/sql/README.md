# Modelo de dados em SQL: dbt no PostgreSQL

## Resumo

24 modelos que partem do que um sistema de transporte e um rastreador mandariam e chegam às tabelas do painel. O SQL descobre sozinho a hora de chegada, as paradas e a causa provável de cada atraso.

## Objetivos

- Estimar a chegada ao hub pelo GPS, mesmo quando o sinal cai
- Detectar paradas e classificá-las pelo lugar onde aconteceram
- Dividir cada atraso em parcelas que somam o total
- Barrar a publicação quando um teste falha

## Principais resultados

| Conferência contra o gabarito (jan a out, 11.324 viagens) | Resultado |
|---|---|
| Causa provável igual à injetada | 96,1% dos 1.033 atrasos |
| Erro médio da chegada pelo GPS | 0,9 minuto |
| Paradas achadas: fiscal / fora da rota / não prevista | 177 de 178 / 197 de 198 / 113 de 113 |
| Paradas em acidente achadas | 161 de 164 |
| Erro médio da duração de cada parada | 1,7 a 2,4 minutos |

## Como o SQL chega lá

- **Chegada:** primeiro sinal a menos de 500 m do hub, ajustado com o sinal anterior. Se o GPS caiu na chegada, a hora é projetada pela última velocidade.
- **Parada:** sinais seguidos que andaram menos de 150 m, por 10 minutos ou mais. O lugar define o tipo: posto fiscal, acidente registrado, fora da rota (mais de 500 m) ou não prevista.
- **Parcelas do atraso:** saída atrasada + paradas + movimento além do TT + fila no hub.
- **Tempo típico da rota:** mediana do tempo em movimento nos 90 dias anteriores, sem o próprio dia. Com menos de 10 viagens de histórico, a referência é o TT oficial (`tipico_sem_historico`).
- **Prazo Certo:** a viagem normal sai até 10 minutos depois, não para na via e espera até 10 minutos no hub. O que ela ainda passa do TT é do prazo; o resto é da saída, da estrada ou da doca. As quatro parcelas somam o atraso (`fct_viagem_etapa`). `mart_prazo_certo` dá uma resposta por rota no dia 1º de cada mês e na data mais recente (`atual`), sempre com os 90 dias anteriores.
- **NET:** a viagem conta como no prazo se o atraso for menor que o tempo parado em acidente registrado.

Esses limites foram testados contra o gabarito: veja [E se os limites fossem outros?](../../README.md#e-se-os-limites-fossem-outros)

## Camadas

| Schema | O que tem | Quem usa |
|---|---|---|
| `raw` | viagens, GPS e dados públicos, como chegam | carga |
| `staging` | nomes e tipos limpos; paradas e chegada detectadas | dbt |
| `mart` | `fct_viagem`, `fct_parada`, `fct_viagem_etapa`, `fct_telemetria`, `mart_gross_rota_dia`, `mart_prazo_certo`, `dim_*` | painel |
| `gabarito` | as causas injetadas | só a conferência |

## Arquivos

| Arquivo ou pasta | Descrição |
|---|---|
| [`analises/01_gross_por_rota.sql`](analises/01_gross_por_rota.sql) | quais rotas estão abaixo da meta |
| [`analises/02_causa_por_rota.sql`](analises/02_causa_por_rota.sql) | por que cada rota atrasa |
| [`analises/03_folga_do_tt.sql`](analises/03_folga_do_tt.sql) | quanto mudaria com um prazo maior |
| [`analises/04_scorecard_3pl.sql`](analises/04_scorecard_3pl.sql) | saída, desvio e paradas por transportadora |
| [`analises/05_custo_horas_paradas.sql`](analises/05_custo_horas_paradas.sql) | horas paradas e custo estimado por rota |
| [`analises/06_prazo_certo.sql`](analises/06_prazo_certo.sql) | se o problema da rota é prazo, saída, estrada ou doca |
| `dbt/models/` | staging, intermediate e marts |
| `dbt/tests/` | regras de negócio: parcelas somam o atraso, NET nunca abaixo do GROSS, tempo típico e Prazo Certo só com o passado, etapas somam o atraso, nenhum dia faltando |
| `dbt/macros/` · `dbt/seeds/` | distância em SQL puro e postos fiscais |

## Como executar

Na raiz do projeto, com a `DB_URL` no `.env`. Para o dbt, use o host direto do Neon, sem `-pooler`.

```bash
uv run python -m linehaul.carga referencia
```

```bash
uv run python -m linehaul.carga dias --ate 2025-09-30
```

```bash
uv run python -m linehaul.rodar_dbt build
```

Para avançar um dia, como a rotina diária faz:

```bash
uv run python -m linehaul.carga proximo-dia
```

A carga apaga e regrava o dia, então rodar duas vezes não duplica.

## Tecnologias

![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?style=flat&logo=postgresql&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-FF694B?style=flat&logo=dbt&logoColor=white)

- PostgreSQL no Neon, sem extensões
- dbt com 24 modelos, 45 testes e 1 seed
- Funções de janela, CTEs, percentis e detecção de sequências

## Fonte dos dados

Viagens simuladas em [`projetos/python/`](../python/) sobre dados públicos de 2025.
