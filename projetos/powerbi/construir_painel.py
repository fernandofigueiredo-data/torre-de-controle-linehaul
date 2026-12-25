"""Monta projetos/powerbi/torre-de-controle-linehaul.pbix a partir do schema mart.

Cada tabela do modelo é uma consulta de projetos/powerbi/sql/. O mesmo SQL gera a cópia embutida no
arquivo e o código M usado pelo botão Atualizar. O host gravado no M é um texto genérico: quem
for atualizar troca em Transformar dados > Configurações da fonte de dados.

    uv run --with pbix-mcp==0.9.153 python projetos/powerbi/construir_painel.py
"""
import datetime as dt
import json
import os
from decimal import Decimal
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from medidas import MEDIDAS
from pbix_mcp import server
from pbix_mcp.builder import PBIXBuilder

from linehaul import config

PASTA = Path(__file__).resolve().parent
SAIDA = PASTA / "torre-de-controle-linehaul.pbix"
TEMA = PASTA / "tema-torre-linehaul.json"
HOST, BANCO = "SEU-HOST.neon.tech", "neondb"

TABELAS = {"dCalendario": "calendario", "dRota": "rota", "dTransportadora": "transportadora",
           "fViagem": "viagem", "fParada": "parada", "fPrazo": "prazo", "fEtapa": "etapa"}
RELACOES = [("fViagem", "Data", "dCalendario", "Data"), ("fViagem", "rota_id", "dRota", "rota_id"),
            ("fViagem", "transportadora_id", "dTransportadora", "transportadora_id"),
            ("fParada", "Viagem", "fViagem", "Viagem"),
            ("fPrazo", "rota_id", "dRota", "rota_id"), ("fEtapa", "rota_id", "dRota", "rota_id")]
PARCELAS = ["1. Saída atrasada", "2. Paradas na via", "3. Além do TT", "4. Fila no hub"]

# tipo do PostgreSQL (oid) -> tipo do modelo
TIPOS = {25: "String", 1043: "String", 23: "Int64", 20: "Int64", 701: "Double", 1700: "Double",
         1082: "DateTime", 1114: "DateTime"}
TIPOS_M = {"String": "type text", "Int64": "Int64.Type", "Double": "type number", "DateTime": "type datetime"}


# ---------------------------------------------------------------- modelo

def valor(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, dt.date) and not isinstance(v, dt.datetime):
        return dt.datetime(v.year, v.month, v.day)
    return v


def extrair(con, arquivo):
    cur = con.execute((PASTA / "sql" / f"{arquivo}.sql").read_text(encoding="utf-8"))
    colunas = [{"name": d.name, "data_type": TIPOS[d.type_code]} for d in cur.description]
    nomes = [c["name"] for c in colunas]
    return colunas, [dict(zip(nomes, map(valor, linha))) for linha in cur.fetchall()]


def codigo_m(arquivo, colunas):
    sql = (PASTA / "sql" / f"{arquivo}.sql").read_text(encoding="utf-8").strip()
    sql = sql.replace('"', '""').replace("\n", "#(lf)")
    tipos = ", ".join(f'{{"{c["name"]}", {TIPOS_M[c["data_type"]]}}}' for c in colunas)
    return (f'let\n    Fonte = PostgreSQL.Database("{HOST}", "{BANCO}"),\n'
            f'    Dados = Value.NativeQuery(Fonte, "{sql}"),\n'
            f"    Tipos = Table.TransformColumnTypes(Dados, {{{tipos}}})\nin\n    Tipos")


def modelo(b):
    load_dotenv(config.RAIZ / ".env")
    m = {}
    with psycopg.connect(os.environ["DB_URL"]) as con:
        con.read_only = True
        for tabela, arquivo in TABELAS.items():
            colunas, linhas = extrair(con, arquivo)
            b.add_table(tabela, colunas, linhas)
            m[tabela] = codigo_m(arquivo, colunas)
            print(f"{tabela}: {len(linhas)} linhas")
    b.add_table("dParcela", [{"name": "Parcela", "data_type": "String"}], [{"Parcela": p} for p in PARCELAS])
    for r in RELACOES:
        b.add_relationship(*r)
    for tabela, nome, dax, fmt, descricao in MEDIDAS:
        tipo = "DateTime" if fmt == "dd/mm/yyyy" else None
        b.add_measure(tabela, nome, dax, descricao, format_string=fmt or None, data_type=tipo)
    return m


# ---------------------------------------------------------------- visuais

