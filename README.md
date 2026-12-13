# Assistente Serverless Multi-Model com AWS Step Functions e Amazon Bedrock

Projeto de estudo que demonstra como construir um assistente virtual usando serviços gerenciados da AWS. O fluxo recebe uma pergunta por HTTP, executa análises em paralelo, decide se precisa consultar uma base de conhecimento e gera uma resposta com um modelo de linguagem do Amazon Bedrock.

> **Escopo:** esta é uma implementação educacional própria, inspirada nos padrões descritos nos materiais oficiais da AWS. A solução inclui a integração e a infraestrutura como código, mas não inclui uma Knowledge Base pronta nem foi implantada em uma conta AWS. A consulta RAG é opcional e depende de uma Knowledge Base configurada na conta do usuário.

## Objetivos de aprendizagem

- Modelar um fluxo de trabalho com AWS Step Functions (workflow Express síncrono).
- Executar tarefas independentes em paralelo com o estado `Parallel`.
- Utilizar `Choice`, `Pass`, `Task` e tratamento de falhas com `Catch`.
- Integrar funções AWS Lambda com o Amazon Bedrock.
- Utilizar diferentes modelos para tarefas diferentes: um modelo leve para análise e outro para a resposta final.
- Implementar recuperação aumentada por geração (RAG) opcional com uma Knowledge Base do Bedrock.
- Expor o fluxo por uma API HTTP e provisionar a infraestrutura com AWS SAM.
- Automatizar testes unitários com GitHub Actions.

## Arquitetura

```mermaid
flowchart TD
    A[Cliente HTTP] --> B[Amazon API Gateway - HTTP API]
    B --> C[Lambda de entrada]
    C --> D[Step Functions - Express síncrono]
    D --> E{Análises em paralelo}
    E --> F[Extrair palavras-chave - Nova Micro]
    E --> G[Decidir se precisa de contexto - Nova Micro]
    F --> H{Precisa de contexto e existe Knowledge Base?}
    G --> H
    H -->|Sim| I[Lambda: consultar Bedrock Knowledge Base]
    H -->|Não| J[Contexto vazio]
    I --> K[Gerar resposta - Nova Lite]
    J --> K
    K --> L[Resposta JSON ao cliente]
```

### Etapas do workflow

1. **Entrada:** a API recebe `prompt`, histórico opcional e, se disponível, o ID de uma Knowledge Base.
2. **Análises paralelas:** duas tarefas independentes usam um modelo leve do Bedrock. Uma extrai palavras-chave; a outra estima se a pergunta depende de conhecimento específico.
3. **Decisão:** o Step Functions avalia a decisão e verifica se há uma Knowledge Base configurada.
4. **Recuperação opcional:** quando necessário e disponível, a Lambda consulta a Knowledge Base e reúne trechos e referências. Se a recuperação falhar, o fluxo segue sem contexto recuperado.
5. **Resposta:** um segundo modelo do Bedrock gera a resposta final em português.
6. **Retorno:** a API devolve a resposta, o modelo utilizado, as palavras-chave e as referências recuperadas.

A execução paralela reduz a duração em relação a executar as duas análises uma depois da outra. O endpoint desta versão, porém, retorna a resposta completa; ele **não implementa streaming de tokens**. O artigo da AWS indicado nas referências apresenta uma arquitetura avançada com resposta em stream.

## Estrutura do projeto

```text
assistente-serverless-bedrock/
├── .github/workflows/tests.yml       # Testes automatizados no GitHub Actions
├── docs/architecture.md              # Detalhes de arquitetura e decisões técnicas
├── examples/request.json             # Exemplo de corpo da requisição
├── scripts/smoke_test.py             # Teste do endpoint implantado
├── src/
│   ├── api.py                        # Entrada HTTP e execução do workflow
│   ├── worker.py                     # Integração com Bedrock e Knowledge Base
│   └── requirements.txt              # Dependências das Lambdas
├── statemachine/assistant.asl.json   # Definição ASL do AWS Step Functions
├── tests/test_worker.py              # Testes unitários sem chamadas à AWS
├── template.yaml                     # Infraestrutura AWS SAM
├── requirements.txt                  # Dependências para testes locais
└── README.md
```

## Serviços e tecnologias

- **AWS Step Functions:** orquestra as etapas do atendimento.
- **AWS Lambda:** executa a entrada HTTP e as tarefas do workflow.
- **Amazon Bedrock:** fornece os modelos de IA generativa.
- **Amazon Bedrock Knowledge Bases:** recuperação de contexto opcional (RAG).
- **Amazon API Gateway HTTP API:** expõe o endpoint `POST /assistente`.
- **AWS SAM / CloudFormation:** provisiona os recursos por infraestrutura como código.
- **Python 3.12:** linguagem das funções Lambda e dos testes.
- **GitHub Actions:** executa os testes a cada push e pull request.

## Pré-requisitos para implantação

1. Uma conta AWS com permissões para criar Lambda, Step Functions, API Gateway, IAM e recursos relacionados.
2. AWS CLI configurada com credenciais e região padrão.
3. AWS SAM CLI instalado.
4. Acesso habilitado no Amazon Bedrock para os modelos escolhidos e disponibilidade deles na região selecionada.
5. Python 3.12 para executar os testes locais.
6. **Opcional:** uma Knowledge Base do Amazon Bedrock já criada e preenchida com documentos. Para usar RAG, tenha em mãos o ID dela e confirme que sua política de acesso permite a recuperação.

