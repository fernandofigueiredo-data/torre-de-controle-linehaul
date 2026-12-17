"""Caminhos do projeto e leitura da configuração da malha."""
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[2]
CONFIG = RAIZ / "config" / "malha.yaml"
BRUTOS = RAIZ / "dados" / "brutos"
REFERENCIA = RAIZ / "saidas" / "referencia"
SIMULADO = RAIZ / "saidas" / "simulado"
FIGURAS = RAIZ / "saidas" / "figuras"


def carregar() -> dict:
    with open(CONFIG, encoding="utf-8") as f:
        return yaml.safe_load(f)


def garantir_pastas() -> None:
    for p in (BRUTOS, REFERENCIA, SIMULADO, FIGURAS):
        p.mkdir(parents=True, exist_ok=True)