def c(tabela, coluna):
    return {"table": tabela, "column": coluna}


def m(nome):
    return {"measure": nome}


def lit(v):
    texto = str(v).lower() if isinstance(v, bool) else f"{v}D" if isinstance(v, (int, float)) else f"'{v}'"
    return {"expr": {"Literal": {"Value": texto}}}


def cor_por_medida(medida, tabela="fViagem"):
    return {"solid": {"color": {"expr": {"Measure": {
        "Expression": {"SourceRef": {"Entity": tabela}}, "Property": medida}}}}}


def cor(hexa):
    return {"solid": {"color": lit(hexa)}}


def linha_de(cores):
    """Cor fixa por medida num gráfico de linhas."""
    return {"dataPoint": [{"properties": {"fill": cor(h)}, "selector": {"metadata": f"fViagem.{nome}"}}
                          for nome, h in cores.items()]}


CADA_PONTO = {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}
BARRA_POR_FAIXA = {"dataPoint": [{"properties": {"fill": cor_por_medida("Cor da faixa")}, "selector": CADA_PONTO}],
                   "labels": [{"properties": {"show": lit(True)}}], "valueAxis": [{"properties": {"show": lit(False)}}]}
# quem lê o laranja é o atraso: o que soma minutos fica laranja, o que devolve minutos fica azul
PARCELA = {"labels": [{"properties": {"show": lit(True)}}], "sentimentColors": [{"properties": {
    "increaseFill": cor("#EE4D2D"), "decreaseFill": cor("#066BC8"), "totalFill": cor("#595959")}}]}
# nomes longos em gráfico estreito: até 45% da largura para o rótulo, senão o Desktop abrevia
NOMES = {"categoryAxis": [{"properties": {"maxMarginFactor": {"expr": {"Literal": {"Value": "45L"}}}}}]}
BARRA = {"labels": [{"properties": {"show": lit(True)}}], "valueAxis": [{"properties": {"show": lit(False)}}]}

BARRA_ESTREITA = {**BARRA, **NOMES}
# eixo até 115% para o número caber fora da barra
BARRA_TAXA = {**NOMES, "labels": [{"properties": {"show": lit(True), "labelPosition": lit("OutsideEnd")}}],
              "valueAxis": [{"properties": {"show": lit(False), "start": lit(0), "end": lit(1.15)}}]}


def vis(tipo, nome, x, y, w, h, cfg=None, titulo=None, objetos=None):
    v = {"type": tipo, "name": nome, "x": x, "y": y, "width": w, "height": h, "config": cfg or {}, "titulo": titulo}
    if objetos:
        v["objects"] = objetos
    return v


def titulo(nome, pergunta, apoio, w=608):
    def run(t, tam, cor, negrito=False):
        return {"value": t, "textStyle": {"fontSize": f"{tam}pt", "color": cor, **({"fontWeight": "bold"} if negrito else {})}}
    return vis("textbox", nome, 24, 24, w, 64, objetos={
        "general": [{"properties": {"paragraphs": [
            {"textRuns": [run("\u258d", 18, "#EE4D2D"), run(pergunta, 18, "#212121", True)]},
            {"textRuns": [run(apoio, 9, "#595959")]}]}}]})


def filtro(nome, campo, x, w=192, unico=None):
    obj = {"data": [{"properties": {"mode": lit("Dropdown")}}]}
    if unico:
        col = {"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": campo["column"]}}
        obj["selection"] = [{"properties": {"singleSelect": lit(True)}}]
        obj["general"] = [{"properties": {"filter": {"filter": {
            "Version": 2, "From": [{"Name": "t", "Entity": campo["table"], "Type": 0}],
            "Where": [{"Condition": {"In": {"Expressions": [col],
                                            "Values": [[{"Literal": {"Value": f"'{unico}'"}}]]}}}]}}}}]
    return vis("slicer", nome, x, 24, w, 64, {"column": campo}, objetos=obj)


def filtros(sufixo):
    return [filtro(f"f_mes_{sufixo}", c("dCalendario", "Mês"), 648),
            filtro(f"f_3pl_{sufixo}", c("dTransportadora", "Transportadora"), 856),
            filtro(f"f_onda_{sufixo}", c("fViagem", "Onda"), 1064)]


# sem isto o Desktop abrevia 11.244 para "11 Mil"
NUMERO_INTEIRO = {"labels": [{"properties": {"labelDisplayUnits": lit(1)}}]}


