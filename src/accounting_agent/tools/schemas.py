"""Schemas de entrada e saída das ferramentas expostas ao LLM via bind_tools()."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ConsultarPlanoContasInput(BaseModel):
    """Parâmetros de busca no arquivo externo do plano de contas."""

    termo: str | None = Field(
        default=None,
        description=(
            "Termo de busca parcial no nome ou código da conta "
            "(ex: 'aluguel', 'bancos', 'caixa', 'material', 'clientes')."
        ),
    )
    grupo: str | None = Field(
        default=None,
        description="Filtro por grupo contábil: Ativo, Passivo, Receita ou Despesa.",
    )
    codigo: str | None = Field(
        default=None,
        description="Código exato da conta (ex: '4.1.2').",
    )
    listar_todas: bool = Field(
        default=False,
        description="Se True (ou quando nenhum filtro é informado), retorna todas as contas.",
    )


class ContaResumo(BaseModel):
    """Representação serializada de uma conta retornada pela ferramenta."""

    codigo: str
    nome: str
    grupo: str


class ConsultarPlanoContasOutput(BaseModel):
    """Resposta estruturada da ferramenta consultar_plano_de_contas."""

    sucesso: bool
    total: int
    contas: list[ContaResumo] = Field(default_factory=list)
    erro_codigo: str | None = None
    mensagem: str


class PartidaInput(BaseModel):
    """Partida individual recebida pelo LLM na fronteira de tool calling."""

    codigo_conta: str = Field(
        ...,
        description="Código exato da conta obtido via consultar_plano_de_contas (ex: '4.1.2').",
    )
    tipo: Literal["debito", "credito"] = Field(
        ...,
        description="Natureza da partida: 'debito' ou 'credito'.",
    )
    valor: str = Field(
        ...,
        description=(
            "Valor monetário positivo em formato decimal exato como string (ex: '2500.00')."
        ),
    )


class RegistrarLancamentoInput(BaseModel):
    """Parâmetros da ferramenta registrar_lancamento."""

    partidas: list[PartidaInput] = Field(
        ...,
        min_length=1,
        description="Lista de partidas dobradas (pelo menos um débito e um crédito).",
    )
    historico: str = Field(
        ...,
        description="Descrição objetiva do fato contábil fiel à solicitação do usuário.",
    )
    justificativa: str = Field(
        ...,
        description="Justificativa curta explicando a escolha das contas de débito e crédito.",
    )


class PartidaRegistradaResumo(BaseModel):
    """Resumo serializado de uma partida de um lançamento persistido."""

    codigo_conta: str
    nome_conta: str
    tipo: Literal["debito", "credito"]
    valor: str


class ErroFerramentaResumo(BaseModel):
    """Erro estruturado devolvido pela ferramenta ao agente."""

    codigo: str
    campo: str
    mensagem: str


class RegistrarLancamentoOutput(BaseModel):
    """Resposta estruturada da ferramenta registrar_lancamento."""

    sucesso: bool
    status: Literal["registrado", "rejeitado_validacao", "erro_interno"]
    lancamento_id: str | None = None
    timestamp_utc: str | None = None
    partidas: list[PartidaRegistradaResumo] = Field(default_factory=list)
    total_debitos: str | None = None
    total_creditos: str | None = None
    historico: str | None = None
    justificativa: str | None = None
    erros: list[ErroFerramentaResumo] = Field(default_factory=list)
    mensagem: str
