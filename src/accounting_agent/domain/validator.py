"""Validação contábil determinística com aritmética exata em Decimal."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal

from accounting_agent.domain.models import (
    ContaContabil,
    ErroValidacao,
    LancamentoContabil,
    ResultadoValidacao,
    TipoPartida,
)

MIN_TEXT_LENGTH = 5
ZERO = Decimal("0")
CENT = Decimal("0.01")


def _has_valid_monetary_scale(value: Decimal) -> bool:
    """Retorna True se o valor tiver no máximo 2 casas decimais significativas."""
    normalized = value.normalize()
    exponent = normalized.as_tuple().exponent
    return isinstance(exponent, int) and exponent >= -2


def _format_total(total: Decimal) -> Decimal:
    """Formata o total com 2 casas decimais quando possível sem perda de precisão."""
    if _has_valid_monetary_scale(total):
        return total.quantize(CENT)
    return total


def validar_lancamento(
    lancamento: LancamentoContabil,
    contas_por_codigo: Mapping[str, ContaContabil],
) -> ResultadoValidacao:
    """Valida deterministicamente um lançamento contábil contra o plano de contas.

    Regras verificadas:
    - Histórico e justificativa obrigatórios e não triviais.
    - Presença de partidas, com pelo menos um débito e um crédito.
    - Existência de todas as contas no plano de contas externo.
    - Todos os valores finitos, maiores que zero e com até 2 casas decimais.
    - Proibição de anulação na mesma conta (débito e crédito na mesma conta).
    - Igualdade exata entre total de débitos e total de créditos em Decimal.
    """
    erros: list[ErroValidacao] = []
    total_debitos = ZERO
    total_creditos = ZERO
    contas_debito: set[str] = set()
    contas_credito: set[str] = set()
    tem_debito = False
    tem_credito = False

    if len(lancamento.historico.strip()) < MIN_TEXT_LENGTH:
        erros.append(
            ErroValidacao(
                codigo="EMPTY_HISTORICO",
                campo="historico",
                mensagem=(
                    "Histórico é obrigatório e deve descrever o fato contábil "
                    f"(mínimo de {MIN_TEXT_LENGTH} caracteres)."
                ),
            )
        )

    if len(lancamento.justificativa.strip()) < MIN_TEXT_LENGTH:
        erros.append(
            ErroValidacao(
                codigo="EMPTY_JUSTIFICATIVA",
                campo="justificativa",
                mensagem=(
                    "Justificativa é obrigatória e deve explicar a classificação contábil "
                    f"(mínimo de {MIN_TEXT_LENGTH} caracteres)."
                ),
            )
        )

    if not lancamento.partidas:
        erros.append(
            ErroValidacao(
                codigo="EMPTY_PARTIDAS",
                campo="partidas",
                mensagem="O lançamento deve conter partidas de débito e crédito.",
            )
        )

    for idx, partida in enumerate(lancamento.partidas):
        campo_base = f"partidas[{idx}]"

        if partida.codigo_conta not in contas_por_codigo:
            erros.append(
                ErroValidacao(
                    codigo="ACCOUNT_NOT_FOUND",
                    campo=f"{campo_base}.codigo_conta",
                    mensagem=(
                        f"Conta '{partida.codigo_conta}' não existe no plano de contas. "
                        "Consulte o plano de contas via ferramenta antes de registrar."
                    ),
                )
            )

        if not partida.valor.is_finite():
            erros.append(
                ErroValidacao(
                    codigo="NON_FINITE_AMOUNT",
                    campo=f"{campo_base}.valor",
                    mensagem="O valor da partida deve ser um número finito.",
                )
            )
            continue

        if partida.valor <= ZERO:
            erros.append(
                ErroValidacao(
                    codigo="NON_POSITIVE_AMOUNT",
                    campo=f"{campo_base}.valor",
                    mensagem=(
                        f"O valor da partida ({partida.valor}) deve ser "
                        "estritamente maior que zero."
                    ),
                )
            )
        elif not _has_valid_monetary_scale(partida.valor):
            erros.append(
                ErroValidacao(
                    codigo="INVALID_SCALE",
                    campo=f"{campo_base}.valor",
                    mensagem=(
                        f"O valor ({partida.valor}) possui mais de 2 casas decimais. "
                        "Utilize valores monetários com no máximo 2 casas decimais."
                    ),
                )
            )

        if partida.tipo is TipoPartida.DEBITO:
            tem_debito = True
            contas_debito.add(partida.codigo_conta)
            if partida.valor > ZERO:
                total_debitos += partida.valor
        else:
            tem_credito = True
            contas_credito.add(partida.codigo_conta)
            if partida.valor > ZERO:
                total_creditos += partida.valor

    if lancamento.partidas and not tem_debito:
        erros.append(
            ErroValidacao(
                codigo="MISSING_DEBIT",
                campo="partidas",
                mensagem="O lançamento deve conter pelo menos uma partida de débito.",
            )
        )

    if lancamento.partidas and not tem_credito:
        erros.append(
            ErroValidacao(
                codigo="MISSING_CREDIT",
                campo="partidas",
                mensagem="O lançamento deve conter pelo menos uma partida de crédito.",
            )
        )

    contas_anuladas = sorted(contas_debito & contas_credito)
    for codigo in contas_anuladas:
        erros.append(
            ErroValidacao(
                codigo="SAME_ACCOUNT_DEBIT_AND_CREDIT",
                campo="partidas",
                mensagem=(
                    f"A conta '{codigo}' aparece simultaneamente a débito e a crédito "
                    "no mesmo lançamento, caracterizando anulação sem sentido."
                ),
            )
        )

    if tem_debito and tem_credito and total_debitos != total_creditos:
        erros.append(
            ErroValidacao(
                codigo="UNBALANCED_ENTRY",
                campo="partidas",
                mensagem=(
                    f"Lançamento desequilibrado: total de débitos ({_format_total(total_debitos)}) "
                    f"difere do total de créditos ({_format_total(total_creditos)})."
                ),
            )
        )

    return ResultadoValidacao(
        valido=len(erros) == 0,
        total_debitos=_format_total(total_debitos),
        total_creditos=_format_total(total_creditos),
        erros=erros,
    )