def cartoes(sufixo, medidas, y=104, h=80):
    w = (1232 - 16 * (len(medidas) - 1)) // len(medidas)
    return [vis("card", f"c_{sufixo}_{i}", 24 + i * (w + 16), y, w, h, m(nome), objetos=NUMERO_INTEIRO) for i, nome in enumerate(medidas)]


def tabela(nome, x, y, w, h, campos, ordem, texto, objetos=None, direcao="desc"):
    return vis("tableEx", nome, x, y, w, h, {"columns": campos, "sort": {"by": ordem, "direction": direcao}},
               texto, objetos)


def leitura(nome, medida):
    return vis("multiRowCard", nome, 24, 632, 1232, 64, {"roles": {"Values": [m(medida)]}}, objetos={
        "categoryLabels": [{"properties": {"show": lit(False)}}], "card": [{"properties": {"barShow": lit(False)}}],
        "dataLabels": [{"properties": {"fontSize": lit(10)}}]})


def barras(nome, x, y, w, h, campo, medida, texto, objetos=BARRA, direcao="desc"):
    return vis("clusteredBarChart", nome, x, y, w, h,
               {"category": campo, "measure": medida, "sort": {"by": medida, "direction": direcao}}, texto, objetos)


SEM_TOTAL = {"total": [{"properties": {"totals": lit(False)}}]}
ROTA, TRANSP = c("dRota", "Rota"), c("dTransportadora", "Transportadora")


def faixa_na_tabela(total=True):
    obj = {"values": [{"properties": {"fontColor": cor_por_medida("Cor do texto da faixa")},
                       "selector": {**CADA_PONTO, "metadata": "fViagem.Faixa"}}]}
    return obj if total else {**obj, **SEM_TOTAL}


