"""Testes unitários da validação contábil determinística com Decimal."""

from __future__ import annotations

from decimal import Decimal

from accounting_agent.domain.models import (
    ContaContabil,
    LancamentoContabil,
    PartidaContabil,
    TipoPartida,
)
from accounting_agent.domain.validator import validar_lancamento


def test_operacao_a_aluguel_valido(contas_mapa: dict[str, ContaContabil]) -> None:
    lancamento = LancamentoContabil(
        partidas=[
            PartidaContabil(
                codigo_conta="4.1.2", tipo=TipoPartida.DEBITO, valor=Decimal("2500.00")
            ),
            PartidaContabil(
                codigo_conta="1.1.2", tipo=TipoPartida.CREDITO, valor=Decimal("2500.00")
            ),
        ],
        historico=(
            "Pagamento do aluguel do escritório referente a novembro de 2026 "
            "via transferência bancária."
        ),
        justificativa=(
            "Reconhecimento de despesa de aluguel com saída de recursos da conta bancária."
        ),
    )
    resultado = validar_lancamento(lancamento, contas_mapa)

    assert resultado.valido is True
    assert resultado.erros == []
    assert resultado.total_debitos == Decimal("2500.00")
    assert resultado.total_creditos == Decimal("2500.00")


def test_igualdade_exata_decimal_sem_erro_de_ponto_flutuante(
    contas_mapa: dict[str, ContaContabil],
) -> None:
    # Em float, 0.1 + 0.2 != 0.3; com Decimal deve equilibrar exatamente.
    lancamento = LancamentoContabil(
        partidas=[
            PartidaContabil(codigo_conta="4.1.1", tipo=TipoPartida.DEBITO, valor=Decimal("0.10")),
            PartidaContabil(codigo_conta="4.1.2", tipo=TipoPartida.DEBITO, valor=Decimal("0.20")),
            PartidaContabil(codigo_conta="1.1.1", tipo=TipoPartida.CREDITO, valor=Decimal("0.30")),
        ],
        historico="Rateio de pequenas despesas pagas em dinheiro.",
        justificativa="Teste de precisão exata em Decimal para partidas compostas.",
    )
    resultado = validar_lancamento(lancamento, contas_mapa)

    assert resultado.valido is True
    assert resultado.total_debitos == Decimal("0.30")
    assert resultado.total_creditos == Decimal("0.30")


def test_rejeita_conta_inexistente(contas_mapa: dict[str, ContaContabil]) -> None:
    lancamento = LancamentoContabil(
        partidas=[
            PartidaContabil(codigo_conta="9.9.9", tipo=TipoPartida.DEBITO, valor=Decimal("100.00")),
            PartidaContabil(
                codigo_conta="1.1.2", tipo=TipoPartida.CREDITO, valor=Decimal("100.00")
            ),
        ],
        historico="Pagamento diverso via banco.",
        justificativa="Teste de conta inexistente no plano de contas.",
    )
    resultado = validar_lancamento(lancamento, contas_mapa)

    assert resultado.valido is False
    codigos = {erro.codigo for erro in resultado.erros}
    assert "ACCOUNT_NOT_FOUND" in codigos


def test_rejeita_valores_zero_negativo_e_escala_invalida(
    contas_mapa: dict[str, ContaContabil],
) -> None:
    lancamento = LancamentoContabil(
        partidas=[
            PartidaContabil(codigo_conta="4.1.2", tipo=TipoPartida.DEBITO, valor=Decimal("0")),
            PartidaContabil(codigo_conta="4.1.1", tipo=TipoPartida.DEBITO, valor=Decimal("-10.00")),
            PartidaContabil(
                codigo_conta="1.1.2", tipo=TipoPartida.CREDITO, valor=Decimal("10.123")
            ),
        ],
        historico="Teste de valores inválidos.",
        justificativa="Validação de valores zero, negativos e com 3 casas decimais.",
    )
    resultado = validar_lancamento(lancamento, contas_mapa)

    assert resultado.valido is False
    codigos = [erro.codigo for erro in resultado.erros]
    assert codigos.count("NON_POSITIVE_AMOUNT") == 2
    assert "INVALID_SCALE" in codigos


