# Página Prazo Certo

Solte uma planilha de viagens e veja, por rota, se o atraso vem do **prazo, da saída, da estrada ou da doca**. Sem cadastro.

**[Abrir a página](https://fernandofigueiredo-data.github.io/torre-de-controle-linehaul/)**

![Página com o exemplo: 5 de 14 rotas abaixo da meta](captura.jpg)

## Abrir no seu computador

```bash
python3 -m http.server 8000 --directory projetos/pagina
```

Depois, abra `http://localhost:8000` e clique em "Ver com um exemplo". É um site estático, sem dependências nem etapa de montagem. A cada mudança na `main`, o [`publicar-pagina.yml`](../../.github/workflows/publicar-pagina.yml) confere as respostas e publica no GitHub Pages.

## O que a planilha precisa ter

Uma linha por viagem, em `.xlsx` ou `.csv`, com pelo menos 20 viagens por rota nos últimos 90 dias.

| Coluna | Obrigatória |
|---|---|
| Rota ou destino | sim |
| Saída planejada e saída real | sim |
| Chegada planejada (o prazo) e chegada real no destino | sim |
| Início da descarga | sim |
| Minutos parados na estrada | não; sem ela, prazo e estrada aparecem juntos |

A página acha as colunas pelo nome e deixa trocar. Linhas com problema ficam de fora, com o número e o motivo.

## Os dados saem do computador?

Não. A planilha é lida no próprio navegador, e a página proíbe conexões (`connect-src 'none'`). Em teste, três tentativas de envio foram bloqueadas e nenhuma chegou ao servidor.

## A conta é a mesma do banco?

Sim. A regra do dbt foi reescrita em JavaScript e comparada em 25/12/2026 com o `mart_prazo_certo`: 126 respostas, 2.142 valores, nenhuma diferença. O teste [`test_pagina.py`](../python/tests/test_pagina.py) repete a comparação com o exemplo a cada PR e confere se os limites são os do dbt.

## Limites

- O exemplo é simulado. A página ainda não foi testada com planilha de uma operação real.
- A data precisa vir com a hora na mesma célula. O formato antigo `.xls` não abre.
- A meta (90%), a janela (90 dias) e as tolerâncias (10 minutos) são fixas.

## Arquivos

| Arquivo | O que faz |
|---|---|
| `calculo.js` | a regra do Prazo Certo |
| `leitura.js` | lê `.xlsx` e `.csv` e acha as colunas |
| `pagina.js`, `index.html`, `estilo.css` | a tela |
| `exemplo.js` | 3.719 viagens simuladas; refaça com `uv run python -m linehaul.pagina_exemplo` |
