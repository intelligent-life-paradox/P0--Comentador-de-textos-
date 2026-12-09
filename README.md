# P0 — Comentador de textos

Explica no terminal um trecho difícil ou um conceito. Você pode colar texto em qualquer idioma e indicar o que quer entender. A resposta traz um resumo das ideias, os termos essenciais e um exemplo cotidiano. O corpo sai em português por padrão ou no idioma pedido.

O LangChain monta o prompt e chama o modelo. O LangGraph executa um único nó de explicação. Cada pedido faz uma chamada ao Grok, à Groq ou à OpenAI. [Descrição pública do P0](https://softexcps.org.br/trendsia/)

## Instalar e testar sem chave

Na raiz do projeto, em PowerShell 7 com Python 3.11 ou mais recente:

```powershell
python -m venv .venv
$pythonP0 = '.\.venv\Scripts\python.exe'
& $pythonP0 -m pip install -r requirements.txt
& $pythonP0 -m unittest discover -s tests -v
```

Os testes usam um servidor HTTP local com respostas controladas. Em Linux ou macOS, use `.venv/bin/python` e defina as variáveis com `export`.

## Configurar e rodar no terminal

Escolha um dos blocos na mesma sessão. Use um modelo de texto habilitado na sua conta e compatível com Chat Completions.

**Grok** · [API](https://docs.grok.com/developers/model-capabilities/legacy/chat-completions) · [Modelos e preços](https://docs.grok.com/developers/models)

```powershell
$env:LLM_PROVIDER = 'grok'
$env:LLM_MODEL = 'grok-4.7'
$env:XAI_API_KEY = Read-Host -MaskInput 'Chave da API Grok'
```

**OpenAI** · [Modelo de exemplo](https://developers.openai.com/api/docs/models/gpt-5.4-mini) · [Preços](https://developers.openai.com/api/docs/pricing)

```powershell
$env:LLM_PROVIDER = 'openai'
$env:LLM_MODEL = 'gpt-5.4-mini'
$env:OPENAI_API_KEY = Read-Host -MaskInput 'Chave da API OpenAI'
```

**Groq** · [API](https://console.groq.com/docs/openai) · [Modelo e preços](https://console.groq.com/docs/model/openai/gpt-oss-20b)

```powershell
$env:LLM_PROVIDER = 'groq'
$env:LLM_MODEL = 'openai/gpt-oss-20b'
$env:GROQ_API_KEY = Read-Host -MaskInput 'Chave da API Groq'
```

Para calcular o custo quando o provedor não o informar, preencha as tarifas em **USD por milhão de tokens**, com ponto decimal. No Grok, você pode deixar esses campos em branco se a resposta da API informar o custo. Atualize ambas ao trocar de modelo. Depois de iniciar o programa, digite o pedido e pressione Enter.

```powershell
$env:LLM_INPUT_USD_PER_1M = Read-Host 'Tarifa de entrada'
$env:LLM_OUTPUT_USD_PER_1M = Read-Host 'Tarifa de saida'
& $pythonP0 -X utf8 main.py
$LASTEXITCODE
Get-ChildItem respostas/logs -Filter *.json
```

A entrada interativa recebe uma linha. Para vários parágrafos, salve o pedido em UTF-8 e rode `Get-Content -Raw -Encoding utf8 trecho.txt | & $pythonP0 -X utf8 main.py`. As chaves ficam no ambiente da sessão. O programa não carrega arquivos `.env`.

## Testar com um modelo real

Rode `python main.py` com a `.venv` ativa uma vez por caso e cole o pedido em uma linha. Em cada sucesso, abra o Markdown gerado e confira **Em palavras simples**, **Termos importantes** e **Um exemplo**.

| Caso | Pedido | O que conferir |
| --- | --- | --- |
| Hegel | Explique para um iniciante por que, no início da `Ciência da Lógica`, Hegel aproxima o ser puro do nada puro. O que significa “sem determinação”? Dê um exemplo e explique o limite da analogia. | Esclarece o que significa abstrair toda determinação e apresenta uma analogia com seus limites. |
| Flow Matching e difusão | Compare Flow Matching e modelos de difusão para um iniciante. Faça uma tabela Markdown com objetivo do treino, caminho entre ruído e dados e geração. Inclua uma semelhança e um exemplo. | A tabela abre no visualizador Markdown e a comparação identifica diferenças e pontos em comum. |
| Hipótese de Riemann | Explique a hipótese de Riemann para um iniciante. Defina zero não trivial da zeta e a reta de parte real 1/2, explique a relação com números primos e dê uma analogia. | Identifica os zeros não triviais e distingue a conjectura de um resultado demonstrado. |
| Entrada vazia | Pressione Enter sem digitar. | Mensagem pedindo um texto ou conceito, código `2` e nenhuma chamada. |

O comentário aparece no terminal. Cada tentativa de chamar a API cria um JSON próprio em `respostas/logs/`. Quando a resposta é válida, o programa também grava um Markdown em `respostas/respostas_IA/` com o mesmo nome base. Em caso de falha de API, apenas o JSON é salvo. A pasta `respostas/` é criada na primeira chamada e é ignorada pelo Git.

O nome começa com palavras do assunto. Por exemplo, `hipotese-riemann_2026-12-08_22-00-00Z_a1b2c3d4e5f6.md`. A data em UTC e o identificador distinguem respostas de perguntas repetidas.

O JSON registra o identificador da chamada, o provedor, o modelo, a duração em milissegundos, o status, os tokens e o custo. A chave, o pedido e o comentário ficam fora do JSON. Confira `status: ok` e o cálculo em USD: `(tokens de entrada × tarifa de entrada + tokens de saída × tarifa de saída) / 1.000.000`. Quando o Grok informa o custo cobrado, o programa usa esse valor e indica `provider_reported`. A estimativa por tarifas desconsidera descontos de cache e impostos. Se faltarem métricas ou preços, o log traz `cost_usd: null` e indica o motivo em `cost_status`.

[Como o Grok informa o custo](https://docs.grok.com/developers/cost-tracking)

Códigos de saída: `0` em sucesso, `1` em erro de API ou resposta inutilizável e `2` em entrada ou configuração inválida.

[Contrato e critérios de aceitação](docs/missao-01-especificacao.md)
