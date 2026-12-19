"""Relatório semanal: como foi a semana, quais rotas pedem plano de ação e com quem falar.

    uv run python -m linehaul.relatorio_semanal                   # última semana carregada
    uv run python -m linehaul.relatorio_semanal --ate 2025-09-28  # semana que termina nesse dia

Só lê as tabelas finais (schema mart). Grava saidas/relatorio_semanal/AAAA-MM-DD.md e, no GitHub
Actions, mostra o mesmo texto na página da execução.

A semana tem poucas viagens por rota. Por isso o plano de ação olha as últimas 4 semanas.
"""
import argparse
import os

import pandas as pd

from linehaul import config
from linehaul.carga import conectar

META = 0.90
CRITICA = 0.88
ALVO_SAIDA = 0.87     # menor resultado das outras quatro transportadoras, jan a set
MARGEM_SAIDA = 0.05   # só pede plano abaixo de 82%; até lá a diferença pode ser acaso
MINIMO_ATRASOS = 5    # com menos que isso, a causa principal pode ser acaso
CAPACIDADE_T = 25.0   # mesmas premissas de projetos/sql/analises/05_custo_horas_paradas.sql
REAIS_TONELADA_HORA = 2.41
MANOBRA_MIN = 10

PLANO = {
    "saida_atrasada": ("saída atrasada", "cobrar o horário de saída", "transportadora"),
    "retencao_fiscal": ("retenção fiscal", "conferir os documentos antes da saída", "expedição"),
    "incidente_via": ("acidente na via", "avisar o hub e usar a rota alternativa", "monitoramento"),
    "desvio_rotograma": ("desvio de rota", "cobrar o cumprimento da rota", "transportadora"),
    "parada_nao_prevista": ("parada não prevista", "pedir a revisão dos veículos", "transportadora"),
    "fila_descarga": ("fila no hub", "espaçar as chegadas", "hub"),
    "transito_ou_tt": ("trânsito ou prazo curto", "rever o prazo da rota", "planejamento"),
}

CONSULTA = """
select v.data_operacao, r.hub_nome as rota, t.transportadora_nome as transportadora,
       v.no_prazo, v.saiu_no_horario, v.causa_provavel,
       (v.parada_fiscal_min + v.parada_incidente_min + v.parada_fora_rota_min + v.parada_nao_prevista_min
        + greatest(coalesce(v.fila_min, 0) - %s, 0))::float / 60 as horas_paradas
  from mart.fct_viagem v
  join mart.dim_rota r using (rota_id)
  join mart.dim_transportadora t using (transportadora_id)
 where v.data_operacao > %s::date - 28 and v.data_operacao <= %s::date
"""


def _pct(x: float) -> str:
    return f"{100 * x:.1f}%".replace(".", ",")


def _num(x: float) -> str:
    return f"{x:,.0f}".replace(",", ".")


def _situacao(gross: float) -> str:
    return "crítica" if gross < CRITICA else "ofensora"


def rotas_abaixo_da_meta(v: pd.DataFrame, semana: pd.DataFrame) -> pd.DataFrame:
    """Rotas abaixo da meta nas 4 semanas, da pior para a melhor, com as duas causas mais comuns dos atrasos."""
    r = v.groupby("rota")["no_prazo"].agg(viagens="size", gross="mean")
    r["atrasos"] = v[~v["no_prazo"]].groupby("rota").size()
    r["atrasos_semana"] = semana[~semana["no_prazo"]].groupby("rota").size()
    r["viagens_semana"] = semana.groupby("rota").size()
    r = r.fillna(0)
    r = r[r["gross"] < META].sort_values("gross")
    causas = v[~v["no_prazo"]].groupby("rota")["causa_provavel"].value_counts()
    r["causas"] = [(causas[rota] / causas[rota].sum()).head(2).to_dict() for rota in r.index]
    return r


def _plano(causas: dict, atrasos: float) -> tuple[str, str, str]:
    """Causa, ação e responsável. A segunda causa só entra se a primeira explica menos da metade."""
    if atrasos < MINIMO_ATRASOS:
        return f"só {int(atrasos)} atraso(s), cedo para dizer", "acompanhar", "monitoramento"
    causas = list(causas.items())
    if causas[0][1] >= 0.5:
        causas = causas[:1]
    nomes = [f"{PLANO[c][0]} ({parte:.0%} dos atrasos)" for c, parte in causas]
    return tuple("; ".join(dict.fromkeys(x)) for x in
                 (nomes, [PLANO[c][1] for c, _ in causas], [PLANO[c][2] for c, _ in causas]))


