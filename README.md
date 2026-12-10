# P0 — Comentador de textos

O Comentador explica um trecho difícil ou um conceito no terminal. Você pode enviar texto em qualquer idioma e indicar o que quer entender. A resposta traz **Em palavras simples**, **Termos importantes** e **Um exemplo**, em português por padrão ou no idioma solicitado.

O LangChain monta o prompt e o LangGraph executa um nó de explicação. Cada pedido válido faz uma chamada de Chat Completions ao provedor escolhido. [Descrição do P0 na Softex](https://softexcps.org.br/trendsia/)

## 1. Instale as dependências

Você precisa de Git e Python 3.11 ou mais recente. A versão de avaliação está na `main`.

**Windows, no PowerShell do VS Code**

```powershell
git clone --branch main https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-.git
Set-Location P0--Comentador-de-textos-
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
```

Se o PowerShell bloquear a ativação, use `.\.venv\Scripts\python.exe` no lugar de `python` nos comandos seguintes, inclusive na instalação. Para confirmar o interpretador ativo, execute `python -c "import sys; print(sys.executable)"` e confira que o caminho termina em `.venv\Scripts\python.exe`.

**Linux ou macOS, no Bash**

```bash
git clone --branch main https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-.git
cd P0--Comentador-de-textos-
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
```

Se o repositório já estiver clonado, abra a pasta existente e comece pela criação ou ativação da `.venv`.

### Alternativa com Docker

O [Dockerfile](Dockerfile) usa **Python 3.14.5**, a mesma versão usada na verificação do P0, e instala as dependências de [`requirements.txt`](requirements.txt) em uma imagem Linux. O [relatório de execução](docs/relatorio-de-execucao-p0.md) descreve os testes originais no Windows.

Com o Docker ativo, construa na pasta do repositório. Você pode [baixar o ZIP da `main`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/archive/refs/heads/main.zip) e extrair os arquivos para usar o mesmo comando.

```text
docker build -t p0-comentador:local .
```

O Docker também pode baixar o código da `main` e construir a imagem em um comando. [Contexto de construção do Docker](https://docs.docker.com/build/concepts/context/#git-repositories)

```text
docker build -t p0-comentador:local "https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-.git#main"
```

Para baixar a imagem pronta de uma execução bem-sucedida, entre no GitHub, abra o [workflow Docker do P0](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/actions/workflows/docker.yml) e escolha o artefato `p0-comentador-linux-amd64.tar.gz` em **Artifacts**. Essa imagem é para Linux amd64. Para usar outra arquitetura, construa localmente. [Como baixar artefatos do GitHub Actions](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/download-workflow-artifacts)

```text
docker load -i p0-comentador-linux-amd64.tar.gz
docker run --rm --network none p0-comentador:local python -m unittest discover -s tests -v
```

O comando de teste também funciona com a imagem construída localmente e dispensa chave de API. Para fazer uma chamada real à Groq, configure as [variáveis do provedor](#2-configure-o-provedor-no-terminal) nessa aba do PowerShell. O Docker recebe os valores do ambiente ao iniciar o contêiner. [Variáveis no `docker run`](https://docs.docker.com/reference/cli/docker/container/run/#env)

```powershell
$saidaP0 = Join-Path (Get-Location) 'respostas'
New-Item -ItemType Directory -Force -Path $saidaP0 | Out-Null
docker run --rm -it --env LLM_PROVIDER --env LLM_MODEL --env GROQ_API_KEY `
    --env LLM_INPUT_USD_PER_1M --env LLM_OUTPUT_USD_PER_1M --env LLM_TIMEOUT_SECONDS `
    --mount "type=bind,source=$saidaP0,target=/app/respostas" p0-comentador:local
```

Para OpenAI ou Grok, troque `--env GROQ_API_KEY` pela variável de chave do provedor escolhido. O diretório montado guarda respostas e logs após o contêiner encerrar. No Linux, adicione `--user "$(id -u):$(id -g)"` ao executar com uma pasta de saída criada pelo seu usuário.

## 2. Configure o provedor no terminal

Crie uma chave na conta do provedor escolhido. **A Groq com `openai/gpt-oss-20b` foi usada nos testes reais registrados neste repositório.**

| `LLM_PROVIDER` | Exemplo de `LLM_MODEL` | Variável da chave |
| --- | --- | --- |
| `groq` | `openai/gpt-oss-20b` | `GROQ_API_KEY` |
| `grok` | `grok-4.7` | `XAI_API_KEY` |
| `openai` | `gpt-5.4-mini` | `OPENAI_API_KEY` |

[Chaves da Groq](https://console.groq.com/keys) · [Console do Grok](https://console.x.ai/) · [Chaves da OpenAI](https://platform.openai.com/api-keys)

No **PowerShell**, execute o bloco e **cole a chave somente quando aparecer o pedido de entrada**. O campo é mascarado. Para outro provedor, troque os três valores iniciais conforme a tabela.

```powershell
$env:LLM_PROVIDER = 'groq'
$env:LLM_MODEL = 'openai/gpt-oss-20b'
$nomeChave = 'GROQ_API_KEY'

$chaveP0 = Read-Host 'Cole a sua chave da API' -AsSecureString
Set-Item -Path "Env:$nomeChave" -Value ([System.Net.NetworkCredential]::new('', $chaveP0).Password)
Remove-Variable chaveP0
```

No **Bash**, o exemplo equivalente para Groq é:

```bash
export LLM_PROVIDER=groq
export LLM_MODEL=openai/gpt-oss-20b
read -rs -p 'Cole a sua chave da API: ' GROQ_API_KEY
printf '\n'
export GROQ_API_KEY
```

As variáveis valem para a sessão atual. Execute o programa na mesma aba do terminal. Mantenha a chave fora dos comandos copiados para o Git e dos arquivos do repositório.

### Configure o custo estimado

Tarifas de referência consultadas em 09/12/2026, em **USD por milhão de tokens**. Use o preço aplicável ao modelo e ao plano da sua conta.

| Provedor e modelo | Entrada | Saída | Fonte |
| --- | ---: | ---: | --- |
| Groq · `openai/gpt-oss-20b` (Developer) | 0,17 | 0,36 | [Tabela de modelos da Groq](https://console.groq.com/docs/models) |
| OpenAI · `gpt-5.4-mini` | 0,75 | 4,50 | [Preço e níveis de acesso da OpenAI](https://developers.openai.com/api/docs/models/gpt-5.4-mini#pricing) |
| Grok · `grok-4.7` (contexto padrão) | 2,00 | 6,00 | [Preço de referência do Grok](https://docs.grok.com/developers/models/grok-4.7#pricing) |

Na opinião do autor, a opção mais segura para testar sem gastar é o **GPT-OSS 20B (`openai/gpt-oss-20b`) pelo plano gratuito da Groq**. A Groq publica para esse plano **30 requisições por minuto, 1.000 por dia, 8.000 tokens por minuto e 200.000 tokens por dia** para o modelo. Isso dá margem para testes manuais. Confira os limites da sua conta. Atingir um deles pode causar HTTP `429`. [Limites da Groq](https://console.groq.com/docs/rate-limits) · [Planos da Groq](https://console.groq.com/docs/billing-faqs)

O `gpt-5.4-mini` exige um nível de uso habilitado na API da OpenAI. O guia do `grok-4.7` orienta carregar créditos na conta da Grok. Nesses provedores, saldo esgotado ou limite de gastos pode interromper o teste. [Níveis de acesso da OpenAI](https://developers.openai.com/api/docs/models/gpt-5.4-mini#rate-limits) · [Créditos na API do Grok](https://docs.grok.com/developers/quickstart)

O bloco a seguir usa as tarifas do plano Developer da Groq para estimar o **custo equivalente de tabela**. No plano gratuito, o valor estimado do log pode ser positivo mesmo para uma chamada sem cobrança. Se quiser registrar o custo zero por token do plano gratuito da sua conta, configure as duas tarifas como `0` e anote essa escolha na evidência.

```powershell
$env:LLM_INPUT_USD_PER_1M = '0.17'
$env:LLM_OUTPUT_USD_PER_1M = '0.36'
```

No Bash, use `export LLM_INPUT_USD_PER_1M=0.17` e `export LLM_OUTPUT_USD_PER_1M=0.36`. Quando o Grok informa o custo cobrado, o registro usa o valor do provedor. Sem custo informado e sem tarifas, `cost_usd` fica `null` e `cost_status` explica o motivo. [Como o Grok informa o custo](https://docs.grok.com/developers/cost-tracking)

## 3. Execute os três casos de aceitação

Com a `.venv` ativa, rode `python main.py` uma vez por pergunta. Cole uma linha e pressione Enter. Para enviar vários parágrafos de um arquivo UTF-8 pelo PowerShell, use `Get-Content -Raw -Encoding utf8 trecho.txt | python -X utf8 main.py`.

| Caso | Pedido | O que conferir |
| --- | --- | --- |
| Hegel | Explique para um iniciante por que, no início da *Ciência da Lógica*, Hegel aproxima o ser puro do nada puro. O que significa “sem determinação”? Dê um exemplo e explique o limite da analogia. | Esclarece o sentido de abstrair todas as determinações e indica o limite do exemplo. |
| Flow Matching e difusão | Compare os dois em uma tabela Markdown com objetivo do treino, caminho entre ruído e dados e método de geração. Inclua uma semelhança e um exemplo. | A tabela renderiza no visualizador Markdown e distingue semelhanças e diferenças. |
| Hipótese de Riemann | Explique a hipótese, os zeros não triviais da função zeta, a reta de parte real 1/2 e a relação com os números primos. Dê uma analogia. | Define os termos e distingue a conjectura de um resultado demonstrado. |

### Como registrar as três chamadas reais pela Groq

1. No terminal com a `.venv` ativa, configure `LLM_PROVIDER=groq`, `LLM_MODEL=openai/gpt-oss-20b` e `GROQ_API_KEY` conforme a [configuração do provedor](#2-configure-o-provedor-no-terminal). Anote se usou custo equivalente de tabela ou tarifas zeradas do plano gratuito.
2. Rode `python main.py` três vezes, uma por caso da tabela. Depois de cada execução, confira o Markdown e o JSON com o mesmo nome-base, antes de passar para a próxima pergunta.
3. Confira `status: ok`, `http_status: 200`, o modelo, os tokens, a duração e o custo no JSON. Abra a resposta de Flow Matching na prévia Markdown do VS Code e confira se a tabela está legível e compara os três critérios pedidos.
4. Para cada caso, registre o pedido, os nomes dos dois arquivos, os valores do log e uma frase avaliando a explicação. Para os avaliadores, inclua no PR apenas os pares revisados ou os trechos correspondentes em um documento de evidência.

Um log local de Hegel já registra sucesso na Groq. O roteiro de aceitação ainda precisa associar esse caso ao Markdown revisado e registrar as execuções reais de Flow Matching e da hipótese de Riemann. Os testes automatizados cobrem a gravação dos três casos com respostas simuladas.

O programa extrai o texto da resposta e aceita texto simples ou blocos textuais retornados pelo cliente do modelo. Ele valida o conteúdo das três seções e descarta respostas vazias, truncadas ou em formato inválido.

Cada tentativa de API gera um JSON em `respostas/logs/`. Uma resposta válida também gera um Markdown em `respostas/respostas_IA/`. Os arquivos correspondentes têm o mesmo nome-base, com assunto, horário UTC e identificador. No PowerShell, veja o último log assim:

```powershell
$ultimoLog = Get-ChildItem respostas/logs -Filter *.json |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
Get-Content -Raw -LiteralPath $ultimoLog.FullName | ConvertFrom-Json |
    Select-Object model, status, http_status, duration_ms, input_tokens, output_tokens, cost_usd, error_type
```

O custo estimado é `(tokens de entrada × tarifa de entrada + tokens de saída × tarifa de saída) / 1.000.000`. Ele depende das tarifas informadas e é registrado separadamente para cada chamada. A chave, a pergunta e a resposta ficam fora do conteúdo do JSON. Os nomes dos arquivos podem conter termos do pedido. Há exemplos já versionados e o Git ignora novos arquivos gerados em `respostas/`.

## 4. Confira o tratamento de falhas

| Situação | Resultado |
| --- | --- |
| Entrada vazia ou chave ausente | Mensagem no terminal e código de saída `2`, antes da chamada. |
| Chave inválida ou acesso negado (`401`, `403`) | `authentication`, com instrução para conferir chave e permissões. |
| Conexão interrompida ou tempo limite | `network` ou `timeout`. O tempo limite padrão é de 60 segundos e pode ser ajustado com `LLM_TIMEOUT_SECONDS`. |
| Provedor indisponível | `unavailable` para falhas de servidor e para o `498` de capacidade da Groq. Um `504` é classificado como `timeout`. |
| Limite temporário (`429`) | `rate_limit`, com instrução para aguardar. |
| Créditos ou limite de gastos (`429` com código de cota) | `quota_exhausted`, com instrução para conferir o painel do provedor. |
| Resposta sem texto utilizável | `invalid_response`. O programa salva o log da tentativa sem criar um Markdown. |

As falhas de chamada retornam código `1`. Uma explicação válida retorna `0`. O programa faz uma tentativa por pedido e registra uma mensagem própria, sem imprimir o corpo de erro do provedor. [Erros da Groq](https://console.groq.com/docs/errors) · [Erros da OpenAI](https://developers.openai.com/api/docs/guides/error-codes)

## 5. Reproduza os testes e veja a evidência

Execute os testes automatizados na raiz do projeto. Eles usam respostas controladas de um servidor HTTP local, sem credenciais reais:

```text
python -m unittest discover -s tests -v
```

Trechos de [`tests/test_p0.py`](tests/test_p0.py) que conferem o processamento e os erros:

No teste de sucesso, a API simulada sempre devolve a mesma explicação, com **100 tokens de entrada e 40 de saída**. Com as tarifas fixas do teste, isso resulta em **US$ 0,000130000**. As comparações exatas verificam se o programa registra o uso e calcula o custo corretamente com esses dados controlados.

```python
self.assertEqual((codigo, saida), (0, EXPLICACAO))
self.assertEqual((evento["input_tokens"], evento["output_tokens"]), (100, 40))
self.assertEqual(evento["cost_usd"], "0.000130000")
```

```python
self.assertEqual(codigo, 1)
self.assertEqual(evento["error_type"], "quota_exhausted")
self.assertIsNone(evento["cost_usd"])
```

### Resultados observados dos testes de barreira

A suíte passou com **16 testes**. A tabela registra quatro resultados observados com um servidor HTTP local de teste, sem chamadas pagas ou credenciais reais.

| Caso | Mensagem no terminal | Código de saída | HTTP | `error_type` no log |
| --- | --- | ---: | ---: | --- |
| Entrada vazia | Informe um texto ou conceito para explicar. | `2` | — | Sem log de chamada |
| Autenticação inválida | Confira a chave e a permissão para usar o modelo. | `1` | `401` | `authentication` |
| Créditos esgotados | Confira o saldo de créditos e os limites de gastos no painel do provedor. | `1` | `429` | `quota_exhausted` |
| Provedor indisponível | A API está indisponível. Tente novamente mais tarde. | `1` | `503` | `unavailable` |

Nas três falhas HTTP simuladas, o JSON registrou `status: error`, `cost_usd: null` e `cost_status: usage_unavailable`. O servidor de teste retornou apenas o erro, sem métricas de uso. O teste de persistência também verifica que uma falha de API gera um JSON e deixa a pasta de respostas Markdown vazia.

### Exemplo de uma chamada real

Nas chamadas reais à Groq, **os tokens de saída e o custo podem variar mesmo com a mesma pergunta**, porque o modelo pode gerar respostas de tamanhos diferentes. Para conferir a estimativa, use as contagens de tokens daquele log e as tarifas configuradas para a execução.

Está versionado um [log real da Groq](respostas/logs/qual-critica-marcos-lisboa-aos_2026-12-09_01-17-55Z_8fa44e65d8d7.json) e sua [resposta em Markdown](respostas/respostas_IA/qual-critica-marcos-lisboa-aos_2026-12-09_01-17-55Z_8fa44e65d8d7.md). Este recorte mostra o modelo e os valores gravados na execução:

```json
{
  "provider": "groq",
  "model": "openai/gpt-oss-20b",
  "http_status": 200,
  "duration_ms": 3291,
  "input_tokens": 364,
  "output_tokens": 1212,
  "cost_usd": "0.000390900",
  "cost_status": "estimated"
}
```

Os exemplos reais versionados tratam do [teorema do ponto fixo de Banach](respostas/respostas_IA/20261209T011138Z-fe86191231f844d09b5d52cc57434636.md), aplicado a uma contração, e de [uma crítica econômica de Marcos Lisboa](respostas/respostas_IA/qual-critica-marcos-lisboa-aos_2026-12-09_01-17-55Z_8fa44e65d8d7.md), ilustrada com um exemplo sobre preços e produção. Os valores nos logs correspondem às tarifas de entrada e saída configuradas na época, de US$ 0,075 e US$ 0,30 por milhão de tokens. As tarifas vigentes para novos testes estão na [tabela da Groq](https://console.groq.com/docs/models).

**Nota de revisão sobre Banach.** A resposta original usa “espaço de Banach” para um espaço métrico completo em geral. O teorema do ponto fixo vale para contrações de um espaço métrico completo e não vazio em si mesmo. Um espaço de Banach é, especificamente, um espaço vetorial normado completo. [Exemplo do princípio da contração](https://math.mit.edu/~dyatlov/files/2018/stunnote.pdf#page=10) · [Definição de espaço de Banach](https://math.mit.edu/~rbm/18-102-S18/Chapter1.pdf#page=14)

## Declaração de uso de IA

Usei IA como apoio ao desenvolvimento do P0, incluindo tirar dúvidas, escrever os testes automatizados e redigir o README.

## Histórico por nível de entrega

O histórico está agrupado pelo objetivo principal de cada commit.

| Nível | Commits | Entrega |
| --- | --- | --- |
| Inicial | [`5c9fc4a`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/5c9fc4a), [`92459ad`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/92459ad), [`cf4a3b6`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/cf4a3b6), [`dd6599d`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/dd6599d) | Início do repositório, escopo, comportamento esperado e critérios de avaliação. |
| Inicial | [`9c39748`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/9c39748), [`bf817bf`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/bf817bf) | Configuração, entrada e primeiro fluxo funcional em Python com uma API de linguagem. |
| Intermediário | [`bb82777`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/bb82777), [`37282ff`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/37282ff), [`39a7b78`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/39a7b78) | Primeira suíte de testes, organização do fluxo com LangChain e LangGraph e suporte à Groq. |
| Intermediário | [`675da67`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/675da67), [`b6524b6`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/b6524b6), [`1b0a354`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/1b0a354) | Logs automáticos por chamada, respostas em Markdown e tratamento de falhas de API e de comunicação. |
| Avançado | [`64339e0`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/64339e0), [`1663153`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/1663153), [`8175c00`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/8175c00) | Instruções de execução, evidências reais da Groq, fontes de custos e roteiro de aceitação. |
| Avançado | [`ad8c015`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/ad8c015), [`de8486f`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/de8486f), [`e7288e9`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/e7288e9) | Resultados das barreiras, distinção entre métricas simuladas e reais, e relatório de execução. |
| Avançado | [`2326156`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/2326156), [`e4e81c5`](https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-/commit/e4e81c5) | Ambiente Docker com Python 3.14.5, testes no GitHub Actions e imagem para download. |

[Contrato e critérios de aceitação](docs/missao-01-especificacao.md)
