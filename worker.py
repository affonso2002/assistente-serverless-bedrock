"""Tarefas do workflow: análise, recuperação opcional e resposta com Bedrock."""

from __future__ import annotations

import json
import os
import re
from typing import Any

import boto3


_bedrock_runtime = None
_bedrock_agent_runtime = None
_ANALYSIS_MODEL_ID = os.environ.get("ANALYSIS_MODEL_ID", "amazon.nova-micro-v1:0")
_ANSWER_MODEL_ID = os.environ.get("ANSWER_MODEL_ID", "amazon.nova-lite-v1:0")


def _runtime_client():
    """Cria o cliente Bedrock Runtime sob demanda."""
    global _bedrock_runtime
    if _bedrock_runtime is None:
        _bedrock_runtime = boto3.client("bedrock-runtime")
    return _bedrock_runtime


def _agent_runtime_client():
    """Cria o cliente Bedrock Agent Runtime sob demanda."""
    global _bedrock_agent_runtime
    if _bedrock_agent_runtime is None:
        _bedrock_agent_runtime = boto3.client("bedrock-agent-runtime")
    return _bedrock_agent_runtime


def extract_text(response: dict[str, Any]) -> str:
    """Extrai blocos de texto de uma resposta da API Converse."""
    content = response.get("output", {}).get("message", {}).get("content", [])
    return "\n".join(
        block["text"]
        for block in content
        if isinstance(block, dict) and isinstance(block.get("text"), str)
    ).strip()


def parse_json_object(text: str) -> dict[str, Any] | None:
    """Localiza um objeto JSON mesmo quando o modelo inclui texto adicional."""
    decoder = json.JSONDecoder()
    for position, character in enumerate(text):
        if character != "{":
            continue
        try:
            value, _ = decoder.raw_decode(text[position:])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    return None


def fallback_keywords(prompt: str, limit: int = 6) -> list[str]:
    """Gera palavras-chave simples quando a saída estruturada não é válida."""
    stopwords = {
        "a", "as", "o", "os", "um", "uma", "uns", "umas", "de", "do", "da",
        "dos", "das", "em", "no", "na", "nos", "nas", "para", "por", "com",
        "como", "que", "qual", "quais", "quando", "onde", "é", "e", "ou", "me",
        "meu", "minha", "sobre", "ao", "aos", "se", "isso", "essa", "esse",
    }
    words = re.findall(r"[\wÀ-ÿ-]{3,}", prompt.lower())
    unique: list[str] = []
    for word in words:
        if word not in stopwords and word not in unique:
            unique.append(word)
        if len(unique) >= limit:
            break
    return unique


def normalize_keywords(value: Any, prompt: str) -> list[str]:
    """Valida e limita a lista de palavras-chave que veio do modelo."""
    if isinstance(value, list):
        keywords = [item.strip() for item in value if isinstance(item, str) and item.strip()]
        if keywords:
            return keywords[:8]
    return fallback_keywords(prompt)


def _converse(
    *,
    model_id: str,
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 350,
    temperature: float = 0.1,
) -> str:
    """Executa uma inferência usando a API Converse do Amazon Bedrock."""
    response = _runtime_client().converse(
        modelId=model_id,
        system=[{"text": system_prompt}],
        messages=[{"role": "user", "content": [{"text": user_prompt}]}],
        inferenceConfig={"maxTokens": max_tokens, "temperature": temperature},
    )
    text = extract_text(response)
    if not text:
        raise RuntimeError("O modelo não retornou conteúdo textual.")
    return text


def extract_keywords(prompt: str) -> dict[str, Any]:
    """Cria palavras-chave para orientar uma eventual busca na base."""
    raw = _converse(
        model_id=_ANALYSIS_MODEL_ID,
        system_prompt=(
            "Você prepara consultas de busca para um assistente virtual. "
            "Responda somente com JSON válido no formato "
            '{"keywords": ["termo 1", "termo 2"]}. Use até oito termos curtos.'
        ),
        user_prompt=f"Extraia os principais termos desta pergunta: {prompt}",
        max_tokens=120,
    )
    parsed = parse_json_object(raw) or {}
    return {
        "keywords": normalize_keywords(parsed.get("keywords"), prompt),
        "modelId": _ANALYSIS_MODEL_ID,
    }


def decide_knowledge(prompt: str) -> dict[str, Any]:
    """Avalia se a pergunta depende de informações específicas de uma organização."""
    raw = _converse(
        model_id=_ANALYSIS_MODEL_ID,
        system_prompt=(
            "Classifique se a pergunta exige consultar uma base de conhecimento "
            "específica de uma organização, como políticas internas, produtos, "
            "procedimentos ou dados próprios. Para conhecimento geral, responda false. "
            'Responda somente JSON válido: {"needsKnowledge": true} ou '
            '{"needsKnowledge": false}.'
        ),
        user_prompt=f"Pergunta do usuário: {prompt}",
        max_tokens=60,
    )
    parsed = parse_json_object(raw) or {}
    decision = parsed.get("needsKnowledge")
    if isinstance(decision, bool):
        needs_knowledge = decision
    else:
        lowered = raw.strip().lower()
        needs_knowledge = lowered in {"true", "sim", "yes"}
    return {"needsKnowledge": needs_knowledge, "modelId": _ANALYSIS_MODEL_ID}


