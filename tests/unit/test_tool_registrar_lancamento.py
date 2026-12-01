"""Testes unitários da ferramenta registrar_lancamento."""

from __future__ import annotations

import json

from accounting_agent.domain.repositories import ChartOfAccountsRepository, LedgerRepository
from accounting_agent.tools.lancamentos import make_registrar_lancamento_tool


def test_tool_registrar_lancamento_valido_persiste(
    chart_repo: ChartOfAccountsRepository,
    ledger_repo: LedgerRepository,
) -> None:
    tool = make_registrar_lancamento_tool(chart_repo, ledger_repo)
    payload = {
        "partidas": [
            {"codigo_conta": "4.1.2", "tipo": "debito", "valor": "2500.00"},
            {"codigo_conta": "1.1.2", "tipo": "credito", "valor": "2500.00"},
        ],
        "historico": "Pagamento do aluguel do escritório referente a novembro de 2026.",
        "justificativa": "Despesa com aluguel paga via transferência bancária.",
    }
    res = json.loads(tool.invoke(payload))

    assert res["sucesso"] is True
    assert res["status"] == "registrado"
    assert res["total_debitos"] == "2500.00"
    assert res["total_creditos"] == "2500.00"
    assert res["lancamento_id"] is not None
    assert len(ledger_repo.listar()) == 1


def test_tool_registrar_lancamento_invalido_nao_persiste(
    chart_repo: ChartOfAccountsRepository,
    ledger_repo: LedgerRepository,
) -> None:
    tool = make_registrar_lancamento_tool(chart_repo, ledger_repo)
    payload = {
        "partidas": [
            {"codigo_conta": "9.9.9", "tipo": "debito", "valor": "2500.00"},
            {"codigo_conta": "1.1.2", "tipo": "credito", "valor": "2000.00"},
        ],
        "historico": "Pagamento incorreto.",
        "justificativa": "Teste de validação negativa.",
    }
    res = json.loads(tool.invoke(payload))

    assert res["sucesso"] is False
    assert res["status"] == "rejeitado_validacao"
    codigos = {erro["codigo"] for erro in res["erros"]}
    assert "ACCOUNT_NOT_FOUND" in codigos
    assert "UNBALANCED_ENTRY" in codigos
    assert ledger_repo.listar() == []


def test_tool_registrar_lancamento_rejeita_valor_nao_numerico_sem_persistir(
    chart_repo: ChartOfAccountsRepository,
    ledger_repo: LedgerRepository,
) -> None:
    tool = make_registrar_lancamento_tool(chart_repo, ledger_repo)
    payload = {
        "partidas": [
            {"codigo_conta": "4.1.2", "tipo": "debito", "valor": "dois mil"},
            {"codigo_conta": "1.1.2", "tipo": "credito", "valor": "2500.00"},
        ],
        "historico": "Pagamento com valor malformado.",
        "justificativa": "Deve retornar erro estruturado de formato.",
    }
    res = json.loads(tool.invoke(payload))

    assert res["sucesso"] is False
    assert res["status"] == "rejeitado_validacao"
    assert res["erros"][0]["codigo"] == "INVALID_AMOUNT_FORMAT"
    assert ledger_repo.listar() == []
