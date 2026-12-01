"""Ferramenta registrar_lancamento com validação determinística obrigatória."""

from __future__ import annotations

from langchain_core.tools import StructuredTool

from accounting_agent.domain.models import (
    LancamentoContabil,
    PartidaContabil,
    TipoPartida,
    parse_monetary_decimal,
)
from accounting_agent.domain.repositories import (
    ChartOfAccountsError,
    ChartOfAccountsRepository,
    LedgerRepository,
    LedgerStorageError,
)
from accounting_agent.domain.validator import validar_lancamento
from accounting_agent.tools.schemas import (
    ErroFerramentaResumo,
    PartidaInput,
    PartidaRegistradaResumo,
    RegistrarLancamentoInput,
    RegistrarLancamentoOutput,
)


def executar_registro_lancamento(
    chart_repo: ChartOfAccountsRepository,
    ledger_repo: LedgerRepository,
    *,
    partidas: list[PartidaInput | dict[str, object]],
    historico: str,
    justificativa: str,
) -> RegistrarLancamentoOutput:
    """Converte entradas para Decimal, valida deterministicamente e persiste somente se válido."""
    erros_parsing: list[ErroFerramentaResumo] = []
    partidas_dominio: list[PartidaContabil] = []

    for idx, item in enumerate(partidas):
        try:
            entrada = item if isinstance(item, PartidaInput) else PartidaInput.model_validate(item)
        except Exception as exc:
            erros_parsing.append(
                ErroFerramentaResumo(
                    codigo="INVALID_PARTIDA_SCHEMA",
                    campo=f"partidas[{idx}]",
                    mensagem=f"Estrutura de partida inválida: {exc}",
                )
            )
            continue

        try:
            valor_decimal = parse_monetary_decimal(entrada.valor)
        except ValueError as exc:
            erros_parsing.append(
                ErroFerramentaResumo(
                    codigo="INVALID_AMOUNT_FORMAT",
                    campo=f"partidas[{idx}].valor",
                    mensagem=str(exc),
                )
            )
            continue

        partidas_dominio.append(
            PartidaContabil(
                codigo_conta=entrada.codigo_conta,
                tipo=TipoPartida(entrada.tipo),
                valor=valor_decimal,
            )
        )

    if erros_parsing:
        return RegistrarLancamentoOutput(
            sucesso=False,
            status="rejeitado_validacao",
            erros=erros_parsing,
            mensagem=(
                "Lançamento rejeitado por erro de formato nos valores ou partidas. "
                "Corrija os campos indicados e tente novamente."
            ),
        )

    try:
        contas_mapa = chart_repo.obter_mapa_por_codigo()
    except ChartOfAccountsError as exc:
        return RegistrarLancamentoOutput(
            sucesso=False,
            status="erro_interno",
            erros=[
                ErroFerramentaResumo(
                    codigo="CHART_FILE_ERROR",
                    campo="plano_de_contas",
                    mensagem=str(exc),
                )
            ],
            mensagem=f"Não foi possível validar contra o plano de contas: {exc}",
        )

    lancamento = LancamentoContabil(
        partidas=partidas_dominio,
        historico=historico,
        justificativa=justificativa,
    )
    validacao = validar_lancamento(lancamento, contas_mapa)

    if not validacao.valido:
        return RegistrarLancamentoOutput(
            sucesso=False,
            status="rejeitado_validacao",
            total_debitos=str(validacao.total_debitos),
            total_creditos=str(validacao.total_creditos),
            erros=[
                ErroFerramentaResumo(
                    codigo=e.codigo,
                    campo=e.campo,
                    mensagem=e.mensagem,
                )
                for e in validacao.erros
            ],
            mensagem=(
                "Lançamento rejeitado pela validação contábil determinística. "
                "Nenhum dado foi persistido. Corrija os erros informados."
            ),
        )

    contas_resolvidas = {
        p.codigo_conta: contas_mapa[p.codigo_conta].nome for p in lancamento.partidas
    }

    try:
        persistido = ledger_repo.salvar(
            lancamento=lancamento,
            contas_resolvidas=contas_resolvidas,
            validacao=validacao,
        )
    except LedgerStorageError as exc:
        return RegistrarLancamentoOutput(
            sucesso=False,
            status="erro_interno",
            erros=[
                ErroFerramentaResumo(
                    codigo="STORAGE_ERROR",
                    campo="persistencia",
                    mensagem=str(exc),
                )
            ],
            mensagem=f"Validação positiva, mas ocorreu falha ao persistir o lançamento: {exc}",
        )

    return RegistrarLancamentoOutput(
        sucesso=True,
        status="registrado",
        lancamento_id=str(persistido.id),
        timestamp_utc=persistido.timestamp_utc.isoformat(),
        partidas=[
            PartidaRegistradaResumo(
                codigo_conta=p.codigo_conta,
                nome_conta=contas_resolvidas[p.codigo_conta],
                tipo=p.tipo.value,
                valor=f"{p.valor:.2f}",
            )
            for p in persistido.lancamento.partidas
        ],
        total_debitos=f"{persistido.total_debitos:.2f}",
        total_creditos=f"{persistido.total_creditos:.2f}",
        historico=persistido.lancamento.historico,
        justificativa=persistido.lancamento.justificativa,
        mensagem="Lançamento contábil validado e registrado com sucesso.",
    )


def make_registrar_lancamento_tool(
    chart_repo: ChartOfAccountsRepository,
    ledger_repo: LedgerRepository,
) -> StructuredTool:
    """Cria a StructuredTool registrar_lancamento ligada aos repositórios."""

    def _run(
        partidas: list[PartidaInput],
        historico: str,
        justificativa: str,
    ) -> str:
        output = executar_registro_lancamento(
            chart_repo,
            ledger_repo,
            partidas=list(partidas),
            historico=historico,
            justificativa=justificativa,
        )
        return output.model_dump_json()

    return StructuredTool.from_function(
        func=_run,
        name="registrar_lancamento",
        description=(
            "Valida deterministicamente (partidas dobradas em Decimal, existência das contas, "
            "valores positivos, histórico e justificativa) e persiste um lançamento contábil. "
            "Sempre consulte os códigos oficiais com consultar_plano_de_contas antes de chamar."
        ),
        args_schema=RegistrarLancamentoInput,
    )
