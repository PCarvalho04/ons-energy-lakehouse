import pytest

from common import ano_mes, garantir_chave_unica, pendentes, separar_por_chave

SCHEMA = "chave STRING, valor DOUBLE"


def test_chave_unica_passa_e_devolve_o_mesmo_dataframe(df):
    dados = df([("a", 1.0), ("b", 2.0)], SCHEMA)
    assert garantir_chave_unica(dados, ["chave"]) is dados


def test_chave_repetida_falha_em_vez_de_deduplicar(df):
    # D12: duas usinas reais com o mesmo nome. dropDuplicates escolheria uma ao acaso.
    dados = df([("UTE SUZANO", 10.0), ("UTE SUZANO", 20.0)], SCHEMA)
    with pytest.raises(ValueError, match="não é única"):
        garantir_chave_unica(dados, ["chave"])


def test_separar_por_chave_aplica_a_politica_do_d14(df):
    dados = df(
        [
            ("copia", 1.0),
            ("copia", 1.0),  # idêntica: fica uma
            ("conflito", 12.622),
            ("conflito", 9.536),  # mesma chave, valores diferentes (caso RNST4): quarentena
            ("normal", 3.0),
        ],
        SCHEMA,
    )
    limpo, quarentena, copias = separar_por_chave(dados, ["chave"])

    assert copias == 1
    assert sorted(r.chave for r in limpo.collect()) == ["copia", "normal"]
    linhas_q = quarentena.collect()
    assert sorted(r.valor for r in linhas_q) == [9.536, 12.622]  # as duas versões, nenhuma escolhida
    assert all("conteúdo diferente" in r._motivo for r in linhas_q)


def test_separar_por_chave_sem_problemas_nao_gera_quarentena(df):
    limpo, quarentena, copias = separar_por_chave(df([("a", 1.0), ("b", 2.0)], SCHEMA), ["chave"])
    assert (limpo.count(), quarentena.count(), copias) == (2, 0, 0)


def test_pendentes_pega_novos_e_alterados_em_ordem():
    manifesto = {
        "B.parquet": {"bronze_key": "coff/ano=2024/mes=05/B", "etag": "novo"},  # ETag mudou
        "A.parquet": {"bronze_key": "coff/ano=2024/mes=04/A", "etag": "igual"},  # já processado
        "C.parquet": {"bronze_key": "coff/ano=2024/mes=06/C", "etag": "x"},  # nunca processado
    }
    feitos = {("coff/ano=2024/mes=04/A", "igual"), ("coff/ano=2024/mes=05/B", "velho")}

    assert [i["bronze_key"][-1] for i in pendentes(manifesto, feitos)] == ["B", "C"]
    assert [i["bronze_key"][-1] for i in pendentes(manifesto, feitos, full=True)] == ["A", "B", "C"]


def test_ano_mes_vem_da_particao_da_bronze():
    assert ano_mes("geracao/ano=2026/mes=09/GERACAO_USINA-2_2026_09.parquet") == (2026, 9)
