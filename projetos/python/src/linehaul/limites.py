"""Os limites da análise foram bem escolhidos? Troca um de cada vez e compara com o gabarito.

    uv run python -m linehaul.limites

Monta um PostgreSQL temporário nesta máquina e nunca usa a DB_URL do .env: rodar o dbt com outros
limites no banco do projeto mudaria os números do painel.

Saídas em saidas/limites/: causas_e_paradas.csv e saida_no_horario.csv
"""
import json
import os
import subprocess
import sys
import tempfile
from contextlib import contextmanager

import pandas as pd
import psycopg

from linehaul import config

ATE = "2025-09-30"  # mesmo período do painel
PADRAO = {"parado_m": 150, "parada_min_minutos": 10, "dist_fora_rota_m": 500}
TESTES = {"parado_m": [50, 150, 300], "parada_min_minutos": [10, 15, 20], "dist_fora_rota_m": [250, 500, 1000, 2000]}
TOLERANCIAS_SAIDA = [5, 10, 15]

# nome da causa no gabarito -> nome que a análise usa
CAUSA = {"tt_mal_calibrado": "transito_ou_tt", "transito_chuva": "transito_ou_tt",
         "quebra_veiculo": "parada_nao_prevista"}
PARADA = {"parada_fora_rota": "fora_rota", "quebra_veiculo": "nao_prevista"}


def acerto_da_causa(v: pd.DataFrame) -> float:
    """Parcela dos atrasos em que a causa provável é a causa injetada."""
    return float((v["causa_principal"].replace(CAUSA) == v["causa_provavel"]).mean())


def conferir_paradas(reais: pd.DataFrame, achadas: pd.DataFrame, minimo_min: float = 10) -> dict:
    """Paradas injetadas que a análise achou com o tipo certo. Das que sobram, separa as reais mais curtas
    que o mínimo (o GPS de 5 em 5 minutos arredonda a duração) das que não existiram."""
    todas = set(reais["viagem_id"])
    reais = reais[reais["duracao_min"] >= minimo_min].assign(tipo=lambda d: d["tipo"].replace(PARADA))
    certas = set(zip(achadas["viagem_id"], achadas["tipo_parada"]))
    achou = [(v, t) in certas for v, t in zip(reais["viagem_id"], reais["tipo"])]
    sobra = achadas.loc[~achadas["viagem_id"].isin(reais["viagem_id"]), "viagem_id"]
    return {"paradas_reais": len(reais), "paradas_achadas": sum(achou),
            "curtas_demais": int(sobra.isin(todas).sum()), "paradas_inventadas": int((~sobra.isin(todas)).sum())}


def _rodar(env: dict, modulo: str, *args: str) -> None:
    r = subprocess.run([sys.executable, "-m", modulo, *args], env=env, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit((r.stdout + r.stderr)[-3000:])


def _ler(con, sql: str) -> pd.DataFrame:
    cur = con.execute(sql)
    return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])


def medir(url: str) -> dict:
    with psycopg.connect(url) as con:
        v = _ler(con, """select g.causa_principal, f.causa_provavel
                           from mart.fct_viagem f join gabarito.viagem g using (viagem_id) where not f.no_prazo""")
        reais = _ler(con, "select viagem_id, tipo, duracao_min from gabarito.parada")
        achadas = _ler(con, "select viagem_id, tipo_parada from mart.fct_parada")
    return {"atrasos": len(v), "acerto_causa_pct": round(100 * acerto_da_causa(v), 1),
            **conferir_paradas(reais, achadas)}


def saida_no_horario(url: str) -> pd.DataFrame:
    colunas = ", ".join(f"round(100 * avg((saida_atraso_min <= {t})::int), 1)::float as ate_{t}_min"
                        for t in TOLERANCIAS_SAIDA)
    with psycopg.connect(url) as con:
        return _ler(con, f"""select transportadora_nome as transportadora, {colunas}
                               from mart.fct_viagem join mart.dim_transportadora using (transportadora_id)
                              group by 1 order by ate_10_min""")


@contextmanager
def banco_temporario(ate: str = ATE):
    """PostgreSQL local já carregado e com o dbt rodado. Devolve a URL e o ambiente; apaga tudo ao sair."""
    import pgserver

    with tempfile.TemporaryDirectory(prefix="linehaul-") as pasta:
        banco = pgserver.get_server(pasta, cleanup_mode="stop")
        try:
            url = banco.get_uri()
            env = dict(os.environ, DB_URL=url)
            _rodar(env, "linehaul.carga", "referencia")
            _rodar(env, "linehaul.carga", "dias", "--ate", ate)
            _rodar(env, "linehaul.rodar_dbt", "build")
            yield url, env
        finally:
            banco.cleanup()


def main():
    destino = config.RAIZ / "saidas" / "limites"
    destino.mkdir(parents=True, exist_ok=True)
    with banco_temporario() as (url, env):
        base = medir(url)
        saida = saida_no_horario(url)
        linhas = []
        for limite, valores in TESTES.items():
            for valor in valores:
                if valor == PADRAO[limite]:
                    resultado = base
                else:
                    _rodar(env, "linehaul.rodar_dbt", "run", "--select", "int_telemetria_ping+",
                           "--vars", json.dumps({limite: valor}))
                    resultado = medir(url)
                linhas.append({"limite": limite, "valor": valor, "usado": valor == PADRAO[limite], **resultado})
                print(linhas[-1], flush=True)
    pd.DataFrame(linhas).to_csv(destino / "causas_e_paradas.csv", index=False)
    saida.to_csv(destino / "saida_no_horario.csv", index=False)
    print(saida.to_string(index=False))


if __name__ == "__main__":
    main()
