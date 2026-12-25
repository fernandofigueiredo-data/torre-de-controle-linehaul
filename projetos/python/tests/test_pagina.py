"""A página responde igual ao dbt? Roda o JavaScript dela no Node, com o exemplo publicado, sem banco."""
import csv
import json
import shutil
import subprocess

import pytest
import yaml

from linehaul import config

PAGINA = config.RAIZ / "projetos" / "pagina"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="precisa do Node")


def no_node(codigo: str):
    base = f"""globalThis.window = globalThis;
        for (const f of ["calculo", "leitura", "exemplo"]) require({json.dumps(str(PAGINA))} + "/" + f + ".js");
        const P = PrazoCerto;
        const ler = (texto, ordem) => {{ const t = P.prepararTabela(P.lerCsv(texto));
            return P.montarViagens(t.linhas, t.colunas, ordem || P.ordemDasDatas(t.linhas, t.colunas)); }};"""
    r = subprocess.run(["node", "-e", f"{base}\nconsole.log(JSON.stringify((() => {{ {codigo} }})()))"],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_limites_iguais_aos_do_dbt():
    projeto = yaml.safe_load((config.RAIZ / "projetos/sql/dbt/dbt_project.yml").read_text(encoding="utf-8"))
    pagina = no_node("return P.LIMITES")
    assert pagina == {nome: projeto["vars"][nome] for nome in pagina}


def test_exemplo_responde_igual_ao_dbt():
    rotas = no_node("return P.responder(ler(EXEMPLO_CSV).viagens).rotas")
    with open(config.RAIZ / "saidas/prazo_certo/respostas.csv", encoding="utf-8") as f:
        dbt = {linha["rota"]: linha for linha in csv.DictReader(f)}
    assert {r["rota"] for r in rotas} == set(dbt)
    for r in rotas:
        d = dbt[r["rota"]]
        assert " e ".join(filter(None, [r["resposta"], r["segundaResposta"]])) == d["resposta"]
        assert (r["firmeza"], r["viagens"], r["atrasos"], r["maiorEtapa"]) == (
            d["firmeza"], int(d["viagens"]), int(d["atrasos"]), d["maior_etapa"])
        assert (r["ttMin"], r["prazoOperacaoAtual"], r["prazoViagemNormal"]) == (
            int(d["prazo_hoje_min"]), int(d["prazo_operacao_atual_min"]), int(d["prazo_viagem_normal_min"]))
        assert r["prazoSugerido"] == (float(d["prazo_sugerido_min"]) if d["prazo_sugerido_min"] else None)
        assert 100 * r["gross"] == pytest.approx(float(d["gross_pct"]), abs=0.0501)
        assert 100 * r["grossSeResolver"] == pytest.approx(float(d["gross_se_resolver_pct"]), abs=0.0501)


CABECALHO = "Rota;Saída prevista;Saída real;Chegada prevista;Chegada real;Início da descarga;Motorista"
BOA = "Franca;13/07/2025 01:30;13/07/2025 01:37;13/07/2025 03:40;13/07/2025 03:28;13/07/2025 03:35;X"


def test_le_planilha_brasileira_e_ignora_as_outras_colunas():
    texto = "\n".join(["Relatório de viagens;;;;;;", CABECALHO, BOA, BOA.replace("Franca", "FRANCA")])
    r = no_node(f"return ler({json.dumps(texto)})")
    assert [v["rota"] for v in r["viagens"]] == ["Franca", "Franca"]
    assert "X" not in json.dumps(r)


def test_linha_com_problema_sai_com_o_motivo():
    ruins = [BOA.replace("13/07/2025 01:37", ""), BOA.replace("13/07/2025 03:35", "12/07/2025 03:35"),
             BOA.replace("13/07/2025 03:40", "31/02/2025 03:40"), BOA]
    r = no_node(f"return ler({json.dumps(chr(10).join([CABECALHO, BOA, *ruins]))})")
    assert [x["numero"] for x in r["recusadas"]] == [3, 4, 5]
    assert (len(r["viagens"]), r["repetidas"]) == (1, 1)


def test_ordem_do_dia_e_do_mes():
    lidas = no_node("""return ["dma", "mda"].map((o) => new Date(P.lerData("03/07/2025 01:30", o)).toISOString())
        .concat(new Date(P.lerData(45841.0625, "dma")).toISOString())""")
    assert lidas == ["2025-07-03T01:30:00.000Z", "2025-03-07T01:30:00.000Z", "2025-07-03T01:30:00.000Z"]


def test_pagina_nao_pode_enviar_dados():
    html = (PAGINA / "index.html").read_text(encoding="utf-8")
    assert "default-src 'none'" in html and "connect-src 'none'" in html and "form-action 'none'" in html
    codigo = "".join((PAGINA / f).read_text(encoding="utf-8") for f in ("calculo.js", "leitura.js", "pagina.js"))
    assert not [x for x in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "innerHTML", "localStorage") if x in codigo]