def paginas():
    return {
        "1. Visão da malha": [
            titulo("t1", "A malha está batendo a meta de 90%?",
                   "GROSS: descarga iniciada até o horário planejado. NET: desconta acidente na via. Viagens simuladas."),
            *filtros("1"),
            *cartoes("1", ["GROSS", "NET", "GROSS 30 dias", "Viagens", "Pontualidade de saída", "Atraso médio (min)"]),
            vis("lineChart", "gross_semana", 24, 200, 712, 192, {"roles": {
                "Category": [c("dCalendario", "Semana")], "Y": [m("GROSS semanal"), m("Meta GROSS")]}},
                "GROSS por semana completa", linha_de({"GROSS semanal": "#066BC8", "Meta GROSS": "#757575"})),
            barras("causas", 24, 408, 712, 208, c("fViagem", "Causa provável"), "Atrasos",
                   "Viagens atrasadas por causa provável"),
            barras("gross_rota", 752, 200, 504, 416, ROTA, "GROSS",
                   "GROSS por rota: laranja abaixo de 88%, amarelo de 88% a 90%", BARRA_POR_FAIXA, "asc"),
            leitura("l1", "Leitura da malha"),
        ],
        "2. Ofensores 90-88": [
            titulo("t2", "Quais rotas puxam o GROSS para baixo?",
                   "Crítica: abaixo de 88%. Ofensora: de 88% a 90%. Além da meta: atrasos acima dos 10% tolerados."),
            *filtros("2"),
            *cartoes("2", ["Rotas críticas", "Rotas ofensoras", "Atrasos", "Atrasos além da meta"]),
            tabela("rotas", 24, 200, 864, 416, [
                ROTA, m("Viagens"), m("GROSS"), m("Faixa"), m("NET"), m("GROSS 30 dias"), m("Variação 30 dias (p.p.)"),
                m("Atrasos além da meta"), m("Causa principal")], "GROSS", "Rotas, da pior para a melhor",
                {**faixa_na_tabela(), "grid": [{"properties": {"rowPadding": lit(2)}}]}, "asc"),
            barras("alem_meta", 904, 200, 352, 192, ROTA, "Atrasos além da meta", "Atrasos além da meta por rota",
                   BARRA_ESTREITA),
            barras("causas_2", 904, 408, 352, 208, c("fViagem", "Causa provável"), "Atrasos",
                   "Causa provável (clique numa rota)", BARRA_ESTREITA),
            leitura("l2", "Leitura dos ofensores"),
        ],
        "3. Detalhe da rota": [
            titulo("t3", "Por que esta rota atrasa?",
                   "TT: tempo de trânsito prometido. Escolha a rota no primeiro filtro."),
            filtro("f_rota_3", ROTA, 648, unico="Franca"),
            filtro("f_mes_3", c("dCalendario", "Mês"), 856),
            filtro("f_onda_3", c("fViagem", "Onda"), 1064),
            *cartoes("3", ["GROSS", "Faixa", "TT oficial (min)", "Trânsito mediano (min)", "Viagens acima do TT",
                           "Fila mediana (min)"]),
            vis("waterfallChart", "parcelas", 24, 200, 608, 192,
                {"category": c("dParcela", "Parcela"), "measure": "Parcela do atraso (min)",
                 "sort": {"by": "dParcela.Parcela", "direction": "asc"}},
                "De onde vem o atraso médio das viagens atrasadas (min)", PARCELA),
            vis("lineChart", "tt_mes", 648, 200, 608, 192, {"roles": {
                "Category": [c("dCalendario", "Mês")],
                "Y": [m("Trânsito mediano (min)"), m("Trânsito das 10% mais lentas (min)"), m("TT oficial (min)")]},
                "sort": {"by": "dCalendario.Mês", "direction": "asc"}}, "Tempo de trânsito por mês contra o TT oficial",
                linha_de({"Trânsito mediano (min)": "#066BC8", "Trânsito das 10% mais lentas (min)": "#26AA99",
                          "TT oficial (min)": "#757575"})),
            tabela("piores", 24, 408, 816, 208, [
                c("fViagem", "Viagem"), c("fViagem", "Data"), c("fViagem", "Onda"), c("fViagem", "Placa"), TRANSP,
                c("fViagem", "Causa provável"), m("Atraso da viagem (min)")], "Atraso da viagem (min)",
                "Viagens atrasadas, da pior para a melhor", SEM_TOTAL),
            barras("causas_3", 856, 408, 400, 208, c("fViagem", "Causa provável"), "Atrasos",
                   "Viagens atrasadas por causa provável", BARRA_ESTREITA),
            leitura("l3", "Leitura da rota"),
        ],
        "4. Scorecard 3PL": [
            titulo("t4", "Qual transportadora precisa de plano de ação?",
                   "Cada uma roda rotas diferentes: compare o GROSS com cuidado. Saída e desvio dependem menos da rota."),
            filtro("f_mes_4", c("dCalendario", "Mês"), 648),
            filtro("f_rota_4", ROTA, 856),
            filtro("f_onda_4", c("fViagem", "Onda"), 1064),
            tabela("scorecard", 24, 104, 1232, 232, [
                TRANSP, m("Viagens"), m("GROSS"), m("Faixa"), m("NET"), m("Pontualidade de saída"),
                m("Viagens com desvio"), m("Paradas não previstas"), m("Paradas não previstas por mil viagens"),
                m("Causa principal")], "GROSS", "Scorecard por transportadora", faixa_na_tabela(), "asc"),
            barras("saida_3pl", 24, 352, 280, 264, TRANSP, "Pontualidade de saída", "Pontualidade de saída",
                   BARRA_TAXA, "asc"),
            barras("desvio_3pl", 320, 352, 280, 264, TRANSP, "Viagens com desvio", "Viagens com parada fora da rota",
                   BARRA_ESTREITA),
            barras("quebra_3pl", 616, 352, 280, 264, TRANSP, "Paradas não previstas por mil viagens",
                   "Não previstas por mil viagens", BARRA_ESTREITA),
            tabela("placas", 912, 352, 344, 264, [c("fViagem", "Placa"), m("Paradas não previstas"), m("Horas paradas")],
                   "Paradas não previstas", "Placas com mais paradas não previstas", SEM_TOTAL),
            leitura("l4", "Leitura das transportadoras"),
        ],
        "5. Veículo parado": [
            titulo("t5", "Quais veículos ficaram parados mais de 30 minutos?",
                   "Fechamento do último dia carregado, não é tempo real. Primeira ação: sugestão por tipo de parada.", 816),
            filtro("f_rota_5", ROTA, 856),
            filtro("f_3pl_5", TRANSP, 1064),
            *cartoes("5", ["Alertas no dia", "Horas paradas no dia", "Último dia carregado", "Alertas 7 dias",
                           "Alertas 30 dias", "Placas reincidentes"]),
            tabela("alertas", 24, 200, 1232, 216, [
                c("fViagem", "Placa"), TRANSP, ROTA, c("fParada", "Início"), c("fParada", "Tipo de parada"),
                m("Minutos parado no dia"), c("fParada", "Primeira ação")], "Minutos parado no dia",
                "Alertas do último dia carregado", SEM_TOTAL),
            vis("columnChart", "alertas_dia", 24, 432, 712, 184, {"roles": {
                "Category": [c("dCalendario", "Data")], "Series": [c("fParada", "Tipo de parada")],
                "Y": [m("Alertas 30 dias")]}}, "Alertas por dia, últimos 30 dias"),
            tabela("reincidentes", 752, 432, 504, 184, [
                c("fViagem", "Placa"), TRANSP, m("Quebras 30 dias")], "Quebras 30 dias",
                "Placas com parada não prevista, últimos 30 dias", SEM_TOTAL),
            leitura("l5", "Leitura dos alertas"),
        ],
        "6. Prazo Certo": [
            titulo("t6", "Onde está o problema: prazo, saída, estrada ou doca?",
                   "Janela fixa: 90 dias até a última carga. Provisória: a diferença cabe na variação normal do acaso.", 1232),
            *cartoes("6", ["Rotas com problema", "Rotas com prazo a rever", "Respostas firmes", "Atrasos em 90 dias"]),
            tabela("respostas", 24, 200, 848, 416, [
                ROTA, m("No prazo em 90 dias"), c("fPrazo", "Resposta"), c("fPrazo", "Firmeza"),
                m("No prazo se resolver"), m("Prazo hoje (min)"), m("Prazo sugerido (min)")], "No prazo em 90 dias",
                "Resposta por rota, da pior para a melhor", {
                    "values": [{"properties": {"fontColor": cor_por_medida("Cor da resposta", "fPrazo")},
                                "selector": {**CADA_PONTO, "metadata": "fPrazo.Resposta"}}],
                    "grid": [{"properties": {"rowPadding": lit(2)}}], **SEM_TOTAL}, "asc"),
            vis("barChart", "etapas_rota", 888, 200, 368, 416, {"roles": {
                "Category": [ROTA], "Series": [c("fEtapa", "Etapa")], "Y": [m("Atrasos na etapa")]},
                "sort": {"by": "Atrasos na etapa", "direction": "desc"}},
                "Viagens atrasadas por etapa", {**NOMES, "labels": [{"properties": {"show": lit(True)}}],
                                                "valueAxis": [{"properties": {"show": lit(False)}}]}),
            leitura("l6", "Leitura do prazo certo"),
        ],
    }


