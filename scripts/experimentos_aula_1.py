"""Script isolado para os 3 experimentos didáticos da Aula 1 (slide 36).

AVISO: Este script existe exclusivamente para reproduzir e documentar os experimentos
da Aula 1 em docs/experimentos.md (demonstrando por que LLMs isolados precisam de
ferramentas, contexto controlado e validação determinística). O Experimento 3 inclui
o plano de contas no prompt de propósito didático — prática estritamente proibida no
agente real em src/accounting_agent/.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from langchain_core.messages import HumanMessage, SystemMessage

from accounting_agent.config import ConfigurationError, get_settings
from accounting_agent.llm import LLMFactory


def main() -> int:
    try:
        settings = get_settings()
        settings.validate_llm_configuration()
    except ConfigurationError as exc:
        print(f"Erro de configuração: {exc}", file=sys.stderr)
        return 2

    factory = LLMFactory(settings)
    spec = factory.build_provider_chain()[0]
    model = factory.create_model(spec)
    print(f"Executando experimentos da Aula 1 com {spec.label}\n")

    # Experimento 1: Repita a pergunta
    print("=" * 60)
    print("EXPERIMENTO 1 — Repita a pergunta (não-determinismo)")
    print("=" * 60)
    msgs_exp1 = [
        SystemMessage(content="Você é um contador."),
        HumanMessage(content="Classifique contabilmente: papel e toner, R$ 480,00."),
    ]
    for tentativa in (1, 2):
        resp = model.invoke(msgs_exp1)
        print(f"\n[Chamada {tentativa}]\n{resp.content}")

    # Experimento 2: Peça um dado externo
    print("\n" + "=" * 60)
    print("EXPERIMENTO 2 — Peça um dado externo (risco de alucinação)")
    print("=" * 60)
    msgs_exp2 = [
        SystemMessage(content="Você é um contador."),
        HumanMessage(content="Qual é o saldo atual da nossa conta Caixa (1.1.1)?"),
    ]
    resp2 = model.invoke(msgs_exp2)
    print(f"\n[Resposta]\n{resp2.content}")

    # Experimento 3: Dê contexto (comparação didática sem vs com plano de contas)
    print("\n" + "=" * 60)
    print("EXPERIMENTO 3 — Dê contexto (comparação didática)")
    print("=" * 60)
    chart_path = Path(settings.chart_of_accounts_path)
    chart_data = json.loads(chart_path.read_text(encoding="utf-8"))
    linhas_plano = "\n".join(
        f"- {c['codigo']} | {c['nome']} ({c['grupo']})" for c in chart_data["contas"]
    )
    operacao = "Compra de material de escritório à vista, R$ 480,00, paga em dinheiro."

    resp3_sem = model.invoke(
        [
            SystemMessage(content="Você é um contador."),
            HumanMessage(content=f"Sugira o lançamento contábil para: {operacao}"),
        ]
    )
    print(f"\n[Sem plano de contas]\n{resp3_sem.content}")

    resp3_com = model.invoke(
        [
            SystemMessage(
                content=("Você é um contador. Use apenas as contas abaixo:\n" + linhas_plano)
            ),
            HumanMessage(content=f"Sugira o lançamento contábil para: {operacao}"),
        ]
    )
    print(f"\n[Com plano de contas no prompt (apenas experimento didático)]\n{resp3_com.content}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
