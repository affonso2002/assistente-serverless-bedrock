"""Entrada HTTP do Assistente Serverless.

A função recebe uma chamada POST, valida os dados e inicia a execução síncrona
(Express) do AWS Step Functions. A resposta do workflow é devolvida ao cliente.
"""

from __future__ import annotations

import json
import os
from typing import Any

import boto3


_step_functions = boto3.client("stepfunctions")
_STATE_MACHINE_ARN = os.environ["STATE_MACHINE_ARN"]
_DEFAULT_KNOWLEDGE_BASE_ID = os.environ.get("KNOWLEDGE_BASE_ID", "")
_MAX_PROMPT_LENGTH = 8_000


def _http_response(status_code: int, payload: dict[str, Any]) -> dict[str, Any]:
    """Monta uma resposta no formato esperado pelo API Gateway HTTP API."""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json; charset=utf-8",
            "Cache-Control": "no-store",
        },
        "body": json.dumps(payload, ensure_ascii=False),
    }


def _read_body(event: dict[str, Any]) -> dict[str, Any]:
    """Lê o corpo JSON tanto de eventos HTTP API quanto de chamadas locais."""
    body = event.get("body", event)

    if isinstance(body, str):
        try:
            body = json.loads(body)
        except json.JSONDecodeError as exc:
            raise ValueError("O corpo da requisição precisa ser um JSON válido.") from exc

    if not isinstance(body, dict):
        raise ValueError("O corpo da requisição precisa ser um objeto JSON.")

    return body


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Valida a pergunta, executa a máquina de estados e retorna o resultado."""
    method = (
        event.get("requestContext", {})
        .get("http", {})
        .get("method", "POST")
    )
    if method != "POST":
        return _http_response(405, {"error": "Utilize o método POST."})

    try:
        body = _read_body(event)
    except ValueError as exc:
        return _http_response(400, {"error": str(exc)})

    prompt = body.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip():
        return _http_response(400, {"error": "Informe uma pergunta no campo 'prompt'."})

    prompt = prompt.strip()
    if len(prompt) > _MAX_PROMPT_LENGTH:
        return _http_response(
            400,
            {"error": f"A pergunta deve ter no máximo {_MAX_PROMPT_LENGTH} caracteres."},
        )

    conversation_history = body.get("conversationHistory", "")
    if not isinstance(conversation_history, (str, list)):
        return _http_response(
            400,
            {"error": "'conversationHistory' deve ser texto ou uma lista de mensagens."},
        )

    knowledge_base_id = body.get("knowledgeBaseId") or _DEFAULT_KNOWLEDGE_BASE_ID
    if not isinstance(knowledge_base_id, str):
        return _http_response(400, {"error": "'knowledgeBaseId' deve ser texto."})

    workflow_input = {
        "prompt": prompt,
        "conversationHistory": conversation_history,
        # A chave sempre existe para simplificar as regras JSONPath do workflow.
        "knowledgeBaseId": knowledge_base_id.strip(),
    }

    try:
        execution = _step_functions.start_sync_execution(
            stateMachineArn=_STATE_MACHINE_ARN,
            input=json.dumps(workflow_input, ensure_ascii=False),
        )
    except Exception:  # A mensagem detalhada fica nos logs da função.
        return _http_response(
            502,
            {
                "error": "Não foi possível iniciar o fluxo de atendimento.",
                "requestId": getattr(context, "aws_request_id", None),
            },
        )

    if execution.get("status") == "SUCCEEDED" and execution.get("output"):
        try:
            result = json.loads(execution["output"])
        except json.JSONDecodeError:
            return _http_response(502, {"error": "O workflow retornou uma resposta inválida."})
        return _http_response(200, result)

    return _http_response(
        502,
        {
            "error": "O assistente não conseguiu concluir o atendimento.",
            "executionStatus": execution.get("status", "UNKNOWN"),
            "requestId": getattr(context, "aws_request_id", None),
        },
    )
