"""Roda o dbt com a conexão de DB_URL (env ou .env), sem gravar a senha em arquivo.

    uv run python -m linehaul.rodar_dbt build
    uv run python -m linehaul.rodar_dbt docs generate
"""
import os
import subprocess
import sys

from dotenv import load_dotenv
from psycopg.conninfo import conninfo_to_dict

from linehaul import config


def main():
    load_dotenv(config.RAIZ / ".env")
    url = os.environ.get("DB_URL")
    if not url:
        raise SystemExit("DB_URL não definida: crie o .env na raiz do projeto (veja .env.exemplo).")
    c = conninfo_to_dict(url)
    env = dict(os.environ, PGHOST=c.get("host", ""), PGPORT=str(c.get("port") or 5432), PGUSER=c.get("user", ""),
               PGPASSWORD=c.get("password") or "", PGDATABASE=c.get("dbname", ""),
               PGSSLMODE=c.get("sslmode", "prefer"))
    pasta = str(config.RAIZ / "projetos" / "sql" / "dbt")
    cmd = [sys.executable, "-c", "from dbt.cli.main import cli; cli()", *sys.argv[1:], "--project-dir", pasta, "--profiles-dir", pasta]
    sys.exit(subprocess.call(cmd, env=env, cwd=pasta))


if __name__ == "__main__":
    main()
