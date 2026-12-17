# Torre de Controle Linehaul

Monitoramento de rotas de transferência (linehaul) de um centro de distribuição em Cravinhos/SP para 14 hubs de last mile no interior de SP e no Triângulo Mineiro.

O projeto responde às mesmas perguntas que um analista de monitoramento responde todo dia:

- Quais rotas estão abaixo da meta de GROSS (on-time bruto) e por quê?
- O TT (tempo de trânsito) oficial de cada rota é realista?
- Qual transportadora (3PL) sai atrasada, desvia do rotograma ou quebra mais?
- O que é atraso da operação e o que é evento externo (acidente, chuva)?

![GROSS por rota](saidas/figuras/01_gross_por_rota.png)

## O que é real e o que é simulado

Não existe dado público de viagens da Shopee nem de nenhuma transportadora. Por isso o projeto é um **gêmeo digital**: as viagens são simuladas, mas a malha e o ambiente são reais.

| Camada | Origem | Status |
|---|---|---|
| Estradas, distâncias e tempos | OpenStreetMap via OSRM | **Real** |
| Fluxo diário de caminhões na BR-050 | ANTT, praças de pedágio 2025 | **Real** |
| Acidentes nas rodovias (local, hora, gravidade) | ARTESP 2025 e PRF 2025 | **Real** |
| Chuva hora a hora | INMET, estações automáticas 2025 | **Real** |
| Feriados nacionais e estaduais | pacote `holidays` | **Real** |
| Localização do CD e dos hubs | pontos genéricos nas cidades | Hipótese |
| Transportadoras, placas, ondas de saída, docas | fictícios | **Simulado** |
| Viagens, horários, telemetria | gerados pelo simulador | **Simulado** |

As causas de atraso são **injetadas de propósito** e ficam guardadas num gabarito (`gabarito.parquet` e `gabarito_rotas.parquet`). A análise das semanas seguintes tenta reencontrar essas causas só com o que um sistema real (TMS e rastreador) mostraria, e o gabarito diz se acertou.

![Tempos por rota](saidas/figuras/02_tempos_por_rota.png)

## Causas injetadas (o gabarito)

| Causa | Quem é afetado | O que a análise deveria encontrar |
|---|---|---|
| Saída atrasada | transportadora LH-B | pontualidade de saída do CD abaixo das demais |
| TT mal calibrado | rotas Franca e Araraquara | tempo real acima do TT oficial mesmo sem parada |
| Desvio de rotograma | transportadora LH-C | km acima do rotograma e paradas fora da via |
| Acidente na via | todas, em acidentes reais ARTESP/PRF | paradas longas no local e horário do acidente (candidatas a expurgo) |
| Retenção fiscal | rotas Uberaba e Uberlândia (MG) | parada perto da divisa SP-MG em cerca de 15% das viagens |
| Fila de descarga | hub Ribeirão Preto Sul (1 doca) | caminhão esperando no hub antes de descarregar |
| Quebra de veículo | transportadora LH-D, 3 placas | paradas longas aleatórias, concentradas em poucas placas |

Os sinais reais também entram: chuva forte aumenta o tempo de trânsito, o fluxo de caminhões da ANTT pesa no trânsito de cada dia, e as datas de campanha (1.1, 2.2… 12.12 e Black Friday) aumentam o volume e o atraso de saída.

![Sinais reais e GROSS diário](saidas/figuras/03_sinais_reais_e_gross.png)

## Resultado da semana 1

- 14.988 viagens em 2025 (cerca de 41 por dia), 395 mil pings de GPS a cada 5 minutos.
- GROSS da malha: **90,5%**. Três rotas críticas abaixo de 88% (Franca, Uberaba, Araraquara) e duas ofensoras entre 88% e 90% (Ribeirão Preto Sul, Jardinópolis).
- 8 verificações automáticas passando (`tests/`): cronologia dos horários, soma das causas fechando com o atraso, doca nunca com mais caminhões que portas, pings sobre a rota.

![Mapa da malha](saidas/figuras/04_mapa_malha.png)

## Semana 2: banco na nuvem e modelagem em dbt

```
parquet simulado ─► linehaul.carga ─► Neon (PostgreSQL)
                                       raw ─► staging ─► mart ─► Power BI
                                              (dbt: 22 modelos, 55 testes)
GitHub Actions, todo dia 06:00: carga do próximo dia + dbt build
```

**Schemas no banco**

| Schema | O que tem | Quem vê |
|---|---|---|
| `raw` | O que o TMS e o rastreador mandariam: `viagem`, `telemetria`, mais dimensões e dados públicos (`acidente`, `chuva_rota_hora`, `antt_indice`, `posto_fiscal`, `rota_ponto`) | carga |
| `staging` | Limpeza de nomes e tipos; paradas detectadas e chegada pelo GPS | dbt |
| `mart` | `fct_viagem`, `fct_parada`, `fct_telemetria`, `mart_gross_rota_dia`, `dim_*` | Power BI |
| `gabarito` | As causas injetadas | só a conferência; o painel não lê |

**O que o SQL descobre sozinho, só com TMS + GPS**