# ---------------------------------------------------------------- acabamento

def ok(resposta):
    if '"success": false' in resposta or resposta.lower().startswith("error"):
        raise SystemExit(resposta)
    return resposta


def acabamento(m_por_tabela, pags):
    """Tema, títulos, texto alternativo, formato de data e código M, pelas funções do pbix-mcp."""
    ok(server.pbix_open(str(SAIDA), "torre"))
    ok(server.pbix_set_theme("torre", TEMA.read_text(encoding="utf-8"), "TorreLinehaul.json"))
    for p, visuais in enumerate(pags.values()):
        for i, v in enumerate(visuais):
            alt = v["titulo"] or v["config"].get("measure") or v["name"]
            fmt = {"title": {"text": v["titulo"], "show": True} if v["titulo"] else {"show": False}, "altText": alt}
            ok(server.pbix_format_visual("torre", p, i, json.dumps(fmt, ensure_ascii=False)))
    for tabela_, codigo in m_por_tabela.items():
        ok(server.pbix_set_partition_m("torre", tabela_, codigo))
    ok(server.pbix_datamodel_modify_metadata(
        "torre", "UPDATE [Column] SET FormatString = 'dd/mm/yyyy' WHERE ExplicitDataType = 9 AND Type = 1"))
    # 1 = Ajustar à página; sem isto o Desktop estica os visuais até preencher a janela
    layout = json.loads(json.loads(ok(server.pbix_get_layout_raw("torre")))["message"])
    for pagina in layout["sections"]:
        pagina["displayOption"] = 1
    ok(server.pbix_set_layout_raw("torre", json.dumps(layout, ensure_ascii=False)))
    ok(server.pbix_save("torre", overwrite=True, backup=False))
    server.pbix_close("torre", force=True)


def main():
    b = PBIXBuilder(name="torre-de-controle-linehaul")
    codigos = modelo(b)
    pags = paginas()
    for nome, visuais in pags.items():
        b.add_page(nome, visuais)
    b.save(str(SAIDA))
    for aviso in b.build_warnings:
        print("aviso:", aviso["message"])
    acabamento(codigos, pags)
    print(f"salvo: {SAIDA.name} ({SAIDA.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
