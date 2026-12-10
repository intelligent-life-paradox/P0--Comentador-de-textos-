# P0 — Comentador de textos

O Comentador explica um trecho difícil ou um conceito no terminal. Você pode enviar texto em qualquer idioma e indicar o que quer entender. A resposta traz **Em palavras simples**, **Termos importantes** e **Um exemplo**, em português por padrão ou no idioma solicitado.

O LangChain monta o prompt e o LangGraph executa um nó de explicação. Cada pedido válido faz uma chamada de Chat Completions ao provedor escolhido. [Descrição do P0 na Softex](https://softexcps.org.br/trendsia/)

## 1. Instale as dependências

Você precisa de Git e Python 3.11 ou mais recente. A branch de avaliação é `dev`.

**Windows, no PowerShell do VS Code**

```powershell
git clone --branch dev https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-.git
Set-Location P0--Comentador-de-textos-
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip check
```

Se o PowerShell bloquear a ativação, use `.\.venv\Scripts\python.exe` no lugar de `python` nos comandos seguintes, inclusive na instalação. Para confirmar o interpretador ativo, execute `python -c "import sys; print(sys.executable)"` e confira que o caminho termina em `.venv\Scripts\python.exe`.

**Linux ou macOS, no Bash**

```bash
git clone --branch dev https://github.com/intelligent-life-paradox/P0--Comentador-de-textos-.git
cd P0--Comentador-de-textos-
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
```

Se o repositório já estiver clonado, abra a pasta existente e comece pela criação ou ativação da `.venv`.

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

Informe as tarifas de entrada e saída em **USD por milhão de tokens**. Na tabela do plano Developer da Groq consultada em 09/12/2026, `openai/gpt-oss-20b` consta com **US$ 0,17 de entrada** e **US$ 0,36 de saída**. Use a tarifa aplicável ao seu plano e ao modelo escolhido. [Tabela de modelos e tarifas da Groq](https://console.groq.com/docs/models)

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

O valor do registro foi calculado com as tarifas configuradas naquela execução. Use as tarifas vigentes para novos testes.

[Contrato e critérios de aceitação](docs/missao-01-especificacao.md)
