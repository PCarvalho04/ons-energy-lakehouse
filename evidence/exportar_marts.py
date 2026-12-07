"""Exporta os marts da gold (DuckDB) para Parquet, que o site no Evidence lê (D18, D21).

O GitHub Actions não enxerga o MinIO local: por isso os marts, que são agregados e pequenos,
vão para o repositório. Rodar depois do `dbt build`:

    uv run python evidence/exportar_marts.py
"""

import os
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
GOLD = Path(os.environ.get("GOLD_DUCKDB_PATH", ROOT / "dbt" / "ons_gold.duckdb"))
DESTINO = ROOT / "evidence" / "dados"


def main():
    DESTINO.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(GOLD), read_only=True)
    marts = [
        nome
        for (nome,) in con.execute(
            "select table_name from information_schema.tables "
            "where table_schema = 'marts' and table_type = 'BASE TABLE' order by 1"
        ).fetchall()
    ]
    if not marts:
        raise SystemExit(f"Nenhum mart em {GOLD}: rode o dbt build antes.")

    for nome in marts:
        arquivo = DESTINO / f"{nome}.parquet"
        # Saída determinística: as somas em paralelo do DuckDB variam na 10ª casa decimal a cada
        # build, e sem arredondar e ordenar o git veria os Parquet como alterados toda vez
        colunas = con.execute(
            "select column_name, data_type from information_schema.columns "
            "where table_schema = 'marts' and table_name = ? order by ordinal_position",
            [nome],
        ).fetchall()
        select = ", ".join(
            f"round({c}, 6) as {c}" if tipo in ("DOUBLE", "FLOAT") else c for c, tipo in colunas
        )
        con.execute(
            f"copy (select {select} from marts.{nome} order by all) "
            f"to '{arquivo}' (format parquet, compression zstd)"
        )
        linhas = con.execute(f"select count(*) from marts.{nome}").fetchone()[0]
        print(f"{nome}: {linhas:,} linhas, {arquivo.stat().st_size / 1024:,.0f} KiB")

    # Remove Parquet de marts que deixaram de existir
    for antigo in DESTINO.glob("*.parquet"):
        if antigo.stem not in marts:
            antigo.unlink()
            print(f"removido: {antigo.name}")


if __name__ == "__main__":
    main()
