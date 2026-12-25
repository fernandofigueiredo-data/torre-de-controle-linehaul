"""Confere as medidas DAX do .pbix contra o mesmo número calculado em SQL no schema mart.

    uv run --with pbix-mcp==0.9.153 python projetos/powerbi/conferir_painel.py
"""
import json
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from pbix_mcp import server

from linehaul import config

PBIX = Path(__file__).resolve().parent / "torre-de-controle-linehaul.pbix"
V = "from mart.fct_viagem v join mart.dim_rota r using (rota_id) join mart.dim_transportadora t using (transportadora_id)"
U = "(select max(data_operacao) from mart.fct_viagem)"
P = f"from mart.fct_parada p join (select viagem_id, transportadora_id {V}) v using (viagem_id) join mart.dim_transportadora t using (transportadora_id)"
PV = "from mart.fct_parada p join mart.fct_viagem v using (viagem_id)"

Z = "from mart.mart_prazo_certo p join mart.dim_rota r using (rota_id) where atual"

# medida -> SQL equivalente no total
TOTAL = {
    "Viagens": f"select count(*) {V}",
    "Atrasos": f"select count(*) {V} where not no_prazo",
    "GROSS": f"select avg(no_prazo::int) {V}",
    "NET": f"select avg(no_prazo_net::int) {V}",
    "Pontualidade de saída": f"select avg(saiu_no_horario::int) {V}",
    "Atraso médio (min)": f"select avg(atraso_min) {V} where not no_prazo",
    "GROSS 30 dias": f"select avg(no_prazo::int) {V} where data_operacao > {U} - 30",
    "Variação 30 dias (p.p.)": f"select 100 * (avg(no_prazo::int) filter (where data_operacao > {U} - 30) - avg(no_prazo::int) filter (where data_operacao <= {U} - 30)) {V} where data_operacao > {U} - 60",
    "Atrasos além da meta": f"select sum(greatest(n, 0)) from (select count(*) filter (where not no_prazo) - 0.1 * count(*) as n {V} group by rota_id) x",
    "Rotas críticas": f"select count(*) from (select 1 {V} group by rota_id having avg(no_prazo::int) < 0.88) x",
    "Rotas ofensoras": f"select count(*) from (select 1 {V} group by rota_id having avg(no_prazo::int) >= 0.88 and avg(no_prazo::int) < 0.9) x",
    "Viagens com desvio": f"select avg((parada_fora_rota_min > 0)::int) {V}",
    "Paradas não previstas": f"select count(*) {P} where tipo_parada = 'nao_prevista'",
    "Horas paradas": f"select sum(duracao_min) / 60 {P} where tipo_parada = 'nao_prevista'",
    "Alertas no dia": f"select count(*) {PV} where duracao_min > 30 and v.data_operacao = {U}",
    "Horas paradas no dia": f"select sum(duracao_min) / 60 {PV} where duracao_min > 30 and v.data_operacao = {U}",
    "Alertas 7 dias": f"select count(*) {PV} where duracao_min > 30 and v.data_operacao > {U} - 7",
    "Alertas 30 dias": f"select count(*) {PV} where duracao_min > 30 and v.data_operacao > {U} - 30",
    "Placas reincidentes": f"select count(*) from (select 1 {PV} where tipo_parada = 'nao_prevista' and v.data_operacao > {U} - 30 group by v.placa having count(*) >= 2) x",
    "Rotas com problema": f"select count(*) {Z} and gross < 0.9",
    "Rotas com prazo a rever": f"select count(prazo_sugerido_min) {Z}",
    "Respostas firmes": f"select count(*) {Z} and firmeza = 'firme'",
    "Atrasos em 90 dias": f"select count(*) {V} where not no_prazo and data_operacao > {U} - 90",
}
# (coluna do modelo, medida) -> SQL com uma linha por grupo
GRUPOS = {
    ("dRota.Rota", "GROSS"): f"select r.hub_nome, avg(no_prazo::int) {V} group by 1",
    ("dRota.Rota", "GROSS 30 dias"): f"select r.hub_nome, avg(no_prazo::int) {V} where data_operacao > {U} - 30 group by 1",
    ("dRota.Rota", "Atrasos além da meta"): f"select r.hub_nome, greatest(count(*) filter (where not no_prazo) - 0.1 * count(*), 0) {V} group by 1",
    ("dRota.Rota", "Trânsito mediano (min)"): f"select r.hub_nome, percentile_cont(0.5) within group (order by transito_min) {V} group by 1",
    ("dRota.Rota", "Trânsito das 10% mais lentas (min)"): f"select r.hub_nome, percentile_cont(0.9) within group (order by transito_min) {V} group by 1",
    ("dRota.Rota", "Viagens acima do TT"): f"select r.hub_nome, avg((transito_min > v.tt_oficial_min)::int) {V} group by 1",
    ("dRota.Rota", "Fila mediana (min)"): f"select r.hub_nome, percentile_cont(0.5) within group (order by fila_min) {V} group by 1",
    ("dTransportadora.Transportadora", "Pontualidade de saída"): f"select transportadora_nome, avg(saiu_no_horario::int) {V} group by 1",
    ("dTransportadora.Transportadora", "Viagens com desvio"): f"select transportadora_nome, avg((parada_fora_rota_min > 0)::int) {V} group by 1",
    ("dTransportadora.Transportadora", "Paradas não previstas"): f"select transportadora_nome, count(*) {P} where tipo_parada = 'nao_prevista' group by 1",
    ("dRota.Rota", "No prazo em 90 dias"): f"select r.hub_nome, avg(no_prazo::int) {V} where data_operacao > {U} - 90 group by 1",
    ("dRota.Rota", "No prazo se resolver"): f"select r.hub_nome, round(gross_se_resolver * viagens) / viagens {Z}",
    ("dRota.Rota", "Atrasos na etapa"): f"select r.hub_nome, count(*) {V} where not no_prazo and data_operacao > {U} - 90 group by 1",
    ("dRota.Rota", "Prazo hoje (min)"): f"select r.hub_nome, r.tt_oficial_min {Z}",
    ("dRota.Rota", "Prazo sugerido (min)"): f"select r.hub_nome, prazo_sugerido_min {Z}",
}
# resposta escrita de cada rota
RESPOSTAS = f"select r.hub_nome, resposta, segunda_resposta {Z}"
NOMES = {"dentro_do_esperado": "dentro do esperado", "saida": "saída", "sem_gps": "sem GPS"}


