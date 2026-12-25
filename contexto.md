# Contexto do projeto

## Objetivo e público

Mostrar, para quem cuida de uma operação de transporte, quais rotas atrasam, por quê e o que fazer primeiro. Serve também como portfólio de análise de dados e BI.

## Termos

| Termo | Significado |
|---|---|
| Linehaul | viagem do centro de distribuição até o hub de entrega |
| GROSS | viagens que começaram a descarregar até o horário planejado |
| NET | o mesmo, descontando o tempo parado em acidente registrado |
| TT | tempo de trânsito prometido para a rota |
| 3PL | transportadora contratada |
| Crítica / ofensora / OK | abaixo de 88% / de 88% a 90% / a partir de 90% |
| Além da meta | atrasos que passam dos 10% tolerados |
| Gabarito | causas que o simulador injetou; o painel não lê |

## Decisões

- **Período do painel:** janeiro a setembro de 2025, a carga inicial. Outubro em diante entra pela rotina diária. O banco já passou de setembro: para refazer o painel com o mesmo período, use um banco carregado até 30/09. Para mudar o período, refaça também os slides.
- **Saída no horário:** até 10 minutos depois do planejado.
- **Causa provável:** a maior parcela do atraso de cada viagem.
- **Tempo típico da rota:** mediana dos 90 dias anteriores, nunca o futuro; com menos de 10 viagens, vale o TT oficial. Baixou o acerto da causa de 96,8% para 96,1%, e a causa de uma viagem antiga não muda mais quando entra um dia novo.
- **Placas:** uma placa só sai de novo depois de voltar ao CD; a volta dura o tempo base da rota (hipótese). A correção trocou só placas: horários e atrasos são os mesmos.
- **Transportadora e rota:** só Ribeirão Preto Norte e Sul têm duas transportadoras. Nas outras 12 rotas não dá para separar uma coisa da outra.
- **Desvio de rota:** medido por parada a mais de 500 m da rota. A coluna `km_acima_rotograma` nunca acusa desvio, porque um sinal a cada 5 minutos subestima a distância.
- **TT de Franca e Araraquara:** a viagem típica cabe no prazo; o que falta é folga (22 minutos). Dizer "o TT é menor que a viagem" estaria errado.
- **Antes e depois:** as ações são simuladas com o TT atual. O TT maior é só outra régua: no simulador ele não muda a viagem, então entra à parte. A metade das retenções e dos desvios evitada é hipótese.
- **Limites:** 150 m, 10 minutos e 500 m foram testados contra o gabarito e mantidos. O teste roda num banco temporário, nunca no do projeto.
- **Prazo Certo:** a regra foi definida com janeiro a junho e conferida em julho a setembro, sem ajuste depois. Trânsito e chuva contam como prazo, porque o prazo precisa caber o dia comum. A segunda etapa só aparece quando a primeira explica menos da metade dos atrasos.
- **Página Prazo Certo:** a regra existe em dois lugares, dbt e `projetos/pagina/calculo.js`. Mudou no dbt, mude na página e refaça o exemplo; `test_pagina.py` acusa a diferença. Nada é enviado pela página.
- **Melhorou sozinho?** As 3 piores rotas do mês sobem 2,3 pontos no seguinte sem ação (1,7 pesando por viagem). Todo antes e depois deve usar pelo menos 3 meses de base e as rotas sem ação como comparação.
- **Custo da hora parada:** 25 t (hipótese) a R$ 2,41 por tonelada-hora (ANTT, abril de 2025). É referência de preço, não valor devido: a lei só cobra após 5 horas.
- **Relatório semanal:** o plano de ação usa 4 semanas e pelo menos 5 atrasos. Sai na página da execução no GitHub, sem e-mail.
- **Contagem do dbt:** o comando `build` reporta 70 itens, que são 24 modelos, 45 testes e 1 seed (25/12/2026).
- **Visual:** laranja só marca o que está crítico. Cores e origem em [`docs/design-system/`](docs/design-system/).
