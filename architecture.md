# Arquitetura e decisões técnicas

## Padrão adotado

O projeto utiliza uma máquina de estados do tipo **Express** com execução síncrona (`StartSyncExecution`). A Lambda HTTP aguarda o resultado da máquina e devolve o JSON ao API Gateway.

O estado `Parallel` inicia duas análises independentes: extração de termos para busca e classificação da necessidade de consultar dados específicos. Os dois ramos usam o modelo definido em `AnalysisModelId`. A resposta final usa `AnswerModelId`, permitindo trocar o modelo de análise sem alterar o restante do código.

## RAG opcional

A consulta à Knowledge Base só ocorre quando a análise identifica necessidade de contexto específico e existe um `KnowledgeBaseId` configurado. A tarefa de recuperação chama `Retrieve` da API Amazon Bedrock Agent Runtime. Os trechos recuperados são adicionados ao prompt final e as localizações encontradas são devolvidas como `sources`.

Se a recuperação falhar, a máquina de estados captura a falha e segue sem contexto. Essa escolha evita que uma indisponibilidade isolada da base impeça uma resposta geral, mas pode não ser adequada a consultas que dependam obrigatoriamente de dados internos. Em um cenário real, avalie retornar erro nesse caso em vez de continuar.

## Estados principais

| Estado | Tipo | Responsabilidade |
|---|---|---|
| `ParallelAnalysis` | Parallel | Executa análise de palavras-chave e decisão de RAG em paralelo. |
| `ShouldRetrieveKnowledge` | Choice | Decide se há necessidade e configuração para recuperar contexto. |
| `RetrieveKnowledge` | Task | Consulta a Knowledge Base por meio da Lambda worker. |
| `SkipRetrieval` | Pass | Define contexto vazio quando RAG não é utilizado. |
| `GenerateAnswer` | Task | Gera a resposta final com o modelo configurado. |
| `BuildResponse` | Pass | Padroniza o contrato JSON de saída. |

## Contrato HTTP

### Requisição

`POST /assistente`

```json
{
  "prompt": "Pergunta do usuário",
  "conversationHistory": "Histórico opcional",
  "knowledgeBaseId": "ID opcional da Knowledge Base"
}
```

`prompt` é obrigatório. `conversationHistory` aceita texto ou lista de mensagens. `knowledgeBaseId` pode ser informado por requisição ou configurado no parâmetro de implantação.

### Resposta de sucesso

```json
{
  "ok": true,
  "answer": "Texto gerado pelo modelo",
  "modelId": "amazon.nova-lite-v1:0",
  "retrievedKnowledge": false,
  "keywords": ["termo", "termo"],
  "sources": []
}
```

## Evoluções possíveis

- Trocar a resposta completa por streaming de tokens usando Lambda Response Streaming e a API de streaming compatível do modelo.
- Adicionar autenticação, controle de taxa e autorização por cliente.
- Persistir sessões e histórico em DynamoDB.
- Incorporar guardrails, filtros de conteúdo e validações específicas do domínio.
- Restringir as políticas IAM aos recursos efetivamente utilizados.
- Avaliar métricas de latência, qualidade e custo por modelo com testes A/B.
