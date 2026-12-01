"""Agent Loop explícito, limitado e auditável do AccountingAgent 0.4."""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool

from accounting_agent.agents.planner import AccountingPlanner
from accounting_agent.agents.prompts import EXECUTOR_SYSTEM_PROMPT
from accounting_agent.agents.schemas import (
    AgentStatus,
    ExecutionTrace,
    IteracaoTrace,
    PlanoContabil,
    RegistroChamadaFerramenta,
)
from accounting_agent.llm.factory import FallbackLLMRunner, LLMUnavailableError
from accounting_agent.llm.schemas import FallbackEvent


def _extract_text_content(message: AIMessage) -> str:
    """Extrai texto legível do conteúdo de uma AIMessage."""
    content = message.content
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
        return "\n".join(parts).strip()
    return str(content).strip()


def _parse_json_safe(raw: object) -> dict[str, Any]:
    """Interpreta saída JSON de ferramenta de forma segura para auditoria."""
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
            return {"raw": parsed}
        except json.JSONDecodeError:
            return {"raw": raw}
    return {"raw": str(raw)}


def _canonical_call_signature(name: str, args: dict[str, Any]) -> str:
    """Gera assinatura determinística para detectar chamadas inválidas repetidas."""
    try:
        serialized = json.dumps(args, sort_keys=True, ensure_ascii=False, default=str)
    except TypeError:
        serialized = str(args)
    return f"{name}:{serialized}"


