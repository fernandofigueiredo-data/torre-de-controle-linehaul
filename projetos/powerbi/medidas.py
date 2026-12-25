"""Medidas DAX do painel: (tabela, nome, expressão, formato, descrição).

Taxas são sempre razão de somas, nunca média de taxas, para continuarem certas com qualquer filtro.
"""

ULTIMO_DIA = "MAXX(ALL(fViagem), fViagem[Data])"


def janela(medida, ate, dias):
    """Medida nos `dias` dias que terminam em `ate`, ignorando o filtro de mês."""
    return (f"CALCULATE({medida}, REMOVEFILTERS(dCalendario), "
            f"FILTER(ALL(dCalendario[Data]), dCalendario[Data] > {ate} - {dias} && dCalendario[Data] <= {ate}))")


MEDIDAS = [
    # --- malha
    ("fViagem", "Viagens", "COUNTROWS(fViagem)", "#,0", "Viagens realizadas"),
    ("fViagem", "Atrasos", "VAR n = COUNTROWS(fViagem) - SUM(fViagem[no_prazo]) RETURN IF(n > 0, n)", "#,0",
     "Viagens que começaram a descarregar depois do horário planejado"),
    ("fViagem", "GROSS", "DIVIDE(SUM(fViagem[no_prazo]), COUNTROWS(fViagem))", "0.0%", "Viagens no prazo, sem expurgo"),
    ("fViagem", "NET", "DIVIDE(SUM(fViagem[no_prazo_net]), COUNTROWS(fViagem))", "0.0%",
     "Viagens no prazo depois de descontar o tempo parado em acidente registrado"),
    ("fViagem", "Meta GROSS", "0.9", "0%", "Meta da operação"),
    ("fViagem", "GROSS semanal", "IF(DISTINCTCOUNT(fViagem[Data]) = 7, [GROSS])", "0.0%",
     "GROSS só das semanas com os 7 dias carregados"),
    ("fViagem", "Pontualidade de saída", "DIVIDE(SUM(fViagem[saiu_no_horario]), COUNTROWS(fViagem))", "0.0%",
     "Viagens que saíram do CD dentro da tolerância"),
    ("fViagem", "Atraso médio (min)", "CALCULATE(AVERAGE(fViagem[atraso_min]), fViagem[no_prazo] = 0)", "0",
     "Atraso médio só das viagens atrasadas"),
    ("fViagem", "Último dia carregado", ULTIMO_DIA, "dd/mm/yyyy", "Último dia de operação no banco"),
    ("fViagem", "GROSS 30 dias", f"VAR u = {ULTIMO_DIA} RETURN " + janela("[GROSS]", "u", 30), "0.0%",
     "GROSS dos últimos 30 dias carregados; ignora o filtro de mês"),

    # --- ofensores
    ("fViagem", "Faixa",
     'VAR g = [GROSS] RETURN IF(NOT ISBLANK(g), IF(g >= 0.9, "OK", IF(g >= 0.88, "Ofensora", "Crítica")))', "",
     "OK a partir de 90%, ofensora de 88% a 90%, crítica abaixo de 88%"),
    ("fViagem", "Cor da faixa",
     'VAR g = [GROSS] RETURN IF(g >= 0.9, "#066BC8", IF(g >= 0.88, "#EDA500", "#EE4D2D"))', "",
     "Cor das barras: azul OK, amarelo ofensora, laranja crítica"),
    ("fViagem", "Cor do texto da faixa",
     'VAR g = [GROSS] RETURN IF(g >= 0.9, "#066BC8", IF(g >= 0.88, "#8A5300", "#CD3011"))', "",
     "As mesmas cores em tom mais escuro, para texto pequeno"),
    ("fViagem", "Variação 30 dias (p.p.)",
     f"VAR u = {ULTIMO_DIA} VAR atual = " + janela("[GROSS]", "u", 30) + " VAR antes = " + janela("[GROSS]", "(u - 30)", 30)
     + " RETURN IF(NOT ISBLANK(atual) && NOT ISBLANK(antes), (atual - antes) * 100)", "+0.0;-0.0;0.0",
     "GROSS dos últimos 30 dias menos o dos 30 dias anteriores"),
    ("fViagem", "Atrasos além da meta",
     "VAR soma = SUMX(VALUES(dRota[Rota]), VAR n = [Atrasos] - 0.1 * [Viagens] RETURN IF(n > 0, n)) "
     "RETURN IF(ISINSCOPE(dRota[Rota]), soma, soma + 0)", "#,0",
     "Atrasos que passam dos 10% tolerados, somados só nas rotas abaixo da meta"),
    ("fViagem", "Rotas críticas", "COUNTROWS(FILTER(VALUES(dRota[Rota]), NOT ISBLANK([GROSS]) && [GROSS] < 0.88)) + 0", "0",
     "Rotas com GROSS abaixo de 88%"),
    ("fViagem", "Rotas ofensoras", "COUNTROWS(FILTER(VALUES(dRota[Rota]), [GROSS] >= 0.88 && [GROSS] < 0.9)) + 0", "0",
     "Rotas com GROSS de 88% a 90%"),
    ("fViagem", "Causa principal",
     'VAR topo = TOPN(1, FILTER(VALUES(fViagem[Causa provável]), [Atrasos] > 0), [Atrasos]) VAR n = COUNTROWS(topo) '
     'RETURN IF(n > 1, "Empate entre " & n & " causas", MAXX(topo, fViagem[Causa provável]))', "", "Causa provável com mais viagens atrasadas"),

    # --- detalhe da rota
    ("fViagem", "TT oficial (min)", "AVERAGE(fViagem[tt_oficial_min])", "0", "Tempo de trânsito prometido"),
    ("fViagem", "Trânsito mediano (min)", "MEDIAN(fViagem[transito_min])", "0", "Da saída do CD à chegada pelo GPS"),
    ("fViagem", "Trânsito das 10% mais lentas (min)", "PERCENTILE.INC(fViagem[transito_min], 0.9)", "0",
     "Uma em cada dez viagens demora mais que isso"),
    ("fViagem", "Viagens acima do TT", "DIVIDE(SUM(fViagem[acima_tt]), COUNTROWS(fViagem))", "0.0%",
     "Viagens com trânsito maior que o TT oficial"),
    ("fViagem", "Fila mediana (min)", "MEDIAN(fViagem[fila_min])", "0.0", "Da chegada ao hub ao início da descarga"),
    ("fViagem", "Atraso da viagem (min)", "CALCULATE(SUM(fViagem[atraso_min]), fViagem[no_prazo] = 0)", "0",
     "Atraso de cada viagem atrasada"),
    ("fViagem", "Parcela do atraso (min)",
     "VAR p = LEFT(SELECTEDVALUE(dParcela[Parcela]), 1) RETURN CALCULATE(SWITCH(p, "
     '"1", AVERAGE(fViagem[saida_atraso_min]), "2", AVERAGE(fViagem[paradas_min]), '
     '"3", AVERAGE(fViagem[excesso_movimento_min]), "4", AVERAGE(fViagem[fila_min]), '
     "AVERAGE(fViagem[atraso_min])), fViagem[no_prazo] = 0)", "0.0",
     "Parcelas que somam o atraso médio das viagens atrasadas; negativo é folga do TT"),

    # --- transportadora
    ("fViagem", "Viagens com desvio", "DIVIDE(SUM(fViagem[fora_rota]), COUNTROWS(fViagem))", "0.0%",
     "Viagens com parada a mais de 500 m do rotograma"),
    ("fParada", "Paradas não previstas",
     'CALCULATE(COUNTROWS(fParada), fParada[Tipo de parada] = "Parada não prevista")', "#,0",
     "Paradas fora do posto fiscal, sem acidente registrado e dentro da rota"),
    ("fParada", "Paradas não previstas por mil viagens", "DIVIDE([Paradas não previstas], [Viagens]) * 1000", "0.0",
     "Permite comparar transportadoras de tamanhos diferentes"),
    ("fParada", "Horas paradas",
     'CALCULATE(SUM(fParada[duracao_min]), fParada[Tipo de parada] = "Parada não prevista") / 60', "0.0",
     "Horas em paradas não previstas"),

    # --- veículo parado
    ("fParada", "Alertas", "CALCULATE(COUNTROWS(fParada), fParada[duracao_min] > 30)", "#,0", "Paradas de mais de 30 min"),
    ("fParada", "Minutos parado no dia",
     f"VAR u = {ULTIMO_DIA} RETURN CALCULATE(SUM(fParada[duracao_min]), fParada[duracao_min] > 30, fViagem[Data] = u)", "0",
     "Minutos parados nos alertas do último dia"),
    ("fParada", "Horas paradas no dia", "DIVIDE([Minutos parado no dia], 60) + 0", "0.0", "Horas paradas no último dia"),
    ("fParada", "Alertas no dia", f"VAR u = {ULTIMO_DIA} RETURN CALCULATE([Alertas], fViagem[Data] = u) + 0", "0",
     "Alertas do último dia"),
    ("fParada", "Alertas 7 dias",
     f"VAR u = {ULTIMO_DIA} RETURN CALCULATE([Alertas], KEEPFILTERS(fViagem[Data] > u - 7)) + 0", "0",
     "Alertas dos últimos 7 dias"),
    ("fParada", "Alertas 30 dias",
     f"VAR u = {ULTIMO_DIA} RETURN CALCULATE([Alertas], KEEPFILTERS(fViagem[Data] > u - 30)) "
     "+ IF(ISINSCOPE(dCalendario[Data]), BLANK(), 0)", "0",
     "Alertas dos últimos 30 dias"),
    ("fParada", "Quebras 30 dias",
     f"VAR u = {ULTIMO_DIA} RETURN CALCULATE([Paradas não previstas], KEEPFILTERS(fViagem[Data] > u - 30))", "0",
     "Paradas não previstas dos últimos 30 dias"),
    ("fParada", "Placas reincidentes", "COUNTROWS(FILTER(VALUES(fViagem[Placa]), [Quebras 30 dias] >= 2)) + 0", "0",
     "Placas com 2 ou mais paradas não previstas em 30 dias"),

    # --- prazo certo: janela fixa de 90 dias, não muda com o filtro de mês
    ("fPrazo", "No prazo em 90 dias", "DIVIDE(SUM(fPrazo[viagens]) - SUM(fPrazo[atrasos]), SUM(fPrazo[viagens]))", "0.0%",
     "Viagens no prazo nos 90 dias antes da última carga"),
    ("fPrazo", "No prazo se resolver", "DIVIDE(SUM(fPrazo[no_prazo_se_resolver]), SUM(fPrazo[viagens]))", "0.0%",
     "Viagens no prazo se só a etapa com mais atrasos voltasse ao normal"),
    ("fPrazo", "Atrasos em 90 dias", "SUM(fPrazo[atrasos])", "#,0", "Viagens atrasadas na janela de 90 dias"),
    ("fEtapa", "Atrasos na etapa", "SUM(fEtapa[atrasos])", "#,0", "Viagens atrasadas em que a etapa pesou mais"),
    ("fPrazo", "Prazo hoje (min)", "SUM(fPrazo[prazo_hoje_min])", "0", "TT oficial da rota"),
    ("fPrazo", "Prazo sugerido (min)", "SUM(fPrazo[prazo_sugerido_min])", "0",
     "Prazo que cobre 90% das viagens; só aparece quando o prazo é parte do problema"),
    ("fPrazo", "Rotas com problema", 'CALCULATE(COUNTROWS(fPrazo), fPrazo[Resposta] <> "Dentro do esperado") + 0', "0",
     "Rotas abaixo de 90% na janela de 90 dias"),
    ("fPrazo", "Respostas firmes", 'CALCULATE(COUNTROWS(fPrazo), fPrazo[Firmeza] = "Firme") + 0', "0",
     "Rotas em que a diferença passa da variação normal do acaso"),
    ("fPrazo", "Rotas com prazo a rever", "CALCULATE(COUNTROWS(fPrazo), fPrazo[prazo_sugerido_min] > 0) + 0", "0",
     "Rotas em que o prazo é a primeira ou a segunda etapa do problema"),
    ("fPrazo", "Resposta da rota", "SELECTEDVALUE(fPrazo[Resposta])", "", "Etapa que mais pesa nos atrasos da rota"),
    ("fPrazo", "Cor da resposta",
     'VAR g = [No prazo em 90 dias] RETURN IF(g >= 0.9, "#066BC8", IF(g >= 0.88, "#8A5300", "#CD3011"))', "",
     "Azul na meta, amarelo escuro de 88% a 90%, laranja escuro abaixo de 88%"),

    # --- leituras automáticas: mudam com o filtro e com a carga
    ("fViagem", "Leitura da malha",
     '"A malha fez " & FORMAT([GROSS], "0.0%", "pt-BR") & " de GROSS em " & FORMAT([Viagens], "#,0", "pt-BR") & " viagens. Rotas críticas: " '
     '& [Rotas críticas] & ". Rotas ofensoras: " & [Rotas ofensoras] & ". '
     'A causa provável mais comum dos atrasos é: " & [Causa principal] & "."', "", "Frase de resumo"),
    ("fViagem", "Leitura dos ofensores",
     'VAR ruins = FILTER(VALUES(dRota[Rota]), NOT ISBLANK([GROSS]) && [GROSS] < 0.9) RETURN IF(COUNTROWS(ruins) > 0, '
     '"Abaixo de 90%: " & CONCATENATEX(ruins, dRota[Rota] & " (" & FORMAT([GROSS], "0.0%", "pt-BR") & ", " & [Causa principal] '
     '& ")", "; ", [GROSS], ASC) & ".", "Nenhuma rota abaixo de 90% neste filtro.")', "", "Frase de resumo"),
    ("fViagem", "Leitura da rota",
     'SELECTEDVALUE(dRota[Rota], "Rotas selecionadas") & ": " & FORMAT([GROSS], "0.0%", "pt-BR") & " de GROSS. O trânsito mediano é de " '
     '& FORMAT([Trânsito mediano (min)], "0") & " min para um TT de " & FORMAT([TT oficial (min)], "0") & " min, e " '
     '& FORMAT([Viagens acima do TT], "0.0%", "pt-BR") & " das viagens passam do TT. Causa provável mais comum: " & [Causa principal] & "."',
     "", "Frase de resumo"),
    ("fViagem", "Leitura das transportadoras",
     '"Menor pontualidade de saída: " & CONCATENATEX(TOPN(1, VALUES(dTransportadora[Transportadora]), [Pontualidade de saída], ASC), '
     'dTransportadora[Transportadora] & " (" & FORMAT([Pontualidade de saída], "0.0%", "pt-BR") & ")") & ". Mais desvios: " '
     '& CONCATENATEX(TOPN(1, VALUES(dTransportadora[Transportadora]), [Viagens com desvio]), '
     'dTransportadora[Transportadora] & " (" & FORMAT([Viagens com desvio], "0.0%", "pt-BR") & " das viagens)") '
     '& ". Mais paradas não previstas: " & CONCATENATEX(TOPN(1, VALUES(dTransportadora[Transportadora]), '
     '[Paradas não previstas por mil viagens]), dTransportadora[Transportadora] & " (" '
     '& FORMAT([Paradas não previstas por mil viagens], "0.0", "pt-BR") & " por mil viagens)") & "."', "", "Frase de resumo"),
    ("fPrazo", "Leitura do prazo certo",
     'VAR fim = MAX(fPrazo[ultimo_dia]) VAR ruins = FILTER(VALUES(dRota[Rota]), NOT ISBLANK([No prazo em 90 dias]) && [No prazo em 90 dias] < 0.9) '
     'RETURN "90 dias até " & FORMAT(fim, "dd/mm/yyyy") & ". " & IF(COUNTROWS(ruins) > 0, "O que olhar primeiro: " '
     '& CONCATENATEX(ruins, dRota[Rota] & " (" & LOWER([Resposta da rota]) & ")", "; ", [No prazo em 90 dias], ASC) & ".", '
     '"Nenhuma rota abaixo de 90%.")', "", "Frase de resumo"),
    ("fParada", "Leitura dos alertas",
     '"Paradas de mais de 30 minutos em " & FORMAT([Último dia carregado], "dd/mm/yyyy") & ": " & [Alertas no dia] '
     '& ", somando " & FORMAT([Horas paradas no dia], "0.0", "pt-BR") & " horas. '
     'Placas com 2 ou mais paradas não previstas em 30 dias: " & [Placas reincidentes] & "."', "", "Frase de resumo"),
]