Os valores padrão do projeto são `amazon.nova-micro-v1:0` para as análises e `amazon.nova-lite-v1:0` para a resposta final. Os IDs podem ser alterados durante a implantação. A disponibilidade e o acesso aos modelos dependem da região e da configuração da conta AWS.

## Testes locais

Os testes unitários verificam funções auxiliares sem chamar serviços AWS e sem consumir tokens do Bedrock.

No terminal, na pasta do projeto:

```bash
python -m venv .venv
```

Ative o ambiente virtual:

```bash
# Windows PowerShell
.venv\Scripts\Activate.ps1

# Linux ou macOS
source .venv/bin/activate
```

Instale as dependências e execute os testes:

```bash
pip install -r requirements.txt
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Implantação na AWS

Na raiz do projeto, execute:

```bash
sam build
sam deploy --guided
```

Durante a implantação:

- Escolha um nome para o stack.
- Selecione uma região com suporte aos serviços e modelos que serão usados.
- Informe `AnalysisModelId` e `AnswerModelId`, ou mantenha os padrões se estiverem habilitados na sua conta.
- Deixe `KnowledgeBaseId` vazio para executar sem RAG. Para habilitar a recuperação, informe o ID de uma Knowledge Base existente.
- Revise as permissões IAM e confirme a criação dos recursos.

Ao concluir, o CloudFormation exibirá a saída `AssistantApiUrl`. Ela será a URL de acesso ao endpoint.

## Como testar a API

Com a implantação concluída, use a URL exibida no output `AssistantApiUrl`:

```bash
curl -X POST "SUA_URL_ASSISTANT_API" \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Explique o que é AWS Step Functions."}'
```

Ou use o script incluído:

```bash
python scripts/smoke_test.py --url "SUA_URL_ASSISTANT_API"
```

Exemplo de entrada com histórico e Knowledge Base:

```json
{
  "prompt": "Quais são os procedimentos internos para solicitar suporte?",
  "conversationHistory": "O usuário está buscando orientação sobre atendimento.",
  "knowledgeBaseId": "ID_DA_SUA_KNOWLEDGE_BASE"
}
```

Exemplo ilustrativo de resposta:

```json
{
  "ok": true,
  "answer": "Resposta gerada pelo modelo...",
  "modelId": "amazon.nova-lite-v1:0",
  "retrievedKnowledge": true,
  "keywords": ["procedimentos", "suporte", "solicitação"],
  "sources": ["s3://meu-bucket/documento.pdf"]
}
```

Os textos e identificadores acima são exemplos; a resposta real depende da pergunta, dos modelos habilitados e da base de conhecimento configurada.

## Limpeza dos recursos

Para evitar cobranças após os testes, remova a stack criada:

```bash
sam delete
```

Verifique no console da AWS se não ficaram recursos adicionais criados manualmente, como uma Knowledge Base, seu armazenamento ou índices associados.

## Segurança, custos e limitações

- O exemplo não armazena histórico de conversas; ele apenas aceita um histórico opcional enviado na requisição.
- A API não possui autenticação de usuário por padrão. Antes de disponibilizá-la publicamente, adicione autenticação e controles de acesso, por exemplo com Amazon Cognito ou um authorizer apropriado.
- As permissões de Bedrock no template usam `Resource: '*'` para facilitar o primeiro deploy. Em produção, restrinja-as aos modelos e à Knowledge Base necessários.
- As chamadas ao Bedrock geram custos conforme o modelo, tokens e região. A execução do Step Functions Express, as Lambdas e o API Gateway também podem gerar cobranças.
- Defina limites de uso, validação adicional, proteção contra abuso e observabilidade antes de usar em produção.
- A integração de recuperação depende de uma Knowledge Base válida, de seus dados sincronizados e das permissões necessárias. Sem ela, o projeto funciona sem RAG.
- O exemplo é educacional e deve ser revisado e testado na conta AWS de destino antes de qualquer uso real.

## Referências

- [AWS Step Functions](https://aws.amazon.com/pt/step-functions/) — orquestração visual de workflows.
- [AWS Step Functions Examples](https://github.com/aws-samples/aws-stepfunctions-examples) — exemplos oficiais de máquinas de estado.
- [Artigo AWS: Assistente virtual de baixa latência com múltiplos modelos, Serverless e Amazon Bedrock](https://aws.amazon.com/pt/blogs/aws-brasil/como-criar-um-assistente-virtual-de-baixa-latencia-com-multiplos-modelos-usando-serverless-e-amazon-bedrock/) — referência conceitual para análises paralelas, prompt chaining e RAG.
- [Modelos do Amazon Bedrock](https://docs.aws.amazon.com/bedrock/latest/userguide/models-supported.html) — modelos e provedores disponíveis.
- [API Converse do Amazon Bedrock](https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference.html) — documentação da integração utilizada.
- [AWS Serverless Application Model](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/what-is-sam.html) — infraestrutura como código.

## Autor

**Affonso Henrique Carreiro Zardo**
