# Painel Power BI: torre de controle em cinco perguntas

## Resumo

Painel de cinco páginas sobre as tabelas finais do dbt. O arquivo inteiro (modelo, 42 medidas DAX, tema e layout) é gerado por código, então cada mudança pode ser revisada no git.

## Objetivos

- Mostrar numa tela quais rotas estão fora da meta e por quê
- Separar o atraso em partes: saída, paradas, movimento e fila
- Comparar transportadoras pelo que depende delas, não só pelo GROSS
- Listar os veículos parados há mais de 30 minutos, com a primeira ação

## Perguntas respondidas pelo painel

| Página | Pergunta | Visuais principais |
|---|---|---|
| **1. Visão da malha** | A malha está batendo a meta de 90%? | GROSS por semana e por rota, causas |
| **2. Ofensores 90-88** | Quais rotas puxam o GROSS para baixo? | tabela de rotas, atrasos além da meta |
| **3. Detalhe da rota** | Por que esta rota atrasa? | partes do atraso, trânsito contra o TT |
| **4. Scorecard 3PL** | Qual transportadora precisa de plano de ação? | saída, desvio e paradas por transportadora |
| **5. Veículo parado** | Quais veículos ficaram parados mais de 30 minutos? | alertas do último dia, placas reincidentes |

## Principais resultados

- **Malha:** GROSS de 90,9% em 11.244 viagens, com três rotas críticas e uma ofensora.
- **Franca:** 83,4% no prazo e 74 atrasos além da meta, a rota que mais pesa.
- **Transportadoras:** Expresso Planalto sai no horário em 74,6% das viagens; as outras, em 87% a 89%.

![Página Visão da malha](capturas/1-visao-da-malha.png)

![Página Detalhe da rota, com Franca selecionada](capturas/3-detalhe-da-rota.png)

<details>
<summary>Páginas Ofensores, Scorecard 3PL e Veículo parado</summary>

![Página Ofensores](capturas/2-ofensores.png)

![Página Scorecard 3PL](capturas/4-transportadoras.png)

![Página Veículo parado](capturas/5-veiculo-parado.png)

</details>

## Medidas DAX

As 42 medidas estão em [`medidas.py`](medidas.py), com formato e descrição. As que carregam a lógica:

```dax
GROSS = DIVIDE(SUM(fViagem[no_prazo]), COUNTROWS(fViagem))

Atrasos além da meta =
    VAR soma = SUMX(VALUES(dRota[Rota]),
        VAR n = [Atrasos] - 0.1 * [Viagens] RETURN IF(n > 0, n))
    RETURN IF(ISINSCOPE(dRota[Rota]), soma, soma + 0)

Faixa = VAR g = [GROSS]
    RETURN IF(NOT ISBLANK(g), IF(g >= 0.9, "OK", IF(g >= 0.88, "Ofensora", "Crítica")))
```

Taxas são razões de somas, nunca médias de taxas, para continuarem certas com qualquer filtro.

## Modelo

```mermaid
flowchart LR
    dCalendario --> fViagem
    dRota --> fViagem
    dTransportadora --> fViagem
    fViagem --> fParada
```

`dParcela` fica solta: serve só ao gráfico das partes do atraso.

## Arquivos

| Arquivo ou pasta | Descrição |
|---|---|
| `torre-de-controle-linehaul.pbix` | o painel, com uma cópia dos dados |
| `construir_painel.py` | monta tabelas, relacionamentos, páginas e visuais |
| `medidas.py` | as medidas DAX |
| `conferir_painel.py` | compara o painel com o mesmo número calculado em SQL |
| `tema-torre-linehaul.json` | tema importável em qualquer relatório ([design system](../../docs/design-system/)) |
| `sql/` | uma consulta por tabela do modelo |
| `capturas/` | imagens das cinco páginas |
| `layout_torre-de-controle-linehaul/` | registro da reorganização do layout; depois dela, três páginas tiveram alturas ajustadas para as listas caberem |

## Como executar

O `.pbix` abre no Power BI Desktop sem conexão. Para gerar e conferir de novo, na raiz do projeto e com o `.env` preenchido:

```bash
uv run --with pbix-mcp==0.9.153 python projetos/powerbi/construir_painel.py
```

```bash
uv run --with pbix-mcp==0.9.153 python projetos/powerbi/conferir_painel.py
```

A conferência compara 132 valores e só fecha com painel e banco no mesmo dia.

**Botão Atualizar:** em **Transformar dados > Configurações da fonte de dados**, troque `SEU-HOST.neon.tech` pelo host do banco, informe usuário e senha e aprove as consultas (são as de `sql/`, só leitura). A senha não fica no arquivo.

## Como ler

- **Cores:** azul está na meta, amarelo está de 88% a 90%, laranja está abaixo de 88%.
- **Partes do atraso:** somam o atraso médio. "Movimento além do TT" negativo quer dizer que o prazo tinha folga.
- **30 dias:** sempre os últimos 30 dias carregados, mesmo com filtro de mês.
- **Scorecard:** as transportadoras rodam rotas diferentes; o GROSS delas não é comparação direta.
- **Veículo parado:** é o fechamento do último dia carregado, não tempo real.

## Tecnologias

![Power BI](https://img.shields.io/badge/Power%20BI-F2C811?style=flat&logo=powerbi&logoColor=black)

- Power BI Desktop, DAX e Power Query
- [pbix-mcp](https://pypi.org/project/pbix-mcp/) para gerar o arquivo por código
- Skill [powerbi-layout-agent-automation](https://github.com/fernandofigueiredo-data/powerbi-layout-agent-automation) para o grid

## Fonte dos dados

Schema `mart` do projeto, de janeiro a setembro de 2025. Viagens simuladas sobre dados públicos reais.
