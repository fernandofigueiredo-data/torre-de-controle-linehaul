"""Rotas reais CD -> hub pelo OSRM (malha do OpenStreetMap).

Usa o servidor público de demonstração do OSRM por padrão (poucas consultas, uma por hub,
com pausa de 1,1 s). Para rodar com um OSRM local em Docker, defina OSRM_URL=http://localhost:5000.
"""
import json
import os
import time

import pandas as pd
import requests

from linehaul import config

OSRM_URL = os.environ.get("OSRM_URL", "https://router.project-osrm.org")


def consultar_rota(origem: dict, destino: dict) -> list[dict]:
    coords = f"{origem['lon']},{origem['lat']};{destino['lon']},{destino['lat']}"
    url = f"{OSRM_URL}/route/v1/driving/{coords}"
    params = {"overview": "full", "geometries": "geojson", "alternatives": "true"}
    r = requests.get(url, params=params, timeout=60, headers={"User-Agent": "linehaul-portfolio/0.1"})
    r.raise_for_status()
    corpo = r.json()
    if corpo.get("code") != "Ok":
        raise RuntimeError(f"OSRM respondeu {corpo.get('code')} para {destino['id']}")
    return corpo["routes"]


def montar_rotas() -> pd.DataFrame:
    cfg = config.carregar()
    linhas = []
    for hub in cfg["hubs"]:
        rotas = consultar_rota(cfg["cd"], hub)
        for i, rota in enumerate(rotas[:2]):
            linhas.append({
                "rota_id": f"{cfg['cd']['id']}>{hub['id']}",
                "hub_id": hub["id"],
                "variante": "principal" if i == 0 else "alternativa",
                "km": round(rota["distance"] / 1000, 2),
                "min_osrm": round(rota["duration"] / 60, 1),
                "geometria": json.dumps(rota["geometry"]["coordinates"]),
            })
        time.sleep(1.1)
    return pd.DataFrame(linhas)


def main() -> None:
    config.garantir_pastas()
    destino = config.REFERENCIA / "rotas_osrm.parquet"
    if destino.exists():
        print(f"já existe: {destino.name} (apague para consultar de novo)")
        return
    df = montar_rotas()
    df.to_parquet(destino, index=False)
    print(df.drop(columns="geometria").to_string(index=False))


if __name__ == "__main__":
    main()
