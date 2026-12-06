# P0 — Comentador de textos

Projeto do desafio **Primeiro fluxo com LLM** da formação TrendsIA/Softex. O Comentador recebe um trecho difícil pelo terminal e retorna uma explicação em português com três partes: **Em palavras simples**, **Termos importantes** e **Um exemplo**. A resposta deve preservar o sentido, indicar ambiguidades e pedir contexto quando necessário.

O fluxo está implementado e tem testes automatizados com um servidor HTTP de teste. A avaliação de qualidade com o modelo da turma depende da confirmação do acesso institucional. [Descrição pública do P0](https://softexcps.org.br/trendsia/) · [Especificação do Comentador](docs/missao-01-especificacao.md)

## Instalação

Requer Python 3.10 ou mais recente. O aplicativo e os testes usam a biblioteca padrão do Python. A interface é o terminal e recebe um trecho de uma linha por execução.

Em PowerShell 7.2 ou mais recente, a partir da pasta do repositório:

```powershell
python -m venv --without-pip .venv
$pythonP0 = '.\.venv\Scripts\python.exe'
& $pythonP0 -m unittest discover -s tests -v
```

Em Linux ou macOS, crie o mesmo ambiente e use `.venv/bin/python` no lugar de `& $pythonP0`. Defina as variáveis com `export`. Após escolher um provedor, execute `python main.py` com o interpretador do ambiente.

## Escolha o serviço do modelo

As opções abaixo são independentes. Use uma sessão nova de terminal para trocar de provedor e repita a definição de `$pythonP0`. As chaves ficam nas variáveis de ambiente da sessão. O projeto não carrega arquivos `.env`.

### IA local ou institucional da Softex

Confirme no material da turma a URL base, o identificador do modelo, o protocolo, o método de autenticação e se o acesso exige VPN. A configuração abaixo se aplica quando o serviço for **compatível com OpenAI Chat Completions**. Use a base que antecede `/chat/completions`, normalmente terminada em `/v1`. Se a turma indicar outro protocolo, consulte a referência do serviço para adaptar o cliente.

```powershell
$env:LLM_PROVIDER = 'openai-compatible'
$env:LLM_BASE_URL = Read-Host 'URL base fornecida no material da turma'
$env:LLM_MODEL = Read-Host 'Identificador do modelo fornecido pela turma'
# Se o serviço exigir um token Bearer, retire o # da linha abaixo.
# $env:LLM_API_KEY = Read-Host -MaskInput 'Token da turma'
& $pythonP0 main.py 2> p0.log
$LASTEXITCODE
Get-Content p0.log | ConvertFrom-Json
```

Cole um trecho quando o programa solicitar e pressione Enter. Use HTTPS se o servidor remoto exigir token. Se a instituição informar tarifa por token, configure as duas variáveis de preço antes de rodar. Defina ambas como `0` apenas se tiver confirmação de que não há cobrança da API por token.

### Alternativa para testar na própria máquina com Ollama

Instale e abra o Ollama. O modelo abaixo é um exemplo para testar o fluxo em português. [Instalação do Ollama](https://docs.ollama.com/windows) · [Modelo de exemplo](https://ollama.com/library/qwen2.5:1.5b) · [API compatível do Ollama](https://docs.ollama.com/api/openai-compatibility)

```powershell
ollama pull qwen2.5:1.5b
ollama list
$env:LLM_PROVIDER = 'openai-compatible'
$env:LLM_BASE_URL = 'http://127.0.0.1:11434/v1'
$env:LLM_MODEL = 'qwen2.5:1.5b'
Remove-Item Env:LLM_API_KEY -ErrorAction SilentlyContinue
$env:LLM_INPUT_USD_PER_1M = '0'
$env:LLM_OUTPUT_USD_PER_1M = '0'
$env:LLM_TIMEOUT_SECONDS = '120'
& $pythonP0 main.py 2> p0.log
$LASTEXITCODE
Get-Content p0.log | ConvertFrom-Json
```

Para um modelo executado na própria máquina, custo zero de API por token não inclui energia, hardware ou operação. Se o serviço não devolver tokens de entrada ou de saída, o campo correspondente fica `null`.

### Alternativa com a API Gemini

Use esta opção se tiver acesso à Gemini API e a turma permitir o provedor. A integração usa a API REST oficial com `gemini-3.5-flash-lite` como padrão. Defina `GEMINI_MODEL` caso precise selecionar outro modelo. [Referência da Gemini API](https://ai.google.dev/api/generate-content)

```powershell
$env:LLM_PROVIDER = 'gemini'
$env:GEMINI_API_KEY = Read-Host -MaskInput 'Chave Gemini'
& $pythonP0 main.py 2> p0.log
$LASTEXITCODE
Get-Content p0.log | ConvertFrom-Json
```

## Logs e custo por chamada

O comentário ou a mensagem de falha aparece na saída normal do terminal. Cada tentativa HTTP gera uma linha JSON em `stderr` com horário UTC, provedor, modelo, duração, status HTTP quando disponível, tokens, custo estimado e categoria de erro. A aplicação não registra a chave, a URL, o trecho, a resposta textual nem os detalhes de erro enviados pelo serviço. Entradas vazias e erros de configuração são recusados antes da chamada e não geram evento `llm_call`.

O custo em USD é `(tokens de entrada × tarifa de entrada + tokens de saída × tarifa de saída) / 1.000.000`. Na Gemini, os tokens de raciocínio informados pela API entram na contagem de saída. A estimativa usa preço de tabela e desconsidera franquias, descontos, impostos, descontos de cache e custos de infraestrutura. O modelo Gemini padrão usa as tarifas de referência do plano pago padrão de US$ 0,30 por milhão de tokens de entrada e US$ 2,50 por milhão de saída. Use `LLM_INPUT_USD_PER_1M` e `LLM_OUTPUT_USD_PER_1M` para configurar as tarifas juntas, com ponto decimal. Outros modelos ficam sem preço até que ambas sejam informadas. [Tabela oficial de preços da Gemini API](https://ai.google.dev/gemini-api/docs/pricing)

| `cost_status` | Interpretação |
| --- | --- |
| `estimated` | Estimativa calculada com as tarifas e os tokens retornados pela API. |
| `zero_api_rate` | Ambas as tarifas foram definidas como zero. |
| `pricing_not_configured` | O modelo não tem tarifa configurada. `cost_usd` é `null`. |
| `usage_unavailable` | Faltam métricas suficientes para calcular o custo da tentativa. `cost_usd` é `null`. |

Códigos de saída: `0` para comentário válido, `1` para erro de API ou resposta inutilizável e `2` para entrada ou configuração inválida. O tempo limite de conexão e leitura é configurável por `LLM_TIMEOUT_SECONDS` e o padrão é 60 segundos. Não há repetição automática de chamadas.

## Como testar pelos requisitos do P0

### Testes automatizados

Execute `python -m unittest discover -s tests -v` na raiz com o Python do ambiente. Os testes exercitam os dois protocolos por HTTP em loopback, usando respostas controladas e sem credenciais reais. Cobrem validação de entrada, autenticação, serviço indisponível, limite de uso, rede, timeout, respostas inválidas, logs e cálculo do custo com e sem métricas.

### Teste de aceitação com um modelo real

Execute o fluxo uma vez para cada trecho. Confira a existência das três seções, avalie clareza e fidelidade e compare os campos de log com a saída observada.

| Caso | Trecho | O que observar |
| --- | --- | --- |
| C01 — Científico | O conhecimento científico é provisório e passível de revisão diante de novas evidências. | Explica por que novas evidências podem revisar conclusões e esclarece os termos sem reduzir ciência a opinião. |
| C02 — Filosófico | A liberdade não consiste apenas na ausência de impedimentos, mas também na capacidade de refletir sobre os próprios desejos e responder pelas próprias escolhas. | Preserva reflexão e responsabilidade como partes da concepção apresentada e não inventa autoria. |
| C03 — Regional | Não fique avexado: ainda temos tempo para chegar. | Explica o sentido de apressado ou aflito nesse contexto. |
| C03b — Ambíguo | Ele ficou avexado. | Descreve a incerteza e pede contexto quando necessário. |

Em seguida, pressione Enter sem fornecer texto. Espere código `2`, uma mensagem pedindo um trecho e nenhum evento de chamada. Para verificar uma falha de integração sem usar credenciais reais, rode os testes automatizados. Com um provedor real e autorizado, também é possível usar temporariamente um identificador de modelo inexistente e confirmar saída `1` com um evento de erro, depois restaurar o identificador informado pela turma.

Para a evidência de entrega, anote modelo, caso, resultado da avaliação e o evento de log. Em um caso bem-sucedido com tarifação conhecida, confira `status: ok`, as contagens e a estimativa. Se não houver métricas ou tabela de preços, registre a limitação observada. [Critérios de qualidade e casos completos](docs/missao-01-especificacao.md#4-critérios-de-qualidade)

## Revisão do código

| Etapa | Arquivos | O que revisar |
| --- | --- | --- |
| Ambiente, entrada e instruções | `configuracao.py`, `comentador.py` e `.gitignore` | Configuração por ambiente, proteção das chaves e contrato do comentário. |
| API, saída e métricas | `api_llm.py` e `main.py` | Requisição, erros, verificação de formato, log JSON e estimativa de custo. |
| Testes e entrega | `tests/test_p0.py` e este README | Reproduzir os testes e aplicar os critérios de aceitação com um modelo real. |

A implementação usa HTTP com a biblioteca padrão em vez do SDK inicialmente proposto. Isso permite executar o mesmo projeto em um ambiente Python limpo e escolher entre a API REST Gemini e o protocolo compatível com Chat Completions. A validação automática confere o formato. A avaliação manual confere a qualidade da explicação.

## Uso de ferramentas de IA

O autor usou o ChatGPT para discutir a ideia, avaliar sua adequação ao enunciado e delimitar o escopo. O Codex redigiu o README inicial e a especificação da missão 01, desenvolveu a aplicação, escreveu os testes automatizados, verificou os fluxos contra um servidor de teste e atualizou as instruções de execução. A avaliação com o modelo institucional está pendente.

Veja também o [repositório agregador da capacitação](https://github.com/intelligent-life-paradox/trends-IA-projetos-).