def _saida(p: float) -> str:
    if p >= ALVO_SAIDA:
        return "no alvo de 87%"
    return "pouco abaixo do alvo, acompanhar" if p >= ALVO_SAIDA - MARGEM_SAIDA else "pedir plano de saída"


def montar(v: pd.DataFrame, fim: pd.Timestamp) -> str:
    """Texto do relatório. `v` tem as viagens das 4 semanas que terminam em `fim`."""
    v = v.assign(data_operacao=pd.to_datetime(v["data_operacao"]))
    ini = fim - pd.Timedelta(days=6)
    semana = v[v["data_operacao"] >= ini]
    anterior = v[(v["data_operacao"] < ini) & (v["data_operacao"] >= ini - pd.Timedelta(days=7))]
    if semana.empty:
        raise SystemExit(f"Nenhuma viagem entre {ini:%d/%m/%Y} e {fim:%d/%m/%Y}.")

    gross = semana["no_prazo"].mean()
    rotas = rotas_abaixo_da_meta(v, semana)
    horas = semana["horas_paradas"].sum()
    custo = horas * CAPACIDADE_T * REAIS_TONELADA_HORA
    comparacao = ""
    if len(anterior):
        dif = round(100 * gross, 1) - round(100 * anterior["no_prazo"].mean(), 1)
        sinal = "igual à" if abs(dif) < 0.05 else f"{abs(dif):.1f}".replace(".", ",") + \
            (" ponto" if abs(dif) < 2 else " pontos") + (" acima da" if dif > 0 else " abaixo da")
        comparacao = f", {sinal} semana anterior"

    linhas = [
        f"# Relatório semanal · {ini:%d/%m} a {fim:%d/%m/%Y}", "",
        f"**{_pct(gross)} das viagens no prazo**{comparacao}. A meta é 90%.", "",
        f"- Viagens: {_num(len(semana))}, com {_num((~semana['no_prazo']).sum())} atrasos",
        f"- Horas paradas: {_num(horas)}, cerca de R$ {_num(custo)}", "",
        "## Planos de ação", "",
    ]
    if rotas.empty:
        linhas += ["Nenhuma rota abaixo da meta nas últimas 4 semanas.", ""]
    else:
        linhas += ["Rotas abaixo da meta nas últimas 4 semanas, da pior para a melhor.", "",
                   "| Rota | No prazo, 4 semanas | Atrasos na semana | Causa mais comum | O que fazer | Com quem |",
                   "|---|---|---|---|---|---|"]
        for rota, r in rotas.iterrows():
            causa, acao, quem = _plano(r["causas"], r["atrasos"])
            linhas.append(f"| {rota} ({_situacao(r['gross'])}) | {_pct(r['gross'])} | "
                          f"{int(r['atrasos_semana'])} de {int(r['viagens_semana'])} | {causa} | {acao} | {quem} |")
        linhas.append("")

    saida = v.groupby("transportadora")["saiu_no_horario"].mean().sort_values()
    linhas += ["## Saída no horário por transportadora", "",
               "Últimas 4 semanas. Vale a saída até 10 minutos depois do planejado.", "",
               "| Transportadora | Saiu no horário | Situação |", "|---|---|---|"]
    linhas += [f"| {t} | {_pct(p)} | {_saida(p)} |"
               for t, p in saida.items()]
    linhas += ["", "---", "",
               "*Viagens simuladas sobre estradas reais, sem vínculo com empresa alguma. "
               "Custo: carreta de 25 t (hipótese) a R$ 2,41 por tonelada-hora, referência da ANTT de abril de 2025.*", ""]
    return "\n".join(linhas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ate", help="último dia da semana (AAAA-MM-DD); sem isso, o último dia carregado")
    a = ap.parse_args()
    with conectar() as con:
        con.read_only = True
        fim = pd.Timestamp(a.ate or con.execute("select max(data_operacao) from mart.fct_viagem").fetchone()[0])
        cur = con.execute(CONSULTA, (MANOBRA_MIN, fim.date(), fim.date()))
        v = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
    texto = montar(v, fim)
    destino = config.RAIZ / "saidas" / "relatorio_semanal" / f"{fim:%Y-%m-%d}.md"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(texto, encoding="utf-8")
    if resumo := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(resumo, "a", encoding="utf-8") as f:
            f.write(texto)
    print(texto)


if __name__ == "__main__":
    main()