def test_rejeita_lancamento_desequilibrado(contas_mapa: dict[str, ContaContabil]) -> None:
    lancamento = LancamentoContabil(
        partidas=[
            PartidaContabil(
                codigo_conta="4.1.2", tipo=TipoPartida.DEBITO, valor=Decimal("2500.00")
            ),
            PartidaContabil(
                codigo_conta="1.1.2", tipo=TipoPartida.CREDITO, valor=Decimal("2499.99")
            ),
        ],
        historico="Pagamento de aluguel com diferença de 1 centavo.",
        justificativa="Deve falhar por desequilíbrio entre débitos e créditos.",
    )
    resultado = validar_lancamento(lancamento, contas_mapa)

    assert resultado.valido is False
    assert any(erro.codigo == "UNBALANCED_ENTRY" for erro in resultado.erros)


def test_rejeita_ausencia_de_debito_ou_credito(contas_mapa: dict[str, ContaContabil]) -> None:
    so_debito = LancamentoContabil(
        partidas=[
            PartidaContabil(codigo_conta="4.1.2", tipo=TipoPartida.DEBITO, valor=Decimal("500.00")),
        ],
        historico="Lançamento apenas com débito.",
        justificativa="Falta partida de crédito.",
    )
    res_debito = validar_lancamento(so_debito, contas_mapa)
    assert res_debito.valido is False
    assert any(erro.codigo == "MISSING_CREDIT" for erro in res_debito.erros)

    so_credito = LancamentoContabil(
        partidas=[
            PartidaContabil(
                codigo_conta="1.1.2", tipo=TipoPartida.CREDITO, valor=Decimal("500.00")
            ),
        ],
        historico="Lançamento apenas com crédito.",
        justificativa="Falta partida de débito.",
    )
    res_credito = validar_lancamento(so_credito, contas_mapa)
    assert res_credito.valido is False
    assert any(erro.codigo == "MISSING_DEBIT" for erro in res_credito.erros)


def test_rejeita_historico_e_justificativa_ausentes(
    contas_mapa: dict[str, ContaContabil],
) -> None:
    lancamento = LancamentoContabil(
        partidas=[
            PartidaContabil(codigo_conta="4.1.1", tipo=TipoPartida.DEBITO, valor=Decimal("480.00")),
            PartidaContabil(
                codigo_conta="1.1.1", tipo=TipoPartida.CREDITO, valor=Decimal("480.00")
            ),
        ],
        historico="   ",
        justificativa="ok",
    )
    resultado = validar_lancamento(lancamento, contas_mapa)

    assert resultado.valido is False
    codigos = {erro.codigo for erro in resultado.erros}
    assert "EMPTY_HISTORICO" in codigos
    assert "EMPTY_JUSTIFICATIVA" in codigos


def test_rejeita_anulacao_na_mesma_conta(contas_mapa: dict[str, ContaContabil]) -> None:
    lancamento = LancamentoContabil(
        partidas=[
            PartidaContabil(
                codigo_conta="1.1.2", tipo=TipoPartida.DEBITO, valor=Decimal("1000.00")
            ),
            PartidaContabil(
                codigo_conta="1.1.2", tipo=TipoPartida.CREDITO, valor=Decimal("1000.00")
            ),
        ],
        historico="Transferência indevida na mesma conta bancária.",
        justificativa="Teste de detecção de anulação sem sentido.",
    )
    resultado = validar_lancamento(lancamento, contas_mapa)

    assert resultado.valido is False
    assert any(erro.codigo == "SAME_ACCOUNT_DEBIT_AND_CREDIT" for erro in resultado.erros)
