"""Repositórios de leitura do plano de contas externo e persistência de lançamentos."""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from accounting_agent.domain.models import (
    ContaContabil,
    LancamentoContabil,
    LancamentoPersistido,
    PlanoDeContasArquivo,
    ResultadoValidacao,
)


class ChartOfAccountsError(Exception):
    """Erro ao ler ou validar o arquivo externo do plano de contas."""


class LedgerStorageError(Exception):
    """Erro ao persistir ou ler lançamentos contábeis."""


_SEARCH_STOPWORDS = frozenset(
    {"de", "da", "do", "das", "dos", "com", "em", "para", "por", "conta", "contas"}
)


def _normalize_text(text: str) -> str:
    """Remove acentos e normaliza caixa para buscas determinísticas."""
    decomposed = unicodedata.normalize("NFKD", text)
    without_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", without_accents).strip().casefold()


class ChartOfAccountsRepository:
    """Acesso somente leitura ao plano de contas externo em JSON."""

    def __init__(self, path: Path) -> None:
        self._path = Path(path)

    @property
    def path(self) -> Path:
        return self._path

    def carregar(self) -> list[ContaContabil]:
        """Lê e valida o arquivo JSON do plano de contas."""
        if not self._path.exists():
            raise ChartOfAccountsError(
                f"Arquivo do plano de contas não encontrado em '{self._path}'."
            )
        try:
            raw_text = self._path.read_text(encoding="utf-8")
        except OSError as exc:
            raise ChartOfAccountsError(
                f"Não foi possível ler o arquivo do plano de contas '{self._path}': {exc}"
            ) from exc

        try:
            payload = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise ChartOfAccountsError(
                f"Arquivo do plano de contas '{self._path}' contém JSON inválido: {exc.msg}"
            ) from exc

        try:
            arquivo = PlanoDeContasArquivo.model_validate(payload)
        except ValidationError as exc:
            raise ChartOfAccountsError(
                f"Estrutura inválida no plano de contas '{self._path}': "
                f"{exc.error_count()} erro(s)."
            ) from exc

        seen_codes: set[str] = set()
        for conta in arquivo.contas:
            if conta.codigo in seen_codes:
                raise ChartOfAccountsError(
                    f"Código de conta duplicado no plano de contas: '{conta.codigo}'."
                )
            seen_codes.add(conta.codigo)

        return list(arquivo.contas)

    def obter_mapa_por_codigo(self) -> dict[str, ContaContabil]:
        """Retorna índice {codigo: ContaContabil}."""
        return {conta.codigo: conta for conta in self.carregar()}

    def consultar(
        self,
        *,
        termo: str | None = None,
        grupo: str | None = None,
        codigo: str | None = None,
        listar_todas: bool = False,
    ) -> list[ContaContabil]:
        """Consulta contas por código, grupo, termo ou listagem completa."""
        contas = self.carregar()

        if listar_todas or (not termo and not grupo and not codigo):
            return contas

        filtradas = contas

        if codigo and codigo.strip():
            codigo_alvo = codigo.strip()
            filtradas = [c for c in filtradas if c.codigo == codigo_alvo]

        if grupo and grupo.strip():
            grupo_norm = _normalize_text(grupo)
            filtradas = [c for c in filtradas if _normalize_text(c.grupo.value) == grupo_norm]

        if termo and termo.strip():
            termo_norm = _normalize_text(termo)
            tokens = [t for t in re.split(r"\s+", termo_norm) if t]

            exatas_todos_tokens = [
                c
                for c in filtradas
                if all(
                    tok in _normalize_text(f"{c.codigo} {c.nome} {c.grupo.value}") for tok in tokens
                )
            ]
            if exatas_todos_tokens:
                filtradas = exatas_todos_tokens
            elif len(tokens) > 1:
                tokens_relevantes = [
                    t for t in tokens if len(t) >= 4 and t not in _SEARCH_STOPWORDS
                ]
                ranqueadas: list[tuple[int, ContaContabil]] = []
                for conta in filtradas:
                    texto = _normalize_text(f"{conta.codigo} {conta.nome} {conta.grupo.value}")
                    hits = sum(1 for tok in tokens_relevantes if tok in texto)
                    if hits > 0:
                        ranqueadas.append((hits, conta))
                ranqueadas.sort(key=lambda item: (-item[0], item[1].codigo))
                filtradas = [conta for _, conta in ranqueadas]
            else:
                filtradas = []

        return filtradas


class LedgerRepository:
    """Persistência append-only em JSON Lines para lançamentos validados."""

    def __init__(self, path: Path) -> None:
        self._path = Path(path)

    @property
    def path(self) -> Path:
        return self._path

    def salvar(
        self,
        lancamento: LancamentoContabil,
        contas_resolvidas: dict[str, str],
        validacao: ResultadoValidacao,
    ) -> LancamentoPersistido:
        """Persiste um lançamento somente se a validação determinística for positiva."""
        if not validacao.valido:
            raise ValueError(
                "Recusado: não é permitido persistir lançamento sem "
                "validação determinística positiva."
            )

        registro = LancamentoPersistido(
            id=uuid4(),
            timestamp_utc=datetime.now(UTC),
            lancamento=lancamento,
            contas_resolvidas=contas_resolvidas,
            total_debitos=validacao.total_debitos,
            total_creditos=validacao.total_creditos,
        )

        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a", encoding="utf-8") as fh:
                fh.write(registro.model_dump_json() + "\n")
        except OSError as exc:
            raise LedgerStorageError(f"Erro ao gravar lançamento em '{self._path}': {exc}") from exc

        return registro

    def listar(self) -> list[LancamentoPersistido]:
        """Lê todos os lançamentos já persistidos no arquivo JSONL."""
        if not self._path.exists():
            return []

        registros: list[LancamentoPersistido] = []
        try:
            with self._path.open("r", encoding="utf-8") as fh:
                for line_no, raw_line in enumerate(fh, start=1):
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        registros.append(LancamentoPersistido.model_validate_json(line))
                    except ValidationError as exc:
                        raise LedgerStorageError(
                            f"Registro corrompido na linha {line_no} de '{self._path}'."
                        ) from exc
        except OSError as exc:
            raise LedgerStorageError(f"Erro ao ler lançamentos em '{self._path}': {exc}") from exc

        return registros