class AccountingAgent:
    """Orquestrador do fluxo Planner -> Agent Loop explícito com ferramentas."""

    def __init__(
        self,
        planner: AccountingPlanner,
        llm_runner: FallbackLLMRunner,
        tools: Sequence[BaseTool],
        *,
        max_iterations: int = 8,
        event_callback: Callable[[str], None] | None = None,
    ) -> None:
        if max_iterations < 1:
            raise ValueError("max_iterations deve ser pelo menos 1.")
        self._planner = planner
        self._llm_runner = llm_runner
        self._tools = list(tools)
        self._tools_by_name: dict[str, BaseTool] = {tool.name: tool for tool in self._tools}
        self._max_iterations = max_iterations
        self._emit = event_callback or (lambda _msg: None)

    def executar(self, solicitacao: str) -> ExecutionTrace:
        """Executa o fluxo completo: planejamento estruturado + Agent Loop com auditoria."""
        run_id = uuid4()
        inicio = datetime.now(UTC)
        fallback_events: list[FallbackEvent] = []
        iteracoes_trace: list[IteracaoTrace] = []
        chamadas: list[RegistroChamadaFerramenta] = []
        erros_recuperados: list[str] = []
        validacao_final: dict[str, Any] | None = None
        lancamento_registrado: dict[str, Any] | None = None

        self._emit(f"[INÍCIO] Run {run_id} | Solicitação: {solicitacao}")

        # 1. Fase de Planejamento (com with_structured_output)
        try:
            plan_result = self._planner.planejar(solicitacao)
        except LLMUnavailableError as exc:
            fallback_events.extend(exc.fallback_events)
            msg = f"Falha na fase de planejamento: {exc}"
            self._emit(f"[ERRO] {msg}")
            return ExecutionTrace(
                run_id=run_id,
                timestamp_inicio_utc=inicio,
                timestamp_fim_utc=datetime.now(UTC),
                solicitacao=solicitacao,
                limite_iteracoes=self._max_iterations,
                eventos_fallback=fallback_events,
                status_final=AgentStatus.FAILED_LLM_UNAVAILABLE,
                resposta_final=msg,
            )

        plano: PlanoContabil = plan_result.output
        fallback_events.extend(plan_result.fallback_events)
        self._log_plan(plano, plan_result.provider, plan_result.model)

        # 2. Preparação do estado explícito do Agent Loop
        messages: list[BaseMessage] = [
            SystemMessage(content=EXECUTOR_SYSTEM_PROMPT),
            HumanMessage(
                content=(
                    f"Solicitação original:\n{solicitacao}\n\n"
                    "Plano estruturado aprovado pelo Planner:\n"
                    f"{plano.model_dump_json(indent=2)}"
                )
            ),
        ]

        nudged_without_registration = False
        had_tool_error = False
        last_error_signature: str | None = None
        repeated_error_count = 0

        # 3. Agent Loop explícito e limitado
        for iteracao in range(1, self._max_iterations + 1):
            self._emit(f"\n[ITERAÇÃO {iteracao}/{self._max_iterations}] Chamando LLM...")
            try:
                llm_result = self._llm_runner.invoke_with_tools(
                    messages=messages,
                    tools=self._tools,
                    etapa="agent_loop",
                    iteracao=iteracao,
                )
            except LLMUnavailableError as exc:
                fallback_events.extend(exc.fallback_events)
                msg = f"Falha de infraestrutura de LLM na iteração {iteracao}: {exc}"
                self._emit(f"[ERRO] {msg}")
                return ExecutionTrace(
                    run_id=run_id,
                    timestamp_inicio_utc=inicio,
                    timestamp_fim_utc=datetime.now(UTC),
                    solicitacao=solicitacao,
                    plano=plano,
                    provedor_planner=plan_result.provider,
                    modelo_planner=plan_result.model,
                    iteracoes_executadas=iteracao,
                    limite_iteracoes=self._max_iterations,
                    iteracoes=iteracoes_trace,
                    chamadas_ferramentas=chamadas,
                    eventos_fallback=fallback_events,
                    erros_recuperados=erros_recuperados,
                    validacao_final=validacao_final,
                    lancamento_registrado=lancamento_registrado,
                    status_final=AgentStatus.FAILED_LLM_UNAVAILABLE,
                    resposta_final=msg,
                )

            fallback_events.extend(llm_result.fallback_events)
            ai_message = llm_result.output
            messages.append(ai_message)

            tool_calls = list(ai_message.tool_calls or [])
            text_content = _extract_text_content(ai_message)
            iteracoes_trace.append(
                IteracaoTrace(
                    iteracao=iteracao,
                    provedor=llm_result.provider,
                    modelo=llm_result.model,
                    tool_calls_solicitadas=[str(tc.get("name", "")) for tc in tool_calls],
                    resumo_resposta=text_content or None,
                )
            )
            self._emit(
                f"  Modelo: {llm_result.provider}:{llm_result.model} | tool_calls={len(tool_calls)}"
            )

            # 3a. Modelo decidiu não chamar mais ferramentas
            if not tool_calls:
                if lancamento_registrado is not None:
                    self._emit("[CONCLUÍDO] Lançamento validado e registrado com sucesso.")
                    return ExecutionTrace(
                        run_id=run_id,
                        timestamp_inicio_utc=inicio,
                        timestamp_fim_utc=datetime.now(UTC),
                        solicitacao=solicitacao,
                        plano=plano,
                        provedor_planner=plan_result.provider,
                        modelo_planner=plan_result.model,
                        iteracoes_executadas=iteracao,
                        limite_iteracoes=self._max_iterations,
                        iteracoes=iteracoes_trace,
                        chamadas_ferramentas=chamadas,
                        eventos_fallback=fallback_events,
                        erros_recuperados=erros_recuperados,
                        validacao_final=validacao_final,
                        lancamento_registrado=lancamento_registrado,
                        status_final=AgentStatus.COMPLETED,
                        resposta_final=text_content or "Lançamento registrado com sucesso.",
                    )

                if plano.informacoes_ausentes:
                    self._emit("[ENCERRADO] Informações essenciais ausentes na solicitação.")
                    return ExecutionTrace(
                        run_id=run_id,
                        timestamp_inicio_utc=inicio,
                        timestamp_fim_utc=datetime.now(UTC),
                        solicitacao=solicitacao,
                        plano=plano,
                        provedor_planner=plan_result.provider,
                        modelo_planner=plan_result.model,
                        iteracoes_executadas=iteracao,
                        limite_iteracoes=self._max_iterations,
                        iteracoes=iteracoes_trace,
                        chamadas_ferramentas=chamadas,
                        eventos_fallback=fallback_events,
                        erros_recuperados=erros_recuperados,
                        validacao_final=validacao_final,
                        lancamento_registrado=None,
                        status_final=AgentStatus.FAILED_MISSING_INFO,
                        resposta_final=text_content
                        or "Não foi possível registrar o lançamento por falta de informações.",
                    )

                if not nudged_without_registration and iteracao < self._max_iterations:
                    nudged_without_registration = True
                    self._emit(
                        "  [AVISO] Modelo respondeu sem registrar lançamento; solicitando ação."
                    )
                    messages.append(
                        HumanMessage(
                            content=(
                                "Nenhum lançamento foi validado e registrado via ferramenta "
                                "'registrar_lancamento' ainda. Execute as ferramentas necessárias "
                                "para consultar o plano de contas e registrar o lançamento, ou "
                                "informe explicitamente qual dado essencial está ausente."
                            )
                        )
                    )
                    continue

                self._emit("[FALHA] Agente encerrou sem registrar lançamento validado.")
                return ExecutionTrace(
                    run_id=run_id,
                    timestamp_inicio_utc=inicio,
                    timestamp_fim_utc=datetime.now(UTC),
                    solicitacao=solicitacao,
                    plano=plano,
                    provedor_planner=plan_result.provider,
                    modelo_planner=plan_result.model,
                    iteracoes_executadas=iteracao,
                    limite_iteracoes=self._max_iterations,
                    iteracoes=iteracoes_trace,
                    chamadas_ferramentas=chamadas,
                    eventos_fallback=fallback_events,
                    erros_recuperados=erros_recuperados,
                    validacao_final=validacao_final,
                    lancamento_registrado=None,
                    status_final=AgentStatus.FAILED_INCOMPLETE,
                    resposta_final=text_content
                    or "Execução encerrada sem registro de lançamento validado.",
                )

            # 3b. Execução explícita das chamadas de ferramentas solicitadas pelo modelo
            for call in tool_calls:
                tool_name = str(call.get("name", ""))
                tool_args = dict(call.get("args", {}) or {})
                tool_call_id = str(call.get("id") or f"call_{iteracao}_{len(chamadas) + 1}")

                self._emit(f"  [TOOL] {tool_name}({json.dumps(tool_args, ensure_ascii=False)})")
                t0 = time.perf_counter()

                if tool_name not in self._tools_by_name:
                    erro_msg = (
                        f"Ferramenta desconhecida: '{tool_name}'. "
                        f"Disponíveis: {sorted(self._tools_by_name.keys())}."
                    )
                    result_dict: dict[str, Any] = {
                        "sucesso": False,
                        "erro_codigo": "UNKNOWN_TOOL",
                        "mensagem": erro_msg,
                    }
                    raw_content = json.dumps(result_dict, ensure_ascii=False)
                    sucesso = False
                    erro_str: str | None = erro_msg
                else:
                    tool = self._tools_by_name[tool_name]
                    try:
                        raw_output = tool.invoke(tool_args)
                        raw_content = (
                            raw_output
                            if isinstance(raw_output, str)
                            else json.dumps(raw_output, ensure_ascii=False, default=str)
                        )
                        result_dict = _parse_json_safe(raw_content)
                        sucesso = bool(result_dict.get("sucesso", True))
                        erro_str = None if sucesso else str(result_dict.get("mensagem", "Erro"))
                    except Exception as exc:
                        erro_str = f"Erro ao executar ferramenta '{tool_name}': {exc}"
                        result_dict = {
                            "sucesso": False,
                            "erro_codigo": "TOOL_EXECUTION_ERROR",
                            "mensagem": erro_str,
                        }
                        raw_content = json.dumps(result_dict, ensure_ascii=False)
                        sucesso = False

                duracao_ms = int((time.perf_counter() - t0) * 1000)
                chamadas.append(
                    RegistroChamadaFerramenta(
                        iteracao=iteracao,
                        tool_call_id=tool_call_id,
                        nome=tool_name,
                        argumentos=tool_args,
                        sucesso=sucesso,
                        resultado=result_dict,
                        erro=erro_str,
                        duracao_ms=duracao_ms,
                    )
                )
                self._emit(
                    f"  [RESULTADO {tool_name}] sucesso={sucesso} "
                    f"({duracao_ms}ms) -> {result_dict.get('mensagem', raw_content[:140])}"
                )

                messages.append(
                    ToolMessage(
                        tool_call_id=tool_call_id,
                        content=raw_content,
                        name=tool_name,
                    )
                )

                if tool_name == "registrar_lancamento":
                    if sucesso and result_dict.get("status") == "registrado":
                        lancamento_registrado = result_dict
                        validacao_final = {
                            "valido": True,
                            "total_debitos": result_dict.get("total_debitos"),
                            "total_creditos": result_dict.get("total_creditos"),
                            "erros": [],
                        }
                        if had_tool_error:
                            erros_recuperados.append(
                                f"Recuperação bem-sucedida na iteração {iteracao} "
                                "após rejeição/erro anterior."
                            )
                    else:
                        validacao_final = {
                            "valido": False,
                            "total_debitos": result_dict.get("total_debitos"),
                            "total_creditos": result_dict.get("total_creditos"),
                            "erros": result_dict.get("erros", []),
                        }

                if not sucesso:
                    had_tool_error = True
                    sig = _canonical_call_signature(tool_name, tool_args)
                    if sig == last_error_signature:
                        repeated_error_count += 1
                    else:
                        last_error_signature = sig
                        repeated_error_count = 1

                    if repeated_error_count >= 2:
                        msg = (
                            f"Execução interrompida na iteração {iteracao}: "
                            f"a chamada inválida '{tool_name}' foi repetida sem correção."
                        )
                        self._emit(f"[FALHA] {msg}")
                        return ExecutionTrace(
                            run_id=run_id,
                            timestamp_inicio_utc=inicio,
                            timestamp_fim_utc=datetime.now(UTC),
                            solicitacao=solicitacao,
                            plano=plano,
                            provedor_planner=plan_result.provider,
                            modelo_planner=plan_result.model,
                            iteracoes_executadas=iteracao,
                            limite_iteracoes=self._max_iterations,
                            iteracoes=iteracoes_trace,
                            chamadas_ferramentas=chamadas,
                            eventos_fallback=fallback_events,
                            erros_recuperados=erros_recuperados,
                            validacao_final=validacao_final,
                            lancamento_registrado=lancamento_registrado,
                            status_final=AgentStatus.FAILED_REPEATED_ERROR,
                            resposta_final=msg,
                        )
                else:
                    last_error_signature = None
                    repeated_error_count = 0

        # 4. Encerramento ao atingir limite máximo de iterações
        if lancamento_registrado is not None:
            resumo = (
                f"Lançamento {lancamento_registrado.get('lancamento_id')} validado e registrado "
                f"(débitos={lancamento_registrado.get('total_debitos')}, "
                f"créditos={lancamento_registrado.get('total_creditos')})."
            )
            self._emit(f"[CONCLUÍDO NO LIMITE] {resumo}")
            return ExecutionTrace(
                run_id=run_id,
                timestamp_inicio_utc=inicio,
                timestamp_fim_utc=datetime.now(UTC),
                solicitacao=solicitacao,
                plano=plano,
                provedor_planner=plan_result.provider,
                modelo_planner=plan_result.model,
                iteracoes_executadas=self._max_iterations,
                limite_iteracoes=self._max_iterations,
                iteracoes=iteracoes_trace,
                chamadas_ferramentas=chamadas,
                eventos_fallback=fallback_events,
                erros_recuperados=erros_recuperados,
                validacao_final=validacao_final,
                lancamento_registrado=lancamento_registrado,
                status_final=AgentStatus.COMPLETED,
                resposta_final=resumo,
            )

        msg_limite = (
            f"Limite máximo de {self._max_iterations} iterações atingido sem "
            "concluir e validar um lançamento contábil. Nenhum dado foi persistido."
        )
        self._emit(f"[LIMITE ATINGIDO] {msg_limite}")
        return ExecutionTrace(
            run_id=run_id,
            timestamp_inicio_utc=inicio,
            timestamp_fim_utc=datetime.now(UTC),
            solicitacao=solicitacao,
            plano=plano,
            provedor_planner=plan_result.provider,
            modelo_planner=plan_result.model,
            iteracoes_executadas=self._max_iterations,
            limite_iteracoes=self._max_iterations,
            iteracoes=iteracoes_trace,
            chamadas_ferramentas=chamadas,
            eventos_fallback=fallback_events,
            erros_recuperados=erros_recuperados,
            validacao_final=validacao_final,
            lancamento_registrado=None,
            status_final=AgentStatus.FAILED_MAX_ITERATIONS,
            resposta_final=msg_limite,
        )

    def _log_plan(self, plano: PlanoContabil, provider: str, model: str) -> None:
        self._emit(f"\n[PLANO GERADO] Modelo: {provider}:{model}")
        self._emit(f"  Operação: {plano.operacao_identificada}")
        self._emit(f"  Valor identificado: {plano.valor_identificado or 'não informado'}")
        meio = plano.meio_pagamento_ou_recebimento or "não informado"
        self._emit(f"  Meio pagamento/recebimento: {meio}")
        self._emit(f"  Intenção contábil: {plano.intencao_contabil}")
        if plano.informacoes_ausentes:
            self._emit(f"  Informações ausentes: {', '.join(plano.informacoes_ausentes)}")
        self._emit("  Etapas planejadas:")
        for etapa in plano.etapas:
            self._emit(
                f"    {etapa.ordem}. [{etapa.ferramenta_sugerida}] {etapa.acao} "
                f"(objetivo: {etapa.objetivo})"
            )
