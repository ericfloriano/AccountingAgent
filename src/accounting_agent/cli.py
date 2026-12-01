"""Interface de linha de comando (CLI) do AccountingAgent 0.4."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from accounting_agent.agents import AccountingAgent, AccountingPlanner, AgentStatus, ExecutionTrace
from accounting_agent.config import ConfigurationError, get_settings
from accounting_agent.domain import ChartOfAccountsRepository, LedgerRepository
from accounting_agent.llm import FallbackLLMRunner, LLMFactory
from accounting_agent.tools import build_accounting_tools


def _configure_logging(verbose: bool) -> None:
    level = logging.INFO if verbose else logging.WARNING
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    # Reduz ruído de bibliotecas HTTP para evitar poluição e exposição acidental
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def _format_final_summary(trace: ExecutionTrace) -> str:
    lines = [
        "",
        "=" * 72,
        f"STATUS FINAL: {trace.status_final.value}",
        f"Iterações: {trace.iteracoes_executadas}/{trace.limite_iteracoes} | "
        f"Ferramentas chamadas: {len(trace.chamadas_ferramentas)} | "
        f"Fallbacks: {len(trace.eventos_fallback)}",
    ]

    if trace.lancamento_registrado:
        reg = trace.lancamento_registrado
        lines.append(f"Lançamento ID: {reg.get('lancamento_id')}")
        lines.append("Partidas registradas:")
        for p in reg.get("partidas", []):
            tipo = str(p.get("tipo", "")).upper()
            lines.append(
                f"  - {tipo:<7} | {p.get('codigo_conta')} {p.get('nome_conta')} | "
                f"R$ {p.get('valor')}"
            )
        lines.append(
            f"Totais: Débitos R$ {reg.get('total_debitos')} == "
            f"Créditos R$ {reg.get('total_creditos')}"
        )
        lines.append(f"Histórico: {reg.get('historico')}")
        lines.append(f"Justificativa: {reg.get('justificativa')}")

    if trace.eventos_fallback:
        lines.append("Eventos de fallback registrados:")
        for ev in trace.eventos_fallback:
            destino = (
                f"{ev.provedor_destino}:{ev.modelo_destino}" if ev.modelo_destino else "nenhum"
            )
            lines.append(
                f"  - [{ev.etapa}] {ev.provedor_origem}:{ev.modelo_origem} -> {destino} "
                f"({ev.motivo})"
            )

    lines.append("-" * 72)
    lines.append("Resposta do agente:")
    lines.append(trace.resposta_final)
    lines.append("=" * 72)
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="accounting-agent",
        description="AccountingAgent 0.4 — planejamento e execução de lançamentos contábeis.",
    )
    parser.add_argument(
        "solicitacao",
        help="Descrição em linguagem natural da operação contábil.",
    )
    parser.add_argument(
        "--max-iterations",
        type=int,
        default=None,
        help="Sobrescreve AGENT_MAX_ITERATIONS para esta execução.",
    )
    parser.add_argument(
        "--chart-path",
        type=Path,
        default=None,
        help="Caminho alternativo para o arquivo JSON do plano de contas.",
    )
    parser.add_argument(
        "--ledger-path",
        type=Path,
        default=None,
        help="Caminho alternativo para o arquivo JSONL de persistência dos lançamentos.",
    )
    parser.add_argument(
        "--save-trace",
        type=Path,
        default=None,
        help="Salva o ExecutionTrace completo em JSON no caminho informado.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="output_json",
        help="Imprime somente o ExecutionTrace completo em JSON no stdout.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Ativa logs detalhados de fallback e execução.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    _configure_logging(verbose=args.verbose)

    try:
        settings = get_settings()
        settings.validate_llm_configuration()
    except ConfigurationError as exc:
        print(f"Erro de configuração: {exc}", file=sys.stderr)
        return 2

    max_iterations = (
        args.max_iterations if args.max_iterations is not None else settings.agent_max_iterations
    )
    chart_repo = ChartOfAccountsRepository(args.chart_path or settings.chart_of_accounts_path)
    ledger_repo = LedgerRepository(args.ledger_path or settings.ledger_path)

    factory = LLMFactory(settings)
    llm_runner = FallbackLLMRunner(factory)
    planner = AccountingPlanner(llm_runner)
    tools = build_accounting_tools(chart_repo, ledger_repo)

    callback = None if args.output_json else print
    agent = AccountingAgent(
        planner=planner,
        llm_runner=llm_runner,
        tools=tools,
        max_iterations=max_iterations,
        event_callback=callback,
    )

    trace = agent.executar(args.solicitacao)

    if args.save_trace:
        args.save_trace.parent.mkdir(parents=True, exist_ok=True)
        args.save_trace.write_text(trace.model_dump_json(indent=2), encoding="utf-8")
        if not args.output_json:
            print(f"\nTrace salvo em: {args.save_trace}")

    if args.output_json:
        print(trace.model_dump_json(indent=2))
    else:
        print(_format_final_summary(trace))

    return 0 if trace.status_final is AgentStatus.COMPLETED else 1


if __name__ == "__main__":
    raise SystemExit(main())
