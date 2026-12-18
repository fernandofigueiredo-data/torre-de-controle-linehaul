# Design system

Regras visuais do [painel Power BI](../../projetos/powerbi/) e da [apresentação](../apresentacao/). Os valores ficam em [`tokens.json`](tokens.json), com a origem de cada cor.

![Paleta e regras de uso](paleta.png)

## De onde vem

As cores partem do CSS público da página inicial da Shopee Brasil, lido em 18/12/2026 com a skill [vibe-design-framework](https://github.com/fernandofigueiredo-data/vibe-design-framework). É uma inspiração: o projeto não usa logotipo, imagem, fonte ou código da Shopee e não tem vínculo com a empresa.

**Limite da extração:** o site entregou o CSS, mas mandou o navegador automatizado para uma página de verificação. A skill não contorna esse tipo de proteção. Por isso as cores e os cantos vêm do código, e os componentes da página inicial não foram medidos.

## A regra principal

**Laranja só marca o que está crítico.** A cor mais forte da paleta aponta onde agir. O que está bem fica azul, e o que é comparação fica cinza.

| Situação | Barra ou número grande | Texto pequeno |
|---|---|---|
| Na meta (90% ou mais) | `#066BC8` | `#066BC8` |
| Ofensora (88% a 90%) | `#EDA500` | `#8A5300` |
| Crítica (abaixo de 88%) | `#EE4D2D` | `#CD3011` |

A situação nunca depende só da cor: há sempre o número ou a palavra ao lado. Exceções do laranja: a barra ao lado dos títulos e o passo atual na trilha dos slides.

## Cores

| Token | Cor | Uso | Contraste no branco |
|---|---|---|---|
| `foco` | `#066BC8` | dado principal, dentro da meta | 5,3 |
| `critico` | `#EE4D2D` | achado, rota crítica | 3,7 (só marca ou texto grande) |
| `critico-texto` | `#CD3011` | o laranja em texto pequeno | 5,2 |
| `alerta` | `#EDA500` | rota ofensora | 2,1 (só marca, com rótulo) |
| `alerta-texto` | `#8A5300` | o amarelo em texto pequeno; cor derivada | 6,3 |
| `apoio` | `#26AA99` | segunda série | 2,9 (só marca, com rótulo) |
| `contexto` | `#BDBDBD` | barras de comparação | 1,9 (só marca, com rótulo) |
| `texto` | `#212121` | títulos e números | 16,1 |
| `texto-2` | `#595959` | rótulos e eixos | 7,0 |
| `texto-3` | `#757575` | notas e linha de meta | 4,6 |
| `linha` · `fundo` | `#E8E8E8` · `#F5F5F5` | bordas e fundo de página | — |

Ordem das séries: `#066BC8`, `#26AA99`, `#EDA500`, `#D0011B`. As quatro foram testadas para os três tipos de daltonismo e se distinguem em qualquer par.

## Tipografia

| Papel | Painel | Apresentação |
|---|---|---|
| Título | Segoe UI, 18 pt, negrito | Arial, 28 pt, negrito |
| Título de gráfico | Segoe UI Semibold, 11 pt | Arial, 12 pt, negrito |
| Número principal | Segoe UI Semibold, 22 pt | Arial, 32 a 48 pt, negrito |
| Rótulos e eixos | Segoe UI, 9 pt | Arial, 10 pt |

O site usa Roboto. Segoe UI e Arial têm desenho parecido e abrem sem instalar nada.

## Espaço e forma

- Página de 1280 × 720, 12 colunas, margem de 24 px e calha de 16 px.
- Cartões brancos, borda de 1 px, cantos de 2 px, sem sombra.
- Leitura: pergunta no alto, indicadores, gráfico principal, detalhe e uma frase de conclusão.

## Gráficos

1. Uma cor de foco por gráfico; o resto em cinza.
2. Barras em ordem de valor, com o número na ponta.
3. O título diz a conclusão ou a pergunta.
4. A fonte vem no pé do slide.
