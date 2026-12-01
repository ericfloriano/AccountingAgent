"""Testes unitários dos repositórios de plano de contas e lançamentos."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from accounting_agent.domain.models import (
    LancamentoContabil,
    PartidaContabil,
    ResultadoValidacao,
    TipoPartida,
)
from accounting_agent.domain.repositories import (
    ChartOfAccountsError,
    ChartOfAccountsRepository,
    LedgerRepository,
)
from accounting_agent.domain.validator import validar_lancamento


def test_chart_repo_carrega_sete_contas_oficiais(chart_repo: ChartOfAccountsRepository) -> None:
    contas = chart_repo.carregar()
    assert len(contas) == 7
    nomes_por_codigo = {c.codigo: c.nome for c in contas}
    assert nomes_por_codigo["1.1.3"] == "Clientes (duplicatas a receber)"
    assert nomes_por_codigo["4.1.1"] == "Despesa com material de escritório"
    assert nomes_por_codigo["4.1.2"] == "Despesa com aluguel"


def test_chart_repo_consultas_por_termo_grupo_codigo_e_todas(
    chart_repo: ChartOfAccountsRepository,
) -> None:
    assert len(chart_repo.consultar(listar_todas=True)) == 7
    assert [c.codigo for c in chart_repo.consultar(codigo="4.1.2")] == ["4.1.2"]
    assert [c.codigo for c in chart_repo.consultar(grupo="Despesa")] == ["4.1.1", "4.1.2"]
    assert [c.codigo for c in chart_repo.consultar(termo="escritorio")] == ["4.1.1"]
    assert [c.codigo for c in chart_repo.consultar(termo="aluguel")] == ["4.1.2"]
    assert [c.codigo for c in chart_repo.consultar(termo="duplicatas")] == ["1.1.3"]
    assert chart_repo.consultar(termo="conta_inexistente_xyz") == []


def test_chart_repo_erros_de_arquivo_e_formato(tmp_path: Path) -> None:
    ausente = ChartOfAccountsRepository(tmp_path / "nao_existe.json")
    with pytest.raises(ChartOfAccountsError, match="não encontrado"):
        ausente.carregar()

    json_invalido = tmp_path / "invalido.json"
    json_invalido.write_text("{json quebrado", encoding="utf-8")
    with pytest.raises(ChartOfAccountsError, match="JSON inválido"):
        ChartOfAccountsRepository(json_invalido).carregar()

    duplicado = tmp_path / "duplicado.json"
    duplicado.write_text(
        '{"versao": "1", "contas": ['
        '{"codigo": "1.1.1", "nome": "Caixa", "grupo": "Ativo"},'
        '{"codigo": "1.1.1", "nome": "Caixa 2", "grupo": "Ativo"}]}',
        encoding="utf-8",
    )
    with pytest.raises(ChartOfAccountsError, match="duplicado"):
        ChartOfAccountsRepository(duplicado).carregar()


def test_ledger_repo_salva_e_lista_e_recusa_validacao_negativa(
    chart_repo: ChartOfAccountsRepository,
    ledger_repo: LedgerRepository,
) -> None:
    contas_mapa = chart_repo.obter_mapa_por_codigo()
    lancamento = LancamentoContabil(
        partidas=[
            PartidaContabil(codigo_conta="4.1.1", tipo=TipoPartida.DEBITO, valor=Decimal("480.00")),
            PartidaContabil(
                codigo_conta="1.1.1", tipo=TipoPartida.CREDITO, valor=Decimal("480.00")
            ),
        ],
        historico="Compra de material de escritório à vista paga em dinheiro.",
        justificativa="Despesa com material de escritório contra saída de caixa.",
    )
    validacao = validar_lancamento(lancamento, contas_mapa)
    assert validacao.valido is True

    persistido = ledger_repo.salvar(
        lancamento=lancamento,
        contas_resolvidas={"4.1.1": contas_mapa["4.1.1"].nome, "1.1.1": contas_mapa["1.1.1"].nome},
        validacao=validacao,
    )
    assert persistido.total_debitos == Decimal("480.00")

    lidos = ledger_repo.listar()
    assert len(lidos) == 1
    assert lidos[0].id == persistido.id

    validacao_negativa = ResultadoValidacao(
        valido=False,
        total_debitos=Decimal("100.00"),
        total_creditos=Decimal("0.00"),
    )
    with pytest.raises(ValueError, match="validação determinística positiva"):
        ledger_repo.salvar(lancamento, {}, validacao_negativa)
