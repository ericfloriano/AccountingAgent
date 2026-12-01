"""Testes unitários da ferramenta consultar_plano_de_contas."""

from __future__ import annotations

import json
from pathlib import Path

from accounting_agent.domain.repositories import ChartOfAccountsRepository
from accounting_agent.tools.plano_contas import make_consultar_plano_de_contas_tool


def test_tool_consultar_plano_por_termo_grupo_codigo_e_todas(
    chart_repo: ChartOfAccountsRepository,
) -> None:
    tool = make_consultar_plano_de_contas_tool(chart_repo)

    res_todas = json.loads(tool.invoke({"listar_todas": True}))
    assert res_todas["sucesso"] is True
    assert res_todas["total"] == 7

    res_termo = json.loads(tool.invoke({"termo": "aluguel"}))
    assert res_termo["sucesso"] is True
    assert res_termo["total"] == 1
    assert res_termo["contas"][0]["codigo"] == "4.1.2"
    assert res_termo["contas"][0]["nome"] == "Despesa com aluguel"

    res_grupo = json.loads(tool.invoke({"grupo": "Ativo"}))
    assert res_grupo["sucesso"] is True
    assert [c["codigo"] for c in res_grupo["contas"]] == ["1.1.1", "1.1.2", "1.1.3"]

    res_codigo = json.loads(tool.invoke({"codigo": "1.1.2"}))
    assert res_codigo["sucesso"] is True
    assert res_codigo["contas"][0]["nome"] == "Bancos conta movimento"


def test_tool_consultar_plano_sem_resultados_e_erro_de_arquivo(
    chart_repo: ChartOfAccountsRepository,
    tmp_path: Path,
) -> None:
    tool = make_consultar_plano_de_contas_tool(chart_repo)
    res_vazio = json.loads(tool.invoke({"termo": "imposto_inexistente"}))
    assert res_vazio["sucesso"] is True
    assert res_vazio["total"] == 0
    assert res_vazio["contas"] == []

    tool_erro = make_consultar_plano_de_contas_tool(
        ChartOfAccountsRepository(tmp_path / "ausente.json")
    )
    res_erro = json.loads(tool_erro.invoke({"listar_todas": True}))
    assert res_erro["sucesso"] is False
    assert res_erro["erro_codigo"] == "CHART_FILE_ERROR"
