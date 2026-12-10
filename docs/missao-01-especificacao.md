# Especificação do Comentador de textos

O P0 ajuda uma pessoa sem formação no assunto a compreender um trecho difícil ou um conceito. A entrada pode estar em qualquer idioma e incluir um pedido de resumo, foco ou nível de detalhe.

- Receber um pedido pelo terminal e rejeitar conteúdo vazio antes da chamada.
- Montar o prompt com LangChain e executar a etapa de explicação com LangGraph. Fazer uma chamada ao Grok, à Groq ou à OpenAI por pedido.
- Exibir **Em palavras simples**, **Termos importantes** e **Um exemplo**. Usar português por padrão e respeitar pedidos de outro idioma no corpo.
- Preservar o sentido e as ressalvas. Reconhecer falta de contexto e explicar os limites de analogias quando fizer diferença.
- Tratar falhas de API e respostas inadequadas. Registrar os metadados e a estimativa de custo sem incluir credenciais ou o conteúdo do pedido.

A suíte automatizada verifica comportamento, erros, formato e custo. A leitura humana de respostas de um modelo real verifica clareza, fidelidade e utilidade do exemplo. Os casos e comandos estão no [README](../README.md#3-execute-os-três-casos-de-aceitação).