def retrieve_knowledge(
    knowledge_base_id: str,
    query: str,
    keywords: list[str],
) -> dict[str, Any]:
    """Consulta uma Knowledge Base do Bedrock e prepara contexto e fontes."""
    if not knowledge_base_id.strip():
        return {"context": "", "used": False, "sources": []}

    enriched_query = query
    if keywords:
        enriched_query = f"{query}\nTermos relacionados: {', '.join(keywords)}"

    response = _agent_runtime_client().retrieve(
        knowledgeBaseId=knowledge_base_id,
        retrievalQuery={"text": enriched_query},
        retrievalConfiguration={
            "vectorSearchConfiguration": {"numberOfResults": 4}
        },
    )

    context_parts: list[str] = []
    sources: list[str] = []
    for index, result in enumerate(response.get("retrievalResults", []), start=1):
        content = result.get("content", {}).get("text", "")
        if content:
            context_parts.append(f"[Trecho {index}] {content}")

        location = result.get("location", {})
        source = (
            location.get("s3Location", {}).get("uri")
            or location.get("webLocation", {}).get("url")
            or location.get("customDocumentLocation", {}).get("id")
        )
        if source and source not in sources:
            sources.append(source)

    return {
        "context": "\n\n".join(context_parts),
        "used": bool(context_parts),
        "sources": sources[:8],
    }


def generate_answer(
    prompt: str,
    conversation_history: Any,
    keywords: list[str],
    knowledge_context: str,
) -> dict[str, Any]:
    """Gera a resposta final, utilizando o contexto recuperado quando existir."""
    if isinstance(conversation_history, list):
        history_text = json.dumps(conversation_history, ensure_ascii=False)
    else:
        history_text = str(conversation_history or "")

    context_instruction = (
        "Use o contexto recuperado como fonte prioritária. Não invente fatos que não "
        "estejam no contexto; quando ele não for suficiente, deixe a limitação clara.\n"
        f"Contexto recuperado:\n{knowledge_context}"
        if knowledge_context.strip()
        else "Nenhuma base de conhecimento foi consultada. Responda com conhecimento geral e sinalize incertezas."
    )

    user_prompt = (
        f"Pergunta atual:\n{prompt}\n\n"
        f"Histórico da conversa:\n{history_text or '(sem histórico)'}\n\n"
        f"Palavras-chave identificadas: {', '.join(keywords)}\n\n"
        f"{context_instruction}\n\n"
        "Responda em português do Brasil, com clareza, objetividade e organização."
    )
    answer = _converse(
        model_id=_ANSWER_MODEL_ID,
        system_prompt=(
            "Você é um assistente virtual útil, cordial e responsável. "
            "Responda apenas ao que foi solicitado. Não afirme que consultou fontes "
            "quando nenhuma base de conhecimento foi fornecida."
        ),
        user_prompt=user_prompt,
        max_tokens=900,
        temperature=0.3,
    )
    return {"answer": answer, "modelId": _ANSWER_MODEL_ID}


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Despacha a tarefa solicitada pelo estado atual da máquina."""
    task_type = event.get("taskType")

    if task_type in {"extract_keywords", "decide_knowledge"}:
        prompt = event.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("A tarefa exige um campo 'prompt' válido.")
        if task_type == "extract_keywords":
            return extract_keywords(prompt.strip())
        return decide_knowledge(prompt.strip())

    if task_type == "retrieve":
        knowledge_base_id = event.get("knowledgeBaseId", "")
        query = event.get("query", "")
        keywords = event.get("keywords", [])
        if not isinstance(knowledge_base_id, str) or not isinstance(query, str):
            raise ValueError("Parâmetros inválidos para recuperação de contexto.")
        if not isinstance(keywords, list):
            keywords = []
        return retrieve_knowledge(knowledge_base_id, query, keywords)

    if task_type == "answer":
        prompt = event.get("prompt", "")
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("A tarefa de resposta exige uma pergunta válida.")
        keywords = event.get("keywords", [])
        if not isinstance(keywords, list):
            keywords = []
        return generate_answer(
            prompt=prompt,
            conversation_history=event.get("conversationHistory", ""),
            keywords=keywords,
            knowledge_context=str(event.get("knowledgeContext", "")),
        )

    raise ValueError(f"Tipo de tarefa desconhecido: {task_type!r}")
