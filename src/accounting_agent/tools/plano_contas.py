"""Ferramenta consultar_plano_de_contas."""

from __future__ import annotations

from langchain_core.tools import StructuredTool

from accounting_agent.domain.repositories import ChartOfAccountsError, ChartOfAccountsRepository
from accounting_agent.tools.schemas import (
    ConsultarPlanoContasInput,
    ConsultarPlanoContasOutput,
    ContaResumo,
)


def executar_consulta_plano_de_contas(
    chart_repo: ChartOfAccountsRepository,
    *,
    termo: str | None = None,
    grupo: str | None = None,
    codigo: str | None = None,
    listar_todas: bool = False,
) -> ConsultarPlanoContasOutput:
    """Consulta o arquivo externo do plano de contas com tratamento explícito de erros."""
    try:
        contas = chart_repo.consultar(
            termo=termo,
            grupo=grupo,
            codigo=codigo,
            listar_todas=listar_todas,
        )
    except ChartOfAccountsError as exc:
        return ConsultarPlanoContasOutput(
            sucesso=False,
            total=0,
            contas=[],
            erro_codigo="CHART_FILE_ERROR",
            mensagem=str(exc),
        )

    resumos = [ContaResumo(codigo=c.codigo, nome=c.nome, grupo=c.grupo.value) for c in contas]

    if not resumos:
        return ConsultarPlanoContasOutput(
            sucesso=True,
            total=0,
            contas=[],
            mensagem=(
                "Nenhuma conta encontrada para os filtros informados. "
                "Tente outro termo ou use listar_todas=True."
            ),
        )

    return ConsultarPlanoContasOutput(
        sucesso=True,
        total=len(resumos),
        contas=resumos,
        mensagem=f"{len(resumos)} conta(s) encontrada(s).",
    )


def make_consultar_plano_de_contas_tool(
    chart_repo: ChartOfAccountsRepository,
) -> StructuredTool:
    """Cria a StructuredTool consultar_plano_de_contas ligada ao repositório externo."""

    def _run(
        termo: str | None = None,
        grupo: str | None = None,
        codigo: str | None = None,
        listar_todas: bool = False,
    ) -> str:
        output = executar_consulta_plano_de_contas(
            chart_repo,
            termo=termo,
            grupo=grupo,
            codigo=codigo,
            listar_todas=listar_todas,
        )
        return output.model_dump_json()

    return StructuredTool.from_function(
        func=_run,
        name="consultar_plano_de_contas",
        description=(
            "Consulta o plano de contas externo para descobrir códigos e nomes oficiais de contas. "
            "Suporta busca por termo, grupo (Ativo, Passivo, Receita, Despesa), código exato "
            "ou listagem completa (listar_todas=True)."
        ),
        args_schema=ConsultarPlanoContasInput,
    )
