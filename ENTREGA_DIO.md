# Texto para entrega na DIO

Desenvolvi o projeto **Assistente Serverless Multi-Model com AWS Step Functions e Amazon Bedrock**, uma aplicação demonstrativa que utiliza serviços gerenciados da AWS para organizar o fluxo de atendimento de um assistente virtual com IA generativa.

A solução utiliza AWS Lambda para receber e processar as requisições, AWS Step Functions (workflow Express síncrono) para orquestrar as etapas e Amazon Bedrock para executar as análises e gerar as respostas. Duas tarefas de análise são executadas em paralelo: extração de palavras-chave e identificação da necessidade de consultar uma base de conhecimento. Quando necessário e configurado, o fluxo realiza uma recuperação de contexto (RAG) com uma Knowledge Base do Amazon Bedrock antes de gerar a resposta final.

A infraestrutura foi organizada com AWS SAM, incluindo a definição da máquina de estados, as funções Lambda, a API HTTP e as permissões necessárias. Também foram adicionados testes unitários e automação de testes com GitHub Actions.

**Tecnologias:** AWS Step Functions, AWS Lambda, Amazon Bedrock, Amazon Bedrock Knowledge Bases (RAG opcional), Amazon API Gateway, AWS SAM, Python e GitHub Actions.

O projeto foi desenvolvido para fins educacionais, com foco na prática de orquestração serverless, integração com modelos de IA e infraestrutura como código.

**Repositório GitHub:** COLE_AQUI_O_LINK_DO_REPOSITORIO