- **Chegada ao hub:** primeiro ping dentro de 500 m do hub, interpolado com o ping anterior. Se o sinal caiu na chegada, a hora é projetada pela velocidade do último ping.
- **Paradas na via:** sequências de pings que andaram menos de 150 m, com 10 min ou mais. Cada parada é classificada pelo lugar:
  - perto do posto fiscal da divisa: retenção fiscal;
  - perto de um acidente real registrado no mesmo trecho e horário: incidente na via;
  - a mais de 500 m do rotograma: fora da rota;
  - nenhum dos casos acima: parada não prevista.
- **Atraso decomposto em parcelas que somam o atraso:** saída atrasada + paradas + (tempo em movimento − TT oficial) + fila no hub.
- **NET:** a viagem conta como no prazo se o atraso for menor que o tempo parado em acidente registrado. É o expurgo.

**Conferência contra o gabarito** (jan a out de 2025, 11.324 viagens)

| Item | Resultado |
|---|---|
| GROSS calculado no dbt | 90,88%, igual ao gabarito |
| Erro médio da chegada pelo GPS | 0,9 min |
| Paradas de retenção fiscal / fora da rota / não prevista achadas | 177 de 178 / 197 de 198 / 113 de 113 |
| Paradas em acidente achadas | 161 de 164 |
| Erro médio da duração de cada parada | 1,7 a 2,4 min |
| Causa provável igual à causa injetada | 96,8% dos 1.033 atrasos |

### Rodar o banco

1. Copie `.env.exemplo` para `.env` e cole a URL do Neon em `DB_URL`. Para o dbt, use o host direto, sem `-pooler`.
2. Carga inicial (jan a set de 2025) e modelos:

```bash
uv run python -m linehaul.carga referencia
uv run python -m linehaul.carga dias --ate 2025-09-30
uv run python -m linehaul.rodar_dbt build
```

3. Rotina diária: `uv run python -m linehaul.carga proximo-dia` carrega o dia seguinte ao último já carregado. A carga é idempotente: apaga o dia e regrava. O GitHub Actions ([rotina-diaria.yml](.github/workflows/rotina-diaria.yml)) roda isso todo dia às 06:00 com o segredo `DB_URL`. Com a carga inicial até setembro, a rotina "vive" outubro a dezembro de 2025, incluindo Black Friday e 12.12.

O `linehaul.rodar_dbt` lê a `DB_URL` e passa a conexão ao dbt por variáveis de ambiente; a senha não fica em nenhum arquivo do repositório.

## Como rodar

Requer [uv](https://docs.astral.sh/uv/) e Python 3.12.

```bash
uv sync
uv run python -m linehaul.malha            # rotas reais no OSRM (servidor público)
uv run python -m linehaul.coleta baixar    # ANTT, PRF, ARTESP, INMET (~400 MB em dados/brutos)
uv run python -m linehaul.coleta processar # tabelas de referência em saidas/referencia
uv run python -m linehaul.simulacao        # viagens, gabarito e telemetria em saidas/simulado
uv run python -m linehaul.figuras          # gráficos de calibração em saidas/figuras
uv run pytest -q
```

A simulação usa semente fixa (`config/malha.yaml`), então o mesmo comando gera os mesmos dados. Todos os parâmetros (pesos de transportadora, probabilidades das falhas, ondas, docas) estão nesse arquivo.

Para não depender do servidor público do OSRM, é possível subir um OSRM local com Docker e apontar `OSRM_URL` para ele.

## Estrutura

```
config/malha.yaml          parâmetros da malha e das falhas
src/linehaul/malha.py      rotas OSRM (principal e alternativa)
src/linehaul/coleta.py     download e tratamento das fontes públicas
src/linehaul/simulacao.py  gerador de viagens, fila de doca e gabarito
src/linehaul/telemetria.py pings de GPS ao longo da rota
src/linehaul/figuras.py    gráficos de calibração
src/linehaul/carga.py      carga no PostgreSQL (raw e gabarito)
src/linehaul/rodar_dbt.py  roda o dbt com a conexão do .env
dbt/                       modelos staging e mart, testes e macros (haversine em SQL puro)
.github/workflows/         rotina diária
dados/brutos/              arquivos baixados (fora do git; MANIFESTO.json tem URL, licença e sha256)
saidas/referencia/         dados reais tratados
saidas/simulado/           viagens.parquet (visão do TMS), telemetria.parquet, gabarito
```

## Fontes e licenças

- **OpenStreetMap** via OSRM: © colaboradores do OpenStreetMap, ODbL.
- **ANTT**: volume de tráfego por praça de pedágio 2025, Portal de Dados Abertos da ANTT.
- **PRF**: acidentes agrupados por ocorrência 2025, dados abertos da PRF.
- **ARTESP**: acidentes nas rodovias concedidas de SP 2025, Portal de Dados Abertos da ARTESP.
- **INMET**: dados históricos das estações automáticas 2025.

As URLs exatas, datas de download e hashes estão em `dados/brutos/MANIFESTO.json`.

## Próximas semanas

3. Painel em Power BI: visão da malha, ofensores 90/88, detalhe de rota, scorecard de 3PL, alerta de veículo parado.
4. Três deep dives (fila de descarga, TT curto, retenção fiscal em MG) e recalibração do TT por rota.
5. Planos de ação em Google Sheets carregados pelo Actions, medição antes/depois e book semanal.

**Aviso:** projeto de portfólio, sem vínculo com a Shopee. Transportadoras, placas e viagens são fictícias.
