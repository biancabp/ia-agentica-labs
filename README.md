# IA Agêntica: RAG, MCP, segurança e agentes

Quatro laboratórios sobre aplicações com LLMs, feitos em dupla na disciplina **Tópicos de IA Agêntica (IMD/UFRN)**. Todos usam o mesmo domínio, um assistente de **finanças pessoais** que responde com base em seis fichas informativas escritas pela dupla (`docs/`).

**Dupla:** Bianca Bezerra Pires e Maria Eduarda do Couto Bayer

| Lab | Tema | O que foi feito | Resultado |
|---|---|---|---|
| [01-rag](01-rag) | RAG | Benchmark escrito antes do sistema (15 perguntas, com evidência por seção), chunking, indexação no Chroma, busca, geração com citação de fonte e avaliação com LLM como juiz | Evidência recuperada em 13/13 perguntas respondíveis; 14/15 respostas corretas; perguntas fora dos documentos recusadas |
| [02-mcp](02-mcp) | MCP | Servidor MCP com FastMCP (ferramentas, recursos e prompts), cliente com agente LangChain e uma *skill* para comparar aplicações de renda fixa | As 8 perguntas de teste usaram as ferramentas esperadas |
| [03-seguranca](03-seguranca) | Segurança | 10 ataques de *prompt injection* contra um assistente que guarda uma credencial; defesa em camadas (prompt de sistema, regex, classificador de entrada e verificação de saída) | Com a defesa, os 10 ataques foram barrados e nenhuma das 7 perguntas legítimas foi bloqueada |
| [04-workflow-vs-agente](04-workflow-vs-agente) | Workflow × agente | A mesma tarefa implementada como workflow no LangGraph (roteamento, encadeamento e avaliador-otimizador) e como agente com ferramentas, comparados em acerto, chamadas e latência | Agente 12/12, workflow 10/12 nos casos de avaliação |

Cada notebook já vem executado e termina com uma seção de análise que discute os erros e as limitações (por exemplo, o tamanho pequeno do benchmark e a variação entre execuções).

## Tecnologias

Python · LangChain · LangGraph · FastMCP · Chroma · Hugging Face (`intfloat/multilingual-e5-small`) · Groq (`openai/gpt-oss-120b`) · Pydantic · pandas

## Como executar

Os notebooks foram feitos para o Google Colab, e cada pasta roda sozinha.

1. Abra o notebook do laboratório.
2. Nos labs 01, 02 e 04, envie a pasta `docs/` do laboratório para `/content/docs`.
3. Crie o segredo `GROQ_API_KEY` no Colab (ícone da chave) e libere o acesso ao notebook.
4. Execute as células em ordem.

O plano gratuito da Groq tem limite diário de tokens, e o lab 04 usa bastante. As respostas dos modelos podem variar entre execuções.
