# Torre de Controle Linehaul · quais rotas atrasam, e por quê

[![CI](https://github.com/fernandofigueiredo-data/torre-de-controle-linehaul/actions/workflows/ci.yml/badge.svg)](https://github.com/fernandofigueiredo-data/torre-de-controle-linehaul/actions/workflows/ci.yml)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?style=flat&logo=postgresql&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-FF694B?style=flat&logo=dbt&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=flat&logo=python&logoColor=white)
![Power BI](https://img.shields.io/badge/Power%20BI-F2C811?style=flat&logo=powerbi&logoColor=black)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-0077B5?style=flat&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/fernandofigueiredoalves)
[![Apresentação](https://img.shields.io/badge/apresentação-PDF-EE4D2D?style=flat)](docs/apresentacao/torre-de-controle-linehaul.pdf)

> De 14 rotas de caminhão, quatro não cumprem a meta de 90% de viagens no prazo. Este projeto mostra quais são, por que atrasam e o que corrigir primeiro: 11.244 viagens modeladas em dbt no PostgreSQL, num painel Power BI de seis páginas e numa apresentação de 9 slides.

**As viagens são simuladas. Estradas, acidentes, chuva e tráfego são dados públicos reais.** Não há vínculo com a Shopee nem com qualquer transportadora.

**English summary.** A digital twin of a middle-mile trucking network (one distribution center, 14 hubs in Brazil). Trips are simulated on top of real roads, accidents, rainfall and truck traffic; dbt models on PostgreSQL then rebuild arrivals, stops and delay causes from GPS pings alone. Four of 14 routes miss the 90% on-time target. Adding 10 minutes to the promised transit time would bring two of them back above target; the other two need action on tax inspections and dock queues. Because the delay causes were injected on purpose, the diagnosis can be scored: it matches the true cause in 96.1% of late trips, in this simulated setting with a GPS ping every 5 minutes.

---

## Sobre este projeto

Linehaul é a viagem entre o centro de distribuição e os hubs que fazem a entrega final. Se o caminhão chega tarde, a entrega do dia fica em risco. Quem monitora essa operação precisa responder todo dia: quais rotas estão fora da meta, o que causou cada atraso e com quem falar.

Não existe dado público de viagens desse tipo. Por isso o projeto é um **gêmeo digital**: um simulador gera as viagens sobre estradas reais e injeta defeitos conhecidos, guardados num gabarito. A análise lê só o que uma empresa teria (horários e GPS) e tenta reencontrar os defeitos. No fim, o gabarito diz se ela acertou.

## Principais resultados

Janeiro a setembro de 2025. GROSS é a parcela de viagens que começaram a descarregar até o horário planejado.

| Pergunta | Resposta | Onde |
|---|---|---|
| **Quais rotas estão abaixo da meta de 90%?** | Franca (83,4%), Uberaba (85,3%), Araraquara (87,7%) e Ribeirão Preto Sul (88,2%). A malha faz 90,9% e esconde as quatro. | [consulta](projetos/sql/analises/01_gross_por_rota.sql) · painel, páginas 1 e 2 |
| **Por que elas atrasam?** | Não é um problema só. Ribeirão Preto Sul: 74% dos atrasos são fila no hub. Uberaba: 65% são retenção fiscal. Araraquara: 54% são trânsito ou prazo curto. Franca divide entre prazo curto (35%) e desvio de rota (31%). | [consulta](projetos/sql/analises/02_causa_por_rota.sql) · painel, página 3 |
| **O tempo prometido (TT) é realista?** | Cabe na viagem típica, mas com pouca folga em Franca e Araraquara: 22 minutos. Com 10 a mais, elas iriam a 91,8% e 96,7%. Uberaba ficaria em 89,8%. | [consulta](projetos/sql/analises/03_folga_do_tt.sql) · painel, página 3 |
| **Qual transportadora precisa de plano de ação?** | Expresso Planalto: só 74,6% das viagens saem no horário, contra 87% a 89% das outras. A Via Paulista se destaca em paradas não previstas e a TransCerrado em desvio de rota. | [consulta](projetos/sql/analises/04_scorecard_3pl.sql) · painel, página 4 |
| **O que é culpa de evento externo?** | Pouco: descontar acidente na via sobe o resultado de 90,9% para 91,7%. | painel, página 1 |

**Cuidado ao comparar transportadoras.** Em 12 das 14 rotas só uma transportadora opera, então o resultado dela se mistura com o da rota. A comparação justa só existe em duas:

| Rota | Transportadora | Viagens | Saída no horário | GROSS |
|---|---|---|---|---|
| Ribeirão Preto Norte | Expresso Planalto | 640 | 73,4% | 86,9% |
| | Rota Norte Log | 1.290 | 90,2% | 96,8% |
| Ribeirão Preto Sul | Via Paulista Cargas | 710 | 87,0% | 85,2% |
| | Rota Norte Log | 685 | 88,2% | 91,2% |

O atraso de saída da Expresso Planalto se confirma na mesma rota. Já o desvio da TransCerrado não tem comparação: ela é a única em todas as rotas que faz.

![Viagens no prazo por rota: quatro abaixo da meta de 90%](docs/apresentacao/img/q1-meta.png)

> **Slides e gráficos ainda são da versão anterior.** O painel já está atualizado. A correção do tempo típico mudou a causa de 11 dos 1.163 atrasos até outubro. Por isso eles diferem em até 2 pontos nas causas de algumas rotas (5 a 6 pontos em Bebedouro e Uberlândia, que têm poucos atrasos), nas placas e no acerto do diagnóstico. Prazos, metas e custos não mudaram.

## Recomendações

1. **Rever o TT de Franca e Araraquara: 10 minutos a mais.** O GROSS da malha iria de 90,9% para 92,7%. Isso corrige o prazo, não a estrada: meça com o TT antigo e o novo, para não confundir régua com melhora.
2. **Plano de saída com a Expresso Planalto.** Alvo de 87%, o menor resultado das outras quatro.
3. **Escalonar as chegadas em Ribeirão Preto Sul**, que tem uma doca só.
4. **Conferir documentos antes da saída para Uberaba** e tratar o desvio de rota com a TransCerrado, responsável por toda a rota de Franca.

As ações foram testadas no simulador, na seção a seguir. Nenhuma foi aplicada numa operação real.

![Viagens no prazo hoje e com TT 10 minutos maior](docs/apresentacao/img/q3-tempo-prometido.png)

## Prazo Certo: onde está o problema de cada rota?

Para cada rota, uma resposta: **prazo, saída, estrada, doca** ou "dentro do esperado". Cada atraso é dividido entre as quatro etapas, e a etapa com mais atrasos dá a resposta. A conta usa os 90 dias antes da última carga (julho a setembro de 2025).

| Rota | No prazo | Resposta | Firmeza | Se só isso for resolvido |
|---|---|---|---|---|
| Franca | 82,1% | estrada e prazo | provisória | 87,7% resolvendo só a estrada |
| Uberaba | 85,8% | estrada | firme | 98,4% |
| Araraquara | 87,8% | prazo: de 115 para 120 min | firme | 94,9% |
| Jardinópolis | 89,1% | saída | provisória | 97,8% |
| Barretos | 89,2% | estrada | provisória | 96,2% |
| Outras nove | 91,0% a 96,8% | dentro do esperado | 6 firmes, 3 provisórias | |

- **Franca precisa das duas coisas.** Mesmo sem nenhuma parada na estrada, ela ficaria abaixo da meta. O prazo que cobre a operação de hoje é 140 minutos, não 130.
- **Prazo maior só é sugerido quando o prazo é parte do problema.** Em Uberaba, 15 minutos a mais também levariam à meta, mas esconderiam as paradas.
- **Ribeirão Preto Sul está no período geral abaixo da meta, mas aqui não.** Nos últimos 90 dias ela fez 91,3%, sem ação nenhuma. A resposta é provisória e a doca segue como a etapa com mais atrasos.
- **"Provisória"** quer dizer que a diferença cabe na variação normal do acaso. A resposta existe, mas pode mudar no mês seguinte.

**Ele acerta?** Defini a regra olhando só janeiro a junho e conferi em julho a setembro:

| Conferência | Resultado |
|---|---|
| Etapa com mais atrasos igual à do gabarito | 14 de 14 rotas |
| Atrasos colocados na etapa certa | 307 de 330 (93%) |
| Prazo calculado para cobrir 90% das viagens cobriu de 85% a 95% | 11 de 14 rotas |

As três fora da faixa: Bebedouro (81,9%), Araraquara (95,1%) e Ribeirão Preto Sul (95,5%). Só Bebedouro ficou aquém. Não mudei a regra depois de ver esse resultado. Como no diagnóstico por viagem, o acerto vale no simulador e é um teto: quem escreveu a regra conhecia os defeitos injetados.

[Ver consulta](projetos/sql/analises/06_prazo_certo.sql) · [respostas](saidas/prazo_certo/respostas.csv) · [conferência](saidas/prazo_certo/conferencia.csv) · painel, página 6

![Página Prazo Certo: resposta de cada rota, prazo sugerido e atrasos por etapa](projetos/powerbi/capturas/6-prazo-certo.png)

## Melhorou sozinho?

Escolher as 3 piores rotas do mês e **não fazer nada** já faz o resultado delas subir 2,3 pontos no mês seguinte (33 escolhas em 2025). Elas não melhoram: voltam ao normal delas, de 83,8% para 86,1%, com média de 86,0% nos outros meses. O acaso sozinho produz uma subida entre 1,4 e 4,2 pontos.

![As 3 piores do mês voltam ao normal sem nenhuma ação](saidas/figuras/06_melhorou_sozinho.png)

O gráfico usa as 30 escolhas que têm mês anterior e seguinte; por isso os valores mudam um pouco.

Por isso, um plano de ação deve ser comparado com pelo menos 3 meses da própria rota e com as rotas em que nada foi feito, nunca só com o mês ruim. [Ver notebook](projetos/python/notebooks/melhorou_sozinho.ipynb).

## Antes e depois das ações

Refiz as mesmas 11.244 viagens com as ações aplicadas. Trânsito, chuva, acidentes e tempo de descarga são os mesmos; só muda o que a ação muda. **O prazo prometido continua o atual**, então o ganho abaixo vem da operação.

| Ação | Hipótese | Atrasos | GROSS da malha | Ganho |
|---|---|---|---|---|
| Nenhuma (hoje) | | 1.022 | 90,9% | |
| Saída da Expresso Planalto | sai no ritmo das outras: de 74,6% para 88,9% no horário | 880 | 92,2% | +1,3 ponto |
| Chegadas em Ribeirão Preto Sul | 60 minutos entre caminhões, não 30 | 888 | 92,1% | +1,2 ponto |
| Desvio de rota da TransCerrado | metade dos casos evitada | 969 | 91,4% | +0,5 ponto |
| Documentos de Uberaba | metade das retenções evitada | 995 | 91,2% | +0,2 ponto |
| **As quatro juntas** | | **666** | **94,1%** | **+3,2 pontos** |

![Quatro rotas fora da meta: hoje, com as ações e com o prazo maior](saidas/figuras/05_antes_e_depois.png)

- **Comece por duas ações:** a saída da Expresso Planalto e o intervalo em Ribeirão Preto Sul trazem a maior parte do ganho.
- **Franca e Araraquara precisam do prazo maior.** Só com as ações, ficam em 86,2% e 87,7%. Com 10 minutos a mais, passam da meta, e a malha chega a 95,8%.
- **Uberaba fica no limite,** com 90,0%. Se a ação evitar só 25% das retenções, a rota para em 87,5%.
- **O ganho típico é um pouco menor.** Repeti a conta com 30 outros sorteios: de 2,5 a 3,2 pontos, com 2,9 no caso do meio.

O teste mostra quanto cada ação vale **se atingir a meta dela**. Não prova que ela atinge, nem inclui custo. Em Ribeirão Preto Sul, o segundo caminhão também passa a ser prometido 30 minutos mais tarde.

## Quanto custam as horas paradas

De janeiro a setembro, os caminhões ficaram **689 horas parados**, cerca de **R$ 41,5 mil**. Conta como parado: retenção fiscal, acidente, desvio de rota, parada não prevista e espera no hub acima de 10 minutos.

| Rota | Horas paradas | Custo estimado | Principal motivo |
|---|---|---|---|
| Ribeirão Preto Sul | 183 | R$ 11,1 mil | fila no hub |
| São Carlos | 103 | R$ 6,2 mil | parada não prevista |
| Uberaba | 85 | R$ 5,1 mil | retenção fiscal |
| Uberlândia | 84 | R$ 5,1 mil | retenção fiscal |
| Franca | 53 | R$ 3,2 mil | desvio de rota |
| Outras nove | 181 | R$ 10,9 mil | |

São Carlos e Uberlândia batem a meta de prazo, mas estão entre as quatro que mais perdem horas. Olhar só o prazo esconde esse custo.

**É uma ordem de grandeza, não uma conta a pagar.** Usei R$ 2,41 por tonelada-hora, o [valor que a ANTT atualizou em abril de 2025](https://www.gov.br/antt/pt-br/assuntos/cargas/carga-descarga) para o tempo extra de carga e descarga, e uma carreta de 25 toneladas (hipótese). A lei só manda pagar depois de 5 horas de espera, e nenhuma viagem chegou a isso. O custo do atraso para o cliente não entra. [Ver consulta](projetos/sql/analises/05_custo_horas_paradas.sql).

## Dá para confiar no diagnóstico?

A vantagem de um gêmeo digital é poder corrigir a própria prova. Comparando a análise com o gabarito (janeiro a outubro, 11.324 viagens):

| Conferência | Resultado |
|---|---|
| Causa provável igual à causa injetada | 96,1% dos 1.033 atrasos |
| Erro médio da hora de chegada estimada pelo GPS | 0,9 minuto |
| Paradas por retenção fiscal encontradas | 177 de 178 |
| Painel contra SQL | 220 de 220 valores iguais |

**Leia essa taxa como um teto.** Ela mede o método neste ambiente simulado, e a análise procura quase as mesmas causas que o simulador injeta. Piorei só o GPS e refiz a conta (janeiro a março, 365 atrasos):

| Sinal de GPS | Acerto da causa |
|---|---|
| A cada 5 minutos, como no projeto | 95,3% |
| A cada 5 minutos, com 20% dos sinais perdidos | 90,4% |
| A cada 15 minutos | 77,5% |
| A cada 30 minutos | 69,9% |

Numa operação real ainda haveria causas que o modelo não conhece. Com 15 ou 30 minutos, um dos testes do dbt também falha, o que avisa que o sinal não basta.

**O tempo típico de cada rota usa só o passado:** a mediana dos 90 dias anteriores. Antes, usava o período inteiro, inclusive viagens futuras, e o acerto era 96,8%. A nova conta é mais honesta e não muda a causa de viagens antigas quando entra um dia novo.

### E se os limites fossem outros?

Três limites definem o que é parada e desvio. Troquei um de cada vez e conferi de novo com o gabarito (janeiro a setembro, 1.022 atrasos e 637 paradas reais de 10 minutos ou mais):

| Limite | Valor | Acerto da causa | Paradas achadas | Paradas curtas contadas a mais |
|---|---|---|---|---|
| **Usado no projeto** | 150 m, 10 min e 500 m | **96,3%** | **633** | **24** |
| Distância para contar como parado | 50 m | 96,1% | 633 | 22 |
| | 300 m | 96,5% | 633 | 28 |
| Duração mínima da parada | 15 min | 96,3% | 602 | 0 |
| | 20 min | 95,1% | 530 | 0 |
| Distância para contar como desvio | 250 m ou 1 km | 96,3% | 633 | 24 |
| | 2 km | 91,3% | 524 | 24 |

- **O diagnóstico não depende do número exato.** Só um limite de desvio de 2 km derruba o acerto.
- **Nenhuma parada foi inventada.** As 24 contadas a mais existiram, mas duraram entre 5 e 10 minutos. Com sinal a cada 5 minutos, a análise arredonda para 10.
- **A duração mínima é uma troca.** Com 15 minutos essas 24 somem, mas outras 31 paradas de 10 minutos ou mais deixam de ser vistas. Mantive 10.
- **A Expresso Planalto é a última com qualquer tolerância de saída:** 51,8% com 5 minutos, 74,6% com 10 e 85,4% com 15. As outras ficam entre 65% e 69%, 87% e 89%, 94% e 96%.

---

## Projetos

### 🐍 Simulador e coleta em Python
**Ferramentas:** Python, pandas, NumPy, Shapely, OSRM  
**Dados:** estradas do OpenStreetMap, acidentes da ARTESP e da PRF, chuva do INMET, pedágios da ANTT  
**Resultado principal:** 14.988 viagens e 395 mil sinais de GPS num ano, com sete causas de atraso injetadas e registradas num gabarito  
📁 [Ver projeto](projetos/python/)

---

### 🧹 Limpeza de dados em pandas
**Ferramentas:** Python, pandas, Jupyter  
**Dados:** 44.059 acidentes reais nas rodovias de São Paulo em 2025 (ARTESP)  
**Resultado principal:** vazios escondidos, 26 registros repetidos e 418 causas sem significado encontrados e tratados, com cada decisão explicada  
📁 [Ver notebook](projetos/python/notebooks/limpeza_acidentes.ipynb)

---

### 🗄️ Modelo de dados em SQL
**Ferramentas:** PostgreSQL (Neon), dbt, GitHub Actions  
**Dados:** 24 modelos e 45 testes, do dado bruto às tabelas do painel  
**Resultado principal:** chegada, paradas e causa de cada atraso reconstruídas só com horários e GPS  
📁 [Ver projeto](projetos/sql/)

---

### 📈 Painel Power BI
**Ferramentas:** Power BI, DAX, pbix-mcp (painel gerado por código)  
**Dados:** as tabelas finais do dbt, 11.244 viagens e 660 paradas  
**Resultado principal:** seis páginas, uma por pergunta, com 54 medidas e uma frase de leitura que muda com o filtro  
📁 [Ver projeto](projetos/powerbi/)

![Página Visão da malha: GROSS de 90,9%, com três rotas críticas e uma ofensora](projetos/powerbi/capturas/1-visao-da-malha.png)

---

### 📥 Página Prazo Certo
**Ferramentas:** HTML, CSS e JavaScript, sem dependências  
**Resultado principal:** solte uma planilha de viagens e veja a resposta de cada rota, sem cadastro; a planilha não sai do navegador. A conta é igual à do dbt nos 2.142 valores comparados  
🔗 [Abrir a página](https://fernandofigueiredo-data.github.io/torre-de-controle-linehaul/) · 📁 [Ver projeto](projetos/pagina/)

![Página Prazo Certo com o exemplo simulado](projetos/pagina/captura.jpg)

---

### 📑 Apresentação
**Ferramentas:** python-pptx, gráficos editáveis  
**Resultado principal:** as respostas e as ações em 9 slides, com números lidos do próprio painel  
📁 [PDF](docs/apresentacao/torre-de-controle-linehaul.pdf) · [`.pptx` editável](docs/apresentacao/torre-de-controle-linehaul.pptx)

[![Capa da apresentação](docs/apresentacao/img/capa.png)](docs/apresentacao/torre-de-controle-linehaul.pdf)

---

## Arquitetura

```mermaid
flowchart LR
    A[Dados públicos<br/>OSRM · ANTT · PRF · ARTESP · INMET] --> B[Simulador<br/>Python]
    B --> C[(PostgreSQL<br/>raw)]
    B -. causas injetadas .-> G[gabarito]
    C --> D[staging e intermediate<br/>dbt]
    D --> E[mart<br/>fct_viagem · fct_parada · dim_*]
    E --> F[Power BI] --> H[Apresentação]
    G -. só na conferência .-> E
    I[GitHub Actions] -. carga diária + dbt + testes .-> C
```

O painel nunca lê o gabarito.

## O que é real e o que é simulado

| Camada | Origem | Situação |
|---|---|---|
| Estradas, distâncias e tempos | OpenStreetMap via OSRM | Real |
| Fluxo de caminhões na BR-050 | ANTT, praças de pedágio 2025 | Real |
| Acidentes (local, hora, gravidade) | ARTESP e PRF 2025 | Real |
| Chuva hora a hora | INMET 2025 | Real |
| Posição do centro de distribuição e dos hubs | pontos genéricos nas cidades | Hipótese |
| Transportadoras, placas, horários e viagens | gerados pelo simulador | Simulado |

## Estrutura do repositório

```
torre-de-controle-linehaul/
│
├── README.md                     ← este arquivo
├── contexto.md                   ← objetivo, termos e decisões do projeto
├── pyproject.toml · uv.lock      ← dependências travadas
├── config/malha.yaml             ← rotas, prazos e defeitos injetados
│
├── projetos/
│   ├── python/                   ← coleta, simulador, carga e notebooks (README próprio)
│   ├── sql/                      ← projeto dbt e consultas de análise (README próprio)
│   ├── powerbi/                  ← painel, medidas, tema e conferência (README próprio)
│   └── pagina/                   ← página que lê uma planilha e responde por rota (README próprio)
│
├── docs/
│   ├── apresentacao/             ← 9 slides (PDF, .pptx e o script que os gera)
│   └── design-system/            ← cores, fontes e regras do painel e dos slides
│
├── dados/brutos/                 ← fora do git; o MANIFESTO.json tem URL e hash de cada arquivo
├── saidas/                       ← dados tratados, viagens simuladas e figuras
└── .github/workflows/            ← ci.yml · rotina-diaria.yml · relatorio-semanal.yml · publicar-pagina.yml
```

## Como executar

Requer [uv](https://docs.astral.sh/uv/) e um PostgreSQL (o projeto usa o plano gratuito do [Neon](https://neon.com)). Os dados simulados já estão no repositório.

```bash
uv sync
```

```bash
uv run pytest -q
```

Para montar o banco, copie `.env.exemplo` para `.env`, preencha a `DB_URL` e rode, nesta ordem:

```bash
uv run python -m linehaul.carga referencia
```

```bash
uv run python -m linehaul.carga dias --ate 2025-09-30
```

```bash
uv run python -m linehaul.rodar_dbt build
```

Detalhes em [`projetos/sql/`](projetos/sql/), [`projetos/python/`](projetos/python/) e [`projetos/powerbi/`](projetos/powerbi/).

## Automação

| Rotina | Quando | O que faz |
|---|---|---|
| [`ci.yml`](.github/workflows/ci.yml) | cada pull request | monta o banco do zero num PostgreSQL temporário, com os modelos e os testes |
| [`rotina-diaria.yml`](.github/workflows/rotina-diaria.yml) | todo dia, 06:00 | carrega o próximo dia simulado e roda o dbt; falha se um teste falhar |
| [`relatorio-semanal.yml`](.github/workflows/relatorio-semanal.yml) | toda segunda, 08:00 | resume a última semana carregada, com os planos de ação; fica na página da execução ([exemplo](saidas/relatorio_semanal/2025-09-28.md)) |
| [`publicar-pagina.yml`](.github/workflows/publicar-pagina.yml) | quando a página muda na `main` | confere se ela responde igual ao dbt e publica no GitHub Pages |

## Stack tecnológica

| Categoria | Ferramentas |
|---|---|
| Linguagens | SQL (PostgreSQL), Python 3.12, DAX |
| Banco | PostgreSQL no Neon |
| Modelagem e testes | dbt, pytest |
| Dados geográficos | OSRM, Shapely, distância calculada em SQL puro |
| Visualização | Power BI, matplotlib, python-pptx |
| Rotina | GitHub Actions |

## Limites

- **O antes e depois é simulado.** Parte de hipóteses de melhora e não considera custo.
- **O custo das horas paradas é uma referência.** Depende da capacidade suposta e de um valor criado para outra situação.
- **As viagens são simuladas.** Os resultados mostram o método, não o desempenho de uma empresa real.
- **Aumentar o TT é uma conta de prazo.** Supõe que a operação não muda.
- **Transportadoras rodam rotas diferentes.** O GROSS delas não é comparação direta; por isso o plano de ação olha a saída.
- **Quilometragem pelo GPS.** Com um sinal a cada 5 minutos, a distância medida fica abaixo da real. O desvio é medido pelas paradas a mais de 500 m da rota.

## Contato

- ✉️ E-mail: [fernandofigueiredo123@gmail.com](mailto:fernandofigueiredo123@gmail.com)
- 💼 LinkedIn: [linkedin.com/in/fernandofigueiredoalves](https://www.linkedin.com/in/fernandofigueiredoalves)
- 🐙 GitHub: [github.com/fernandofigueiredo-data](https://github.com/fernandofigueiredo-data)

---

*Fontes: © colaboradores do [OpenStreetMap](https://www.openstreetmap.org/copyright) (ODbL), ANTT, PRF, ARTESP e INMET, dados de 2025. URLs e datas em [`MANIFESTO.json`](dados/brutos/MANIFESTO.json).*  
*Código sob licença [MIT](LICENSE). Projeto independente, sem vínculo com a Shopee.*
