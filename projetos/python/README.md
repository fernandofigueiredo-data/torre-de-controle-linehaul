# Simulador e coleta em Python

## Resumo

Gera um ano de viagens de caminhão entre Cravinhos/SP e 14 hubs, sobre estradas, acidentes, chuva e tráfego reais. Sete causas de atraso são injetadas de propósito e guardadas num gabarito, que depois serve para conferir a análise.

## Objetivos

- Baixar e tratar cinco fontes públicas, com registro de URL, data e hash
- Simular horários, fila de doca e sinais de GPS a cada 5 minutos
- Guardar a causa verdadeira de cada atraso, separada do que a análise pode ver
- Carregar o banco um dia por vez, sem duplicar

## Principais resultados

- 14.988 viagens em 2025 (cerca de 41 por dia) e 395 mil sinais de GPS.
- GROSS do ano: 90,5%.
- 27 testes automáticos: cenário sem ação igual ao original, ordem dos horários, soma das causas igual ao atraso, doca nunca com mais caminhões que vagas, placa nunca em duas viagens ao mesmo tempo, GPS sobre a rota, plano de ação certo para cada causa.

![Mapa da malha](../../saidas/figuras/04_mapa_malha.png)

## Antes e depois das ações

`cenarios.py` refaz as mesmas viagens com cada ação aplicada. Os sorteios são reaproveitados, então a diferença vem só da ação. O efeito segue adiante: quem sai antes pega outro trânsito, outros acidentes e outra fila. O resultado está no [README principal](../../README.md#antes-e-depois-das-ações) e em `saidas/cenarios/`.

Leva cerca de 4 minutos, porque repete a conta com 30 outros sorteios:

```bash
uv run python -m linehaul.cenarios
```

## Teste dos limites

`limites.py` troca um limite da análise por vez, roda o dbt de novo e compara com o gabarito. Usa um PostgreSQL temporário nesta máquina, nunca o banco do projeto. Leva cerca de 1 minuto. O resultado está no [README principal](../../README.md#e-se-os-limites-fossem-outros).

```bash
uv run python -m linehaul.limites
```

## Conferência do Prazo Certo

`prazo_certo.py` compara as respostas do dbt com o gabarito em julho a setembro, meses que a regra não viu. Também usa um banco temporário e leva menos de 1 minuto. O resultado está no [README principal](../../README.md#prazo-certo-onde-está-o-problema-de-cada-rota).

```bash
uv run python -m linehaul.prazo_certo
```

## Relatório semanal

`relatorio_semanal.py` resume a última semana carregada: resultado, horas paradas, rotas abaixo da meta, causa, ação e com quem falar. O plano usa 4 semanas, porque uma semana tem poucas viagens por rota. Roda toda segunda no GitHub Actions. [Ver exemplo](../../saidas/relatorio_semanal/2025-09-28.md).

```bash
uv run python -m linehaul.relatorio_semanal --ate 2025-09-28
```

## Limpeza de dados em pandas

O notebook [`limpeza_acidentes.ipynb`](notebooks/limpeza_acidentes.ipynb) limpa a base real de acidentes da ARTESP com pandas básico: 44.059 linhas, 53 colunas. Ele mostra cada problema, a decisão e o motivo.

- Vazios escritos como `NÃO INFORMADO`, que o pandas não reconhecia
- 26 registros repetidos, que só aparecem ao comparar dia, hora, concessionária e número
- 418 causas que eram só um número, sem explicação no arquivo
- Textos com duas grafias, data em formato de texto e uma posição no meio do oceano

É um estudo à parte: o simulador usa a própria rotina de tratamento, em `coleta.py`. Os registros repetidos ficam entre a capital e o litoral, fora da região das rotas, e não afetam os resultados do projeto.

## Melhorou sozinho?

O notebook [`melhorou_sozinho.ipynb`](notebooks/melhorou_sozinho.ipynb) mede quanto as 3 piores rotas do mês sobem no mês seguinte sem nenhuma ação: 2,3 pontos. Usa só os arquivos de `saidas/simulado/`, sem banco. O resultado está no [README principal](../../README.md#melhorou-sozinho).

```bash
uv run --with jupyterlab jupyter lab projetos/python/notebooks/melhorou_sozinho.ipynb
```

## Causas injetadas

| Causa | Quem é afetado | O que a análise deveria encontrar |
|---|---|---|
| Saída atrasada | Expresso Planalto (LH-B) | pontualidade de saída abaixo das demais |
| TT mal calibrado | rotas Franca e Araraquara | pouca folga entre a viagem típica e o prazo |
| Desvio de rota | TransCerrado (LH-C) | paradas fora da via |
| Acidente na via | todas, em acidentes reais | paradas longas no local e horário do acidente |
| Retenção fiscal | Uberaba e Uberlândia (MG) | parada perto da divisa SP-MG em cerca de 15% das viagens |
| Fila de descarga | hub Ribeirão Preto Sul (1 doca) | caminhão esperando no hub |
| Quebra de veículo | Via Paulista Cargas (LH-D), 3 placas | paradas longas concentradas em poucas placas |

Uma placa só sai de novo depois de descarregar e voltar ao CD. A volta não é simulada: supõe-se que dure o tempo base da rota.

Chuva forte, fluxo de caminhões e datas de campanha (de 1.1 a 12.12 e Black Friday) também mudam o tempo e o volume.

## Arquivos

| Arquivo | Descrição |
|---|---|
| `notebooks/limpeza_acidentes.ipynb` | limpeza da base de acidentes em pandas básico |
| `src/linehaul/pagina_exemplo.py` | gera o exemplo da [página Prazo Certo](../pagina/) |
| `notebooks/melhorou_sozinho.ipynb` | quanto as piores rotas sobem sem nenhuma ação |
| `src/linehaul/malha.py` | rotas reais no OSRM, principal e alternativa |
| `src/linehaul/coleta.py` | download e tratamento das fontes públicas |
| `src/linehaul/simulacao.py` | viagens, fila de doca e gabarito |
| `src/linehaul/cenarios.py` | antes e depois das ações, com as mesmas viagens |
| `src/linehaul/limites.py` | testa outros limites contra o gabarito |
| `src/linehaul/prazo_certo.py` | confere o Prazo Certo com o gabarito |
| `src/linehaul/relatorio_semanal.py` | relatório da semana com planos de ação |
| `src/linehaul/telemetria.py` | sinais de GPS ao longo da rota |
| `src/linehaul/carga.py` | carga no PostgreSQL |
| `src/linehaul/rodar_dbt.py` | roda o dbt com a conexão do `.env`, sem gravar a senha |
| `src/linehaul/figuras.py` | gráficos de calibração |
| `tests/` | testes do simulador |

Os parâmetros ficam em [`config/malha.yaml`](../../config/malha.yaml). A semente é fixa: o mesmo comando gera os mesmos dados.

## Como executar

Na raiz do projeto. Os resultados já estão em `saidas/`, então isto só é preciso para refazer tudo.

```bash
uv run python -m linehaul.malha
```

```bash
uv run python -m linehaul.coleta baixar
```

```bash
uv run python -m linehaul.coleta processar
```

```bash
uv run python -m linehaul.simulacao
```

```bash
uv run pytest -q
```

Para abrir o notebook de limpeza (precisa do arquivo da ARTESP, que vem no `baixar`):

```bash
uv run --with jupyterlab jupyter lab projetos/python/notebooks/limpeza_acidentes.ipynb
```

O download tem cerca de 400 MB. Para não depender do servidor público do OSRM, aponte `OSRM_URL` para um OSRM local.

## Tecnologias

![Python](https://img.shields.io/badge/Python-3776AB?style=flat&logo=python&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-150458?style=flat&logo=pandas&logoColor=white)

- Python 3.12, pandas, NumPy e Shapely
- OSRM para as rotas; `holidays` para os feriados
- pytest; uv com dependências travadas

## Fonte dos dados

OpenStreetMap (© colaboradores, ODbL), ANTT, PRF, ARTESP e INMET, todos de 2025. URLs, datas e hashes em [`MANIFESTO.json`](../../dados/brutos/MANIFESTO.json).