def dax(medida, filtro=None):
    r = json.loads(server.pbix_evaluate_dax_batch("conf", medida, json.dumps([{"filter_context": filtro or {}}])))
    return r


def numero(resposta, medida):
    item = resposta["results"][0]
    dados = item.get("data") or item
    texto = json.dumps(dados, ensure_ascii=False)
    for chave in ("results", "values", "measures"):
        if isinstance(dados, dict) and chave in dados:
            dados = dados[chave]
    if isinstance(dados, list):
        dados = next(d for d in dados if d.get("measure", d.get("name")) == medida)
    elif medida in dados:
        dados = dados[medida]
    if isinstance(dados, dict):
        if dados.get("status") not in (None, "ok", "blank"):
            raise ValueError(texto[:300])
        dados = dados.get("value")
    return float(dados or 0)


def main():
    load_dotenv(config.RAIZ / ".env")
    server.pbix_open(str(PBIX), "conf")
    erros = feitos = 0

    def comparar(rotulo, a, b):
        nonlocal erros, feitos
        feitos += 1
        if abs(a - float(b or 0)) > 1e-6 * max(1, abs(float(b or 0))):
            erros += 1
            print(f"DIFERENTE {rotulo}: painel {a} | banco {b}")

    with psycopg.connect(os.environ["DB_URL"]) as con:
        con.read_only = True
        for medida, sql in TOTAL.items():
            comparar(medida, numero(dax(medida), medida), con.execute(sql).fetchone()[0])
        for (coluna, medida), sql in GRUPOS.items():
            for grupo, valor in con.execute(sql).fetchall():
                comparar(f"{medida} / {grupo}", numero(dax(medida, {coluna: [grupo]}), medida), valor)
        for rota, *etapas in con.execute(RESPOSTAS).fetchall():
            esperado = " e ".join(NOMES.get(e, e) for e in etapas if e)
            achado = json.dumps(dax("Resposta da rota", {"dRota.Rota": [rota]}), ensure_ascii=False)
            comparar(f"Resposta / {rota}", float(f'"{esperado.capitalize()}"' in achado), 1)
    server.pbix_close("conf", force=True)
    print(f"{feitos - erros} de {feitos} conferências iguais")
    raise SystemExit(1 if erros else 0)


if __name__ == "__main__":
    main()
