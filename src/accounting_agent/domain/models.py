"""Modelos Pydantic de domínio contábil com precisão exata em Decimal."""

from __future__ import annotations

import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

_BRL_THOUSANDS_RE = re.compile(r"^-?\d{1,3}(\.\d{3})+,\d+$")
_SIMPLE_COMMA_RE = re.compile(r"^-?\d+,\d+$")


def parse_monetary_decimal(raw: object) -> Decimal:
    """Converte valor monetário para Decimal sem passar por float.

    Aceita Decimal, int e str em formato decimal canônico ('2500.00') ou
    formato brasileiro ('2500,00' ou '2.500,00'). Rejeita bool, float e
    valores não finitos (NaN, Infinity).
    """
    if isinstance(raw, (bool, float)):
        raise ValueError(
            "Valores monetários devem usar Decimal ou string decimal, nunca float ou bool."
        )

    if isinstance(raw, Decimal):
        value = raw
    elif isinstance(raw, int):
        value = Decimal(raw)
    elif isinstance(raw, str):
        text = raw.strip()
        if text.startswith(("R$", "r$")):
            text = text[2:].strip()
        if not text:
            raise ValueError("Valor monetário não pode ser vazio.")
        if _BRL_THOUSANDS_RE.match(text):
            text = text.replace(".", "").replace(",", ".")
        elif _SIMPLE_COMMA_RE.match(text):
            text = text.replace(",", ".")
        try:
            value = Decimal(text)
        except InvalidOperation as exc:
            raise ValueError(f"Valor monetário inválido: {raw!r}.") from exc
    else:
        raise ValueError(f"Tipo inválido para valor monetário: {type(raw).__name__}.")

    if not value.is_finite():
        raise ValueError("Valor monetário deve ser um número finito.")

    return value


class GrupoContabil(StrEnum):
    """Grupos contábeis suportados no plano de contas."""

    ATIVO = "Ativo"
    PASSIVO = "Passivo"
    RECEITA = "Receita"
    DESPESA = "Despesa"
    PATRIMONIO_LIQUIDO = "Patrimônio Líquido"


class ContaContabil(BaseModel):
    """Representa uma conta do plano de contas externo."""

    model_config = ConfigDict(frozen=True)

    codigo: str = Field(..., min_length=1)
    nome: str = Field(..., min_length=1)
    grupo: GrupoContabil

    @field_validator("codigo", "nome", mode="before")
    @classmethod
    def _strip_text(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value


class PlanoDeContasArquivo(BaseModel):
    """Schema do arquivo externo data/plano_de_contas.json."""

    model_config = ConfigDict(frozen=True)

    versao: str = Field(..., min_length=1)
    descricao: str = Field(default="")
    contas: list[ContaContabil] = Field(..., min_length=1)


class TipoPartida(StrEnum):
    """Natureza da partida contábil."""

    DEBITO = "debito"
    CREDITO = "credito"


class PartidaContabil(BaseModel):
    """Uma linha de débito ou crédito em um lançamento contábil."""

    model_config = ConfigDict(frozen=True)

    codigo_conta: str = Field(..., min_length=1)
    tipo: TipoPartida
    valor: Decimal

    @field_validator("codigo_conta", mode="before")
    @classmethod
    def _strip_codigo(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("valor", mode="before")
    @classmethod
    def _parse_valor(cls, value: object) -> Decimal:
        return parse_monetary_decimal(value)


class LancamentoContabil(BaseModel):
    """Lançamento contábil composto por partidas dobradas, histórico e justificativa."""

    model_config = ConfigDict(frozen=True)

    partidas: list[PartidaContabil]
    historico: str
    justificativa: str


class ErroValidacao(BaseModel):
    """Erro estruturado retornado pela validação contábil determinística."""

    model_config = ConfigDict(frozen=True)

    codigo: str
    campo: str
    mensagem: str


class ResultadoValidacao(BaseModel):
    """Resultado consolidado da validação determinística de um lançamento."""

    model_config = ConfigDict(frozen=True)

    valido: bool
    total_debitos: Decimal
    total_creditos: Decimal
    erros: list[ErroValidacao] = Field(default_factory=list)


class LancamentoPersistido(BaseModel):
    """Lançamento validado e gravado com metadados de rastreabilidade."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    timestamp_utc: datetime
    lancamento: LancamentoContabil
    contas_resolvidas: dict[str, str]
    total_debitos: Decimal
    total_creditos: Decimal
