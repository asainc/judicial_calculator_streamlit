# Calculadora Judicial Multi-Documento

Projeto Python para cálculo de débitos judiciais com correção monetária, juros compensatórios, juros moratórios, multa, honorários e art. 523 do CPC. A solução inclui uma aplicação Streamlit preparada para receber vários processos simultaneamente, cada um com seus próprios documentos judiciais, executar extração automática com a API da OpenAI, permitir revisão humana dos parâmetros e auditar a qualidade da extração antes da execução do cálculo.

## Visão geral

Em processos judiciais reais, os dados necessários ao cálculo raramente aparecem em um único arquivo e a operação pode envolver vários processos no mesmo lote. Este projeto foi adaptado para trabalhar com múltiplos processos, mantendo cada conjunto documental isolado por `processo_id`:

- petição inicial: contexto, partes, pedidos e valor alegado;
- extratos ou demonstrativos de pagamento: parcelas, datas de vencimento e valores singelos;
- sentença: critérios definidos em primeiro grau;
- acórdão: eventuais alterações ou confirmações dos critérios;
- outros documentos do processo: documentos complementares usados na revisão manual.

A aplicação consolida os documentos do processo selecionado em um payload compatível com `examples/run_exemplo.py`, preservando a fonte de cada campo por meio de uma trilha de auditoria. Para uploads reais, recomenda-se prefixar os arquivos com o ID do processo, por exemplo `123_peticao.pdf`, `123_extratos.pdf`, `456_sentenca.pdf`.

## Arquitetura

```text
┌─────────────────────────────────────────────────────────────────────┐
│                         Aplicação Streamlit                          │
│  app_streamlit.py                                                    │
│  - menu lateral                                                      │
│  - upload multi-PDF e multi-processo                                  │
│  - seleção por processo e visualizador central                       │
│  - formulário de parâmetros à direita                                │
│  - dashboard de auditoria                                            │
│  - log de alterações                                                 │
│  - execução em lote                                                  │
└───────────────┬───────────────────────────────┬─────────────────────┘
                │                               │
                │                               │
                ▼                               ▼
┌───────────────────────────────┐   ┌─────────────────────────────────┐
│ Extração por IA                │   │ Motor de cálculo                 │
│ src/judicial_calc/ai/          │   │ src/judicial_calc/services/      │
│ - múltiplos arquivos           │   │ - correção monetária             │
│ - JSON Schema estruturado      │   │ - juros                           │
│ - auditoria por campo          │   │ - multa                           │
│ - arquivo/página/evidência     │   │ - honorários                      │
└───────────────┬───────────────┘   │ - art. 523                        │
                │                   └───────────────┬─────────────────┘
                ▼                                   ▼
┌───────────────────────────────┐   ┌─────────────────────────────────┐
│ Fontes de dados                │   │ Saídas                           │
│ src/judicial_calc/data/        │   │ - memória de cálculo             │
│ - planilhas locais de índices  │   │ - resumo consolidado             │
│ - taxas diárias                │   │ - Excel                           │
│ - tabelas auxiliares           │   │ - CSV de lote                     │
└───────────────────────────────┘   └─────────────────────────────────┘
```

## Estrutura de diretórios

```text
.
├── app_streamlit.py
├── README.md
├── requirements.txt
├── pyproject.toml
├── examples/
│   ├── run_exemplo.py
│   ├── run_exemplo.py
│   ├── generate_mock_multi_process_files.py
│   └── processos_mockados/
│       ├── 123/
│       ├── 456/
│       └── lote_processos_mockado.json
├── streamlit_ui/
│   ├── styles.py
│   └── charts.py
├── output/
└── src/judicial_calc/
    ├── ai/
    ├── core/
    ├── data/
    ├── data_sources/
    ├── extraction/
    ├── indices/
    ├── interest/
    ├── io/
    └── services/
```

### Finalidade dos principais diretórios

- `app_streamlit.py`: interface web corporativa da calculadora.
- `examples/`: exemplos executáveis, PDFs mockados e payloads de teste.
- `examples/processos_mockados/`: processos mockados separados por ID, com documentos e payload esperado por processo.
- `src/judicial_calc/ai/`: integração com OpenAI, schema estruturado e normalização do payload.
- `src/judicial_calc/services/`: orquestração do cálculo individual e em lote.
- `src/judicial_calc/interest/`: regras de juros fixos, Taxa Legal, STJ 1368 e tabelas diárias.
- `src/judicial_calc/indices/`: estratégias de correção monetária.
- `src/judicial_calc/data/`: planilhas locais empacotadas com índices e taxas.
- `src/judicial_calc/io/`: exportação do resultado em Excel.
- `output/`: arquivos gerados localmente, como exemplos em Excel.

## Instalação

```bash
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# .venv\Scripts\activate   # Windows

pip install -r requirements.txt
```

## Execução da aplicação Streamlit

```bash
export OPENAI_API_KEY="sua-chave"
streamlit run app_streamlit.py
```

Também é possível configurar a chave em `.streamlit/secrets.toml`:

```toml
OPENAI_API_KEY = "sua-chave"
```

A chave não é exibida no menu da aplicação. A extração automática usa `OPENAI_API_KEY` do ambiente ou de `.streamlit/secrets.toml`. Se a chave não estiver configurada para arquivos enviados pelo usuário, a aplicação mantém os campos sem preenchimento automático para revisão manual.

## Fluxo de uso na aplicação

1. Abra a aplicação com `streamlit run app_streamlit.py`.
2. No menu lateral, envie PDFs de um ou mais processos. Para agrupamento automático, use prefixos como `123_peticao.pdf` e `456_acordao.pdf`.
3. Selecione o `processo_id`; a aplicação exibirá somente os documentos desse processo.
4. Escolha qual arquivo será visualizado no centro da tela.
5. Marque quais arquivos do processo devem entrar na extração automática.
6. A extração por OpenAI ocorre automaticamente quando `OPENAI_API_KEY` está configurada.
7. Revise as parcelas e parâmetros na coluna direita. Se uma parcela tiver sido extraída incorretamente, marque a coluna `Excluir` e confirme em `Excluir parcelas selecionadas`.
8. Confira a aba `Dashboard de auditoria`, usando o filtro digitável de processos para auditoria e cálculo. Quando nenhum processo é selecionado no filtro, o gráfico de acurácia por campo apresenta uma visão consolidada de todos os processos carregados.
9. Execute o cálculo e exporte o Excel.
10. Consulte a aba `Log de alterações`, que registra `processo_id` em cada mudança e exibe os valores completos em uma tabela com rolagem.

### Processos mockados disponíveis

A pasta `examples/processos_mockados/` contém dois processos para teste:

- `123`: petição inicial, extratos de pagamento e sentença;
- `456`: petição inicial, sentença e acórdão.

Para regenerar os arquivos:

```bash
python examples/generate_mock_multi_process_files.py
```

Cada subpasta possui seus PDFs e o arquivo `processo_payload_esperado.json`, usado pela aplicação quando `Usar processos mockados` está selecionado.


## Extração multi-documento com OpenAI

O módulo `src/judicial_calc/ai/document_extraction.py` recebe os documentos selecionados de um único processo e envia todos em uma mesma chamada à API. Quando há vários processos, a aplicação isola a extração por `processo_id`. A função principal é:

```python
extract_calculation_input_from_files(files=[
    {"filename": "peticao.pdf", "content": peticao_bytes, "mime_type": "application/pdf"},
    {"filename": "extratos.pdf", "content": extratos_bytes, "mime_type": "application/pdf"},
    {"filename": "sentenca.pdf", "content": sentenca_bytes, "mime_type": "application/pdf"},
    {"filename": "acordao.pdf", "content": acordao_bytes, "mime_type": "application/pdf"},
])
```

A saída tem quatro blocos:

```json
{
  "parcelas": [],
  "params": {},
  "document_roles": [],
  "extraction_audit": []
}
```

### Regras de prioridade documental

A extração usa as seguintes prioridades:

1. `extratos_pagamento`: fonte preferencial para parcelas, datas e valores singelos.
2. `sentenca`: fonte preferencial para critérios de cálculo definidos em primeiro grau.
3. `acordao`: prevalece sobre a sentença quando houver conflito.
4. `peticao_inicial`: usada como contexto e validação, mas não prevalece sobre decisões.

### Auditoria por campo

Cada campo relevante deve trazer:

- `field_path`: caminho do campo, por exemplo `params.indice`;
- `extracted_value`: valor extraído;
- `source_file`: arquivo-fonte;
- `source_page`: página de onde veio a evidência;
- `confidence`: confiança estimada entre `0` e `1`;
- `evidence`: trecho ou explicação resumida;
- `status`: `extraido`, `padrao_aplicado`, `padrao_confirmado`, `conflito_resolvido` ou `revisar`.

A aba `Dashboard de auditoria` transforma esses dados em métricas e gráficos de qualidade.

## Parâmetros compatíveis com `run_exemplo.py`

O cálculo principal recebe duas estruturas:

```python
parcelas = [
    {"item": 1, "descricao": "...", "data": "2011-01-01", "valor_singelo": "740.00"}
]

params = {
    "mes_atualizacao": "Agosto",
    "ano_atualizacao": 2024,
    "indice": "tjsp_inpc_ipca15_lei_14905",
    "juros_compensatorios_taxa": "0",
    "juros_compensatorios_periodicidade": "mensal",
    "juros_compensatorios_pro_rata": False,
    "juros_compensatorios_tipo": "capitalizacao_simples",
    "juros_compensatorios_data_inicio": None,
    "juros_moratorios_taxa": "1",
    "juros_moratorios_periodicidade": "mensal",
    "juros_moratorios_pro_rata": False,
    "juros_moratorios_tipo": "capitalizacao_simples",
    "juros_moratorios_data_inicio": None,
    "juros_moratorios_sobre_compensatorios": False,
    "incidir_multa_sobre_juros_compensatorios": False,
    "incidir_multa_sobre_juros_moratorios": False,
    "incidir_multa_sobre_parcelas_a_vencer": False,
    "incidir_honorarios_sobre_multa": False,
    "multa_percentual": "0",
    "honorarios": "0",
    "honorarios_tipo": "percentual",
    "art_523": "nao_aplicar"
}
```

## Opções de juros disponíveis na interface

A interface inclui, entre outras, as seguintes opções:

- `capitalizacao_simples`;
- `capitalizacao_composta`;
- `sem_juros`;
- `taxa_legal_14905`;
- `juros_moratorios_stj1368_lei_14905`;
- `taxa_legal_diaria_selic_ipcae`;
- `taxa_legal_12_aa_6_aa`, exibida como `Taxa Legal/art.406 CC: a partir de 30/08/24; antes 12% ou 6% a.a.`;
- `juros_moratorios_ctn_lei_14905`.

## Opções de multa, honorários e art. 523

A aplicação expõe os seguintes campos:

- `multa_percentual`;
- `incidir_multa_sobre_juros_compensatorios`;
- `incidir_multa_sobre_juros_moratorios`;
- `incidir_multa_sobre_parcelas_a_vencer`;
- `honorarios`;
- `honorarios_tipo`;
- `incidir_honorarios_sobre_multa`;
- `art_523` com as opções:
  - `nao_aplicar`;
  - `aplicar_multa`;
  - `aplicar_multa_honorarios`.

## Ordem de execução das funções até o cálculo final

### 1. `extract_calculation_input_from_files`

Arquivo: `src/judicial_calc/ai/document_extraction.py`

Recebe vários arquivos do mesmo processo, envia à API da OpenAI e retorna payload estruturado.

Entrada:

```python
files = [{"filename": "sentenca.pdf", "content": b"...", "mime_type": "application/pdf"}]
```

Saída:

```python
{
    "parcelas": [...],
    "params": {...},
    "document_roles": [...],
    "extraction_audit": [...]
}
```

### 2. `normalize_extracted_payload`

Arquivo: `src/judicial_calc/ai/document_extraction.py`

Completa campos ausentes com valores padrão seguros para a calculadora.

Entrada:

```python
{"params": {"ano_atualizacao": 2024}}
```

Saída:

```python
{"parcelas": [...], "params": {"ano_atualizacao": 2024, ...}}
```

### 3. `calcular_debitos`

Arquivo: `src/judicial_calc/services/calculation_service.py`

Orquestra todo o cálculo. Primeiro normaliza datas e parâmetros, depois pré-carrega tabelas, calcula cada parcela e consolida o resumo.

Entrada:

```python
resultado = calcular_debitos(parcelas, **params)
```

Saída:

```python
resultado.memoria  # DataFrame detalhado por parcela
resultado.resumo   # DataFrame de totais
resultado.parametros
```

### 4. `obter_fator_correcao`

Arquivo: `src/judicial_calc/services/calculation_service.py`

Calcula o fator de correção monetária de cada parcela, conforme o índice selecionado.

Entrada:

```python
indice="tjsp_inpc_ipca15_lei_14905"
data_parcela="2011-01-01"
competencia_atualizacao="2024-08"
```

Saída:

```python
Decimal("...")  # fator multiplicativo de correção
```

### 5. `calcular_juros`

Arquivo: `src/judicial_calc/interest/service.py`

Seleciona a regra de juros aplicável: juros fixos, Taxa Legal, STJ 1368, CTN/Lei 14.905 ou taxa diária local.

Entrada:

```python
valor_base=Decimal("1000.00")
tipo="capitalizacao_simples"
taxa="1"
periodicidade="mensal"
```

Saída:

```python
(Decimal("..."), Decimal("..."), Decimal("..."))
# juros, percentual decimal acumulado, quantidade de períodos
```

### 6. `_calcular_multa_linha`

Arquivo: `src/judicial_calc/services/calculation_service.py`

Calcula a multa comum informada pelo usuário e usa os checkboxes para decidir se a base inclui juros compensatórios, juros moratórios e parcelas a vencer.

### 7. `_calcular_honorarios_informados`

Arquivo: `src/judicial_calc/services/calculation_service.py`

Calcula honorários informados pelo usuário como valor fixo ou percentual. Quando `incidir_honorarios_sobre_multa=True`, inclui a multa comum na base.

### 8. `_aplicar_art_523_na_memoria`

Arquivo: `src/judicial_calc/services/calculation_service.py`

Aplica a multa legal de 10% e, se selecionado, honorários legais de 10% do art. 523, rateando os valores por parcela para preservar o total exato.

### 9. `_montar_resumo`

Arquivo: `src/judicial_calc/services/calculation_service.py`

Monta o resumo final com total singelo, total atualizado, juros, multa, honorários, art. 523 e total geral.

## Exemplo executável

```bash
PYTHONPATH=src python examples/run_exemplo.py
```

O exemplo usa:

- valor base: duas parcelas de `740.00`;
- datas base: `2011-01-01` e `2011-02-01`;
- competência de atualização: `Agosto/2024`;
- índice: `tjsp_inpc_ipca15_lei_14905`;
- juros moratórios: `1%` ao mês, capitalização simples;
- juros compensatórios: `0%`;
- multa: `0%`;
- honorários: `0`;
- art. 523: `nao_aplicar`.

Resultado esperado do exemplo original:

```text
total_geral = 8395.27
```

## Execução em lote para milhares de cálculos

A função `calcular_debitos_em_lote` fica em `src/judicial_calc/services/batch.py`.

Entrada:

```python
processos = [
    {
        "processo_id": "0001",
        "parcelas": [...],
        "params": {...}
    }
]
```

Execução:

```python
from judicial_calc.services.batch import calcular_debitos_em_lote

resumo = calcular_debitos_em_lote(processos, max_workers=4)
```

Saída:

```python
DataFrame com uma linha por processo e os principais totais.
```

Na interface, a aba `Execução em lote` permite carregar um JSON nesse formato e exportar o resultado em CSV.

## Logs e auditoria

A aplicação mantém um log em sessão sempre que um campo é alterado na interface. O log contém:

- `processo_id`;
- data/hora;
- origem da alteração;
- campo alterado;
- valor anterior;
- novo valor.

A aba `Log de alterações` mostra a tabela em área responsiva com rolagem vertical e horizontal para permitir a leitura completa de textos longos. O log também pode ser exportado em CSV.

## Dashboard

A aba `Dashboard de auditoria` apresenta:

- quantidade de campos auditados;
- acurácia estimada média por campo;
- campos com confiança abaixo de 80%;
- quantidade de arquivos citados como fonte;
- gráfico de acurácia estimada por campo, consolidado por campo quando nenhum processo específico estiver selecionado;
- gráfico de evidências por arquivo;
- componentes do total calculado;
- total por parcela.

Para documentos reais, a acurácia exibida é uma estimativa baseada no campo `confidence` retornado pela extração. Para produção, recomenda-se criar uma base de validação com gabarito humano e comparar os valores extraídos com esse gabarito.

## Onde alterar cada regra

- Opções exibidas na tela: `app_streamlit.py`.
- Prompt e schema da extração: `src/judicial_calc/ai/document_extraction.py`.
- Regras de juros: `src/judicial_calc/interest/`.
- Regras de multa, honorários e art. 523: `src/judicial_calc/services/calculation_service.py`.
- Índices e fontes de correção: `src/judicial_calc/indices/` e `src/judicial_calc/data_sources/`.
- Planilhas locais: `src/judicial_calc/data/`.
- Exportação em Excel: `src/judicial_calc/io/excel.py`.
- Arquivos mockados: `examples/generate_mock_multi_process_files.py` e `examples/processos_mockados/`.
- Identidade visual Streamlit: `streamlit_ui/styles.py`, `streamlit_ui/charts.py` e `.streamlit/config.toml`.

### Onde alterar cores e tamanhos da interface Streamlit

A estilização da aplicação está centralizada em `streamlit_ui/styles.py`. O arquivo foi comentado por área da interface para facilitar manutenção sem alterar o motor de cálculo.

Principais pontos:

- Paleta global: variáveis CSS em `:root`, como `--bradesco-red`, `--bradesco-red-dark`, `--bradesco-gray-text`, `--bradesco-card` e `--bradesco-border`.
- Menu esquerdo: seção `MENU ESQUERDO - FUNDO, TEXTOS E LABELS`.
- Botões do menu esquerdo: seção `MENU ESQUERDO - BOTÕES`.
- Campos `Processo`, `Arquivo exibido no centro`, `Arquivos usados na extração` e `Documento para download`: seção `MENU ESQUERDO - SELECTBOX / MULTISELECT`.
- Campos da aba `Cálculo e documentos`: seção `CAMPOS DO CONTEÚDO PRINCIPAL - ABA CÁLCULO E DOCUMENTOS`.
- Cards e gráficos da aba `Dashboard de auditoria`: seção `CARDS, MÉTRICAS, TABELAS E GRÁFICOS - DASHBOARD/LOG/LOTE`.
- Tabela da aba `Log de alterações`: seção `ABA LOG DE ALTERAÇÕES - TABELA RESPONSIVA COM ROLAGEM`.

O carregamento dos índices disponíveis na tela também foi cacheado em `get_available_indices_df()`, reduzindo releituras desnecessárias durante reruns do Streamlit. Essa otimização atua apenas na visualização e não altera a lógica de cálculo.

## Regenerar os PDFs mockados

```bash
python examples/generate_mock_multi_process_files.py
```

Esse comando recria a estrutura `examples/processos_mockados/`, incluindo documentos e payloads dos processos de teste `123` e `456`, além do arquivo `lote_processos_mockado.json`.

## Validação técnica

Comandos recomendados:

```bash
python -m compileall -q src app_streamlit.py examples
PYTHONPATH=src python examples/run_exemplo.py
```

## Observações de produção

- A extração por IA deve sempre ser revisada antes do cálculo final.
- Campos com baixa confiança devem ser conferidos manualmente no PDF.
- Em produção, recomenda-se persistir logs e payloads em banco de dados.
- Para milhares de cálculos, prefira execução em lote com payloads já validados.
- Quando a regra jurídica exigir tabela oficial ou atualização diária, confirme se a planilha local cobre todo o período ou se o ambiente possui acesso à fonte oficial configurada.

## Exemplo de uso pela aplicação Streamlit

Esta seção complementa a documentação do projeto sem alterar o funcionamento do motor de cálculo localizado em `src/judicial_calc/`. A aplicação Streamlit é apenas a camada de visualização, revisão e auditoria.

### 1. Instalar dependências e iniciar a aplicação

```bash
pip install -r requirements.txt
streamlit run app_streamlit.py
```

Para habilitar extração automática com OpenAI, configure a chave antes de iniciar:

```bash
export OPENAI_API_KEY="sua-chave"
# opcional: export OPENAI_MODEL="gpt-4o-mini"
streamlit run app_streamlit.py
```

Também é possível usar `.streamlit/secrets.toml`:

```toml
OPENAI_API_KEY = "sua-chave"
OPENAI_MODEL = "gpt-4o-mini"
```

### 2. Usar processos mockados

Na aba **Cálculo e documentos**, mantenha marcada a opção **Usar processos mockados**. O menu esquerdo exibirá a caixa **Processo** com os IDs disponíveis em `examples/processos_mockados/`, por exemplo:

- `123`: petição inicial, extratos de pagamento e sentença;
- `456`: petição inicial, sentença e acórdão.

Ao selecionar um processo, a aplicação mostra somente os documentos vinculados a esse `processo_id`. O seletor **Arquivo exibido no centro** define qual PDF aparece no painel central. O campo **Arquivos usados na extração** define quais documentos entram na leitura automática ou no payload mockado.

### 3. Enviar documentos reais de vários processos

Para arquivos reais, desmarque **Usar processos mockados** e envie PDFs com o ID do processo no início do nome do arquivo. Exemplos:

```text
123_peticao_inicial.pdf
123_extratos_pagamento.pdf
123_sentenca.pdf
456_peticao_inicial.pdf
456_acordao.pdf
```

A aplicação agrupa os documentos pelo prefixo do arquivo. Assim, ao selecionar o processo `123`, somente os documentos iniciados por `123` aparecem nos seletores e no visualizador.

### 4. Revisar parcelas e parâmetros

Na coluna direita da aba **Cálculo e documentos**:

- revise a tabela **Parcelas extraídas**;
- edite diretamente item, descrição, data, valor, arquivo-fonte, página e confiança;
- clique em **Salvar alterações na tabela** para gravar as edições no payload do processo;
- marque a coluna **Excluir** para remover parcelas lidas incorretamente;
- clique em **Excluir selecionadas** para confirmar a exclusão;
- use **Recarregar extração** para descartar alterações ainda não salvas e voltar ao payload extraído/salvo;
- revise juros, índice, multa, honorários e art. 523 antes de clicar em **Calcular débito**.

A tabela de parcelas fica dentro de um formulário Streamlit. Isso evita que a aplicação execute novamente a cada célula digitada e reduz travamentos em edições sucessivas. As alterações só são consolidadas no payload ao clicar em **Salvar alterações na tabela** ou **Excluir selecionadas**. O botão **Calcular débito** usa as parcelas já salvas; portanto, salve a tabela antes de calcular. A altura do editor foi ajustada para exibir aproximadamente 5 linhas visíveis por vez, com rolagem para conjuntos maiores.

Quando a OpenAI não estiver configurada ou quando algum valor não for localizado nos documentos, a aplicação mantém os campos vazios ou editáveis para revisão manual, sem inventar parâmetros.

### 5. Auditar a extração e o cálculo

Na aba **Dashboard de auditoria**:

- use **Filtrar processos para cálculo e auditoria** para digitar e selecionar um ou mais processos;
- se nenhum processo for selecionado, os gráficos consolidam todos os processos carregados;
- revise a acurácia estimada por campo, evidências por arquivo e componentes do total calculado.

Na aba **Log de alterações**, cada edição feita na interface é registrada com `processo_id`, horário, origem, campo alterado, valor anterior e valor novo.

### 6. Onde alterar a aparência da aplicação Streamlit

A camada visual foi separada do motor de cálculo:

- `streamlit_ui/styles.py`: cores, fundos, fontes, espaçamentos, botões, inputs, checkboxes, abas e tabela de log;
- `streamlit_ui/charts.py`: cores e estilo dos gráficos Altair usados no Dashboard;
- `.streamlit/config.toml`: tema base do Streamlit.

Dentro de `streamlit_ui/styles.py`, cada bloco CSS possui comentários indicando qual aba ou elemento é afetado. Exemplos:

- `.block-container`: altera o espaçamento superior/inferior da aplicação;
- `MENU ESQUERDO - SELECTBOX / MULTISELECT`: altera os campos **Processo**, **Arquivo exibido no centro**, **Arquivos usados na extração** e **Documento para download**;
- `ABA CÁLCULO E DOCUMENTOS / MENU ESQUERDO`: altera especificamente os valores selecionados em **Arquivos usados na extração**;
- `CARDS, MÉTRICAS, TABELAS E GRÁFICOS`: altera cards e áreas visuais do Dashboard;
- `ABA LOG DE ALTERAÇÕES`: altera a tabela responsiva com rolagem.


### 7. Atualização dinâmica do Dashboard após revisões manuais

A partir desta versão, o **Dashboard de auditoria** sempre lê o estado atual salvo na sessão da aplicação. Quando o usuário altera parâmetros ou salva/exclui parcelas na aba **Cálculo e documentos**, a aplicação atualiza o payload do processo ativo, registra a alteração no log e invalida os caches visuais do Dashboard.

Com isso:

- campos revisados manualmente passam a aparecer na auditoria com status `revisado_manual`;
- a acurácia estimada passa a cair a cada revisão manual do mesmo campo, usando a regra `max(0, min(confiança_original, 1 - 0.20 * quantidade_de_revisões))`;
- campos removidos manualmente passam a aparecer com status `removido_manual`;
- o gráfico **Acurácia estimada por campo** deixa de ficar preso aos valores carregados na inicialização;
- os gráficos **Componentes do total** e **Total por parcela** são recalculados com cache baseado no payload atual, evitando recálculo desnecessário quando nada mudou;
- para manter fluidez em bases grandes, quando houver mais de 50 processos carregados sem filtro, a aplicação solicita a seleção de processos específicos antes de calcular os gráficos de valores.

Essa atualização continua restrita à camada Streamlit. O motor de cálculo em `src/judicial_calc/` permanece inalterado.

### 8. Personalização granular da interface Streamlit e textos em português

Nesta versão, os textos nativos do componente de upload de arquivos do Streamlit foram traduzidos visualmente para português do Brasil:

- `Drag and drop files here` → **Arraste e solte os arquivos aqui**;
- `Limit 200MB per file • PDF` → **Limite de 200 MB por arquivo • PDF**;
- `Browse files` → **Selecionar arquivos**.

A tradução está em `streamlit_ui/styles.py`, no bloco **MENU ESQUERDO / UPLOADER**. O Streamlit não expõe esses textos como parâmetros do `st.file_uploader`, por isso a solução usa CSS para ocultar o texto padrão em inglês e substituir por pseudoelementos `::before`, `::after` e `button::after`.

Para facilitar ajustes futuros, o arquivo `streamlit_ui/styles.py` agora possui tokens separados por elemento. Cada token controla um aspecto visual específico, como cor do texto, fundo, borda, preenchimento, raio, tamanho de fonte e peso da fonte.

Exemplos de tokens úteis:

```css
--sidebar-uploader-main-text-color: #FFFFFF;
--sidebar-uploader-help-text-color: #FFFFFF;
--sidebar-uploader-button-background-color: #D71945;
--sidebar-uploader-button-text-color: #FFFFFF;

--sidebar-process-select-text-color: #5A626E;
--sidebar-viewer-select-text-color: #5A626E;
--sidebar-download-select-text-color: #5A626E;

--sidebar-extraction-chip-background-color: #FF4B4B;
--sidebar-extraction-chip-text-color: #FFFFFF;
--sidebar-extraction-chip-remove-icon-color: #5A626E;
```

Use esses tokens para alterar somente o elemento desejado, sem afetar os demais campos. Por exemplo, para mudar apenas a cor do texto dos arquivos selecionados em **Arquivos usados na extração**, edite `--sidebar-extraction-chip-text-color`. Para alterar somente o texto do select **Processo**, edite `--sidebar-process-select-text-color`.

A separação permanece restrita à camada Streamlit. O motor de cálculo em `src/judicial_calc/` não é alterado por essas customizações visuais.

### 9. Correção de compatibilidade do multiselect do Streamlit/BaseWeb

O campo **Arquivos usados na extração** é um `st.multiselect`. Internamente, o Streamlit usa BaseWeb e, dependendo da versão instalada, os chips selecionados podem ser renderizados como `span[data-baseweb="tag"]` ou `div[data-baseweb="tag"]`. Por isso, a customização desse componente usa o seletor genérico `[data-baseweb="tag"]`, que funciona para ambos os casos.

Para alterar especificamente esse componente, use os tokens abaixo em `streamlit_ui/styles.py`:

```css
--sidebar-extraction-multiselect-background-color: #E8E8E9;  /* fundo da caixa */
--sidebar-extraction-multiselect-border-color: rgba(255, 255, 255, 0.72);  /* contorno da caixa */
--sidebar-extraction-multiselect-border-radius: 10px;  /* arredondamento da caixa */
--sidebar-extraction-chip-background-color: #FF4B4B;  /* fundo dos valores selecionados */
--sidebar-extraction-chip-text-color: #FFFFFF;  /* texto dos valores selecionados */
--sidebar-extraction-chip-remove-icon-color: #5A626E;  /* ícone X */
--sidebar-extraction-chip-font-size: 0.90rem;  /* tamanho do texto */
--sidebar-extraction-chip-font-weight: 700;  /* peso da fonte */
```

O bloco CSS de referência está identificado como:

```css
MENU ESQUERDO / MULTISELECT "ARQUIVOS USADOS NA EXTRAÇÃO"
FIX DEFINITIVO - TEXTO DOS CHIPS DO MULTISELECT
```

Esse ajuste altera apenas o multiselect da sidebar. Os selects **Processo**, **Arquivo exibido no centro** e **Documento para download** continuam usando seus próprios tokens e permanecem independentes.

### 10. Melhorias corporativas implementadas nesta versão

Esta versão adiciona uma camada de aplicação mais próxima de um padrão corporativo, mantendo o motor de cálculo em `src/judicial_calc/` separado da experiência visual em Streamlit.

#### 10.1 Modularização da camada Streamlit

A aplicação foi reorganizada em módulos de apoio:

```text
streamlit_app/
├── config.py                              # constantes visuais e opções da interface
├── components/
│   ├── pdf_viewer.py                      # visualização de PDF
│   ├── parcelas_editor.py                 # transformação/limpeza da tabela de parcelas
│   └── forms.py                           # utilitários simples de formulários
├── repositories/
│   └── process_repository.py              # persistência local por processo
└── services/
    ├── audit_service.py                   # score de confiança, auditoria e revisões manuais
    └── extraction_pipeline.py             # classificação documental e pipeline de extração
```

O arquivo `app_streamlit.py` passa a funcionar principalmente como orquestrador das telas. Sempre que precisar alterar regras visuais, persistência ou auditoria, prefira editar os módulos acima em vez de concentrar tudo no arquivo principal.

#### 10.2 Pipeline de extração multi-documento

A extração agora segue uma arquitetura em etapas:

```text
Classificação documental → Extração estruturada → Enriquecimento da auditoria → Consolidação de conflitos → Revisão humana → Cálculo
```

O serviço `streamlit_app/services/extraction_pipeline.py` classifica documentos por tipo:

- `peticao_inicial`;
- `extratos_pagamento`;
- `sentenca`;
- `acordao`;
- `cumprimento_sentenca`;
- `outro`.

Essa classificação é usada para enriquecer a auditoria por campo, indicando de qual tipo documental veio a informação. Na prática, isso permite identificar situações em que, por exemplo, uma parcela foi extraída de um documento que não parece ser extrato ou demonstrativo.

#### 10.3 Score de confiança auditável

O indicador do Dashboard passa a ser tratado tecnicamente como **score de confiança da extração**, e não como acurácia estatística real. A aplicação não possui gabarito humano, portanto mede a confiabilidade estimada com base em fatores auditáveis:

```text
score = confiança_original
        - penalidade_por_revisão_manual
        - penalidade_por_conflito_documental
        - penalidade_por_falta_de_evidência
        - penalidade_por_tipo_documental_incomum
```

O serviço responsável por essa lógica é:

```text
streamlit_app/services/audit_service.py
```

Cada revisão manual reduz o score do campo. Isso evita que um campo corrigido várias vezes continue aparecendo como altamente confiável no Dashboard.

#### 10.4 Persistência local por processo

A aplicação agora possui um repositório local em:

```text
data/processos/
```

Para cada processo, a aplicação pode salvar:

```text
data/processos/<processo_id>/
├── payload_revisado.json
├── log_alteracoes.csv
├── resultado_resumo_<timestamp>.csv
└── resultado_memoria_<timestamp>.csv
```

Esse comportamento fica em:

```text
streamlit_app/repositories/process_repository.py
```

Em ambiente produtivo, esse repositório pode ser substituído por PostgreSQL, Delta Lake, S3, ADLS ou outro armazenamento corporativo sem alterar o motor de cálculo.

#### 10.5 Testes automatizados

Foram adicionados testes em:

```text
tests/
├── test_audit_service.py
├── test_calculation_smoke.py
├── test_extraction_pipeline.py
└── test_process_repository.py
```

Para executar:

```bash
PYTHONPATH=src:. pytest -q
```

Os testes cobrem:

- redução do score de confiança após revisões manuais;
- geração de DataFrame de auditoria;
- classificação de documentos mockados;
- detecção simples de conflitos;
- persistência local de payload, log e resultado;
- execução básica do motor de cálculo.

#### 10.6 Pontos recomendados para evolução produtiva

A versão atual implementa a estrutura-base. Em produção, recomenda-se evoluir para:

- autenticação e controle de permissões;
- versionamento de payloads revisados;
- trilha de auditoria com usuário responsável por cada alteração;
- armazenamento de PDFs em repositório corporativo;
- fila assíncrona para extração OpenAI em grandes volumes;
- execução em lote desacoplada da interface Streamlit;
- suíte de testes com cenários jurídicos validados por especialistas.

---

## Atualização da aba Log de alterações

A aba **Log de alterações** foi ajustada para cenários com muitos registros:

- a tabela principal exibe aproximadamente 10 linhas visíveis;
- as demais linhas ficam disponíveis por barra de rolagem vertical;
- textos longos continuam disponíveis com quebra de linha e rolagem horizontal quando necessário;
- há filtro por `processo_id`, com campo digitável no seletor;
- a ordenação é feita diretamente no cabeçalho da tabela: clique na coluna `timestamp` ou em qualquer outra coluna para alternar entre crescente e decrescente usando as setas nativas do Streamlit;
- o CSV baixado respeita o filtro aplicado na tela.

A customização visual desse bloco fica em `streamlit_ui/styles.py`, nos tokens:

```css
--log-container-max-height
--log-table-row-min-height
--log-table-font-size
--log-table-header-background-color
--log-table-header-text-color
--log-table-cell-text-color
--log-table-cell-max-width
```

---

## Atualização corporativa v21: versionamento, workflow, fila, testes e governança

Esta seção adiciona melhorias sem alterar o motor de cálculo em `src/judicial_calc/`. As mudanças ficam na camada Streamlit e em serviços auxiliares dentro de `streamlit_app/`.

### 1. Versionamento do cálculo por processo

Cada alteração relevante no payload pode gerar uma versão em:

```text
data/processos/<processo_id>/versions/
```

Cada versão salva:

- `version_id`;
- data/hora da versão;
- usuário responsável;
- tipo de evento, como `extracao_automatica`, `edicao_parametros_interface`, `processo_revisado` ou `calculo_concluido`;
- diferença em relação à versão anterior, quando aplicável;
- payload completo;
- resumo do cálculo, quando aplicável.

Esse comportamento fica em:

```text
streamlit_app/repositories/process_repository.py
```

### 2. Separação entre extração, revisão e cálculo

A aplicação passa a controlar o ciclo de vida do processo por status:

```text
Aguardando documentos → Extraído automaticamente → Pendente de revisão → Revisado → Calculado → Exportado
```

A aba **Validação e divergências** mostra:

- status atual do processo;
- etapas do ciclo de vida;
- validações pré-cálculo;
- divergências entre documentos;
- versões já salvas do processo.

As regras ficam em:

```text
streamlit_app/services/workflow.py
```

### 3. Fila de execução em lote

A aba **Execução em lote** agora usa uma fila simples com status por processo:

```text
pendente → processando → concluido
                    └── erro
```

O usuário pode:

- criar fila a partir de JSON;
- executar a fila;
- continuar mesmo quando algum processo falhar;
- reprocessar somente processos com erro;
- baixar o status da fila em CSV.

A lógica fica em:

```text
streamlit_app/services/batch_queue.py
```

### 4. Testes de regressão jurídica

Foram adicionados cenários de regressão em:

```text
tests/test_regression_juridica.py
```

Os testes cobrem cenários como:

- sem juros/multa/honorários;
- juros simples;
- juros compostos;
- multa e honorários;
- art. 523;
- Taxa Legal/art.406 CC.

Execute com:

```bash
PYTHONPATH=src:. pytest -q
```

### 5. Redução de regressões visuais do Streamlit

A versão do Streamlit foi fixada em:

```text
streamlit==1.36.0
```

E o Altair em:

```text
altair>=5.0.0,<6.0.0
```

Isso reduz quebras visuais causadas por alterações internas do Streamlit/BaseWeb. Os estilos continuam concentrados em:

```text
streamlit_ui/styles.py
streamlit_ui/charts.py
```

### 6. Segurança e governança

Foi adicionada autenticação opcional via variáveis de ambiente, sem salvar senhas no código.

Para habilitar:

```bash
export APP_AUTH_ENABLED=1
export APP_USERS_JSON='{"admin":"<sha256_da_senha>"}'
streamlit run app_streamlit.py
```

A aplicação também grava eventos de governança em:

```text
data/processos/governance_log.csv
```

Eventos registrados incluem:

- acesso à aplicação;
- revisão humana confirmada;
- cálculo concluído;
- execução em lote.

O módulo responsável é:

```text
streamlit_app/services/security.py
```

### Correção do status após revisão humana

A aplicação preserva os metadados de ciclo de vida do processo durante a normalização do payload da interface. Assim, quando o usuário:

- salva alterações em parcelas;
- exclui parcelas;
- altera parâmetros do cálculo;
- confirma a revisão humana na aba **Validação e divergências**;

O campo `workflow_status` passa a ser salvo como `revisado` e continua refletindo corretamente nas abas e no menu lateral após os reruns do Streamlit.

A lógica fica concentrada em `app_streamlit.py`, nas funções:

```text
_preserve_app_payload_metadata
_build_app_payload
register_payload_changes
```

O motor de cálculo em `src/judicial_calc/` não foi alterado por essa correção.

## Atualização da aba Validação e divergências: diagrama do ciclo de vida

A aba **Validação e divergências** agora exibe, logo abaixo do título da aba, um diagrama visual com a sequência completa das etapas do processo:

1. Aguardando documentos
2. Extraído automaticamente
3. Pendente de revisão
4. Revisado
5. Calculado
6. Exportado

A etapa atual é destacada automaticamente com base no campo `workflow_status` do payload do processo ativo. Etapas anteriores aparecem como concluídas e etapas posteriores aparecem como pendentes.

Para customizar o visual do diagrama, altere os tokens CSS no arquivo `streamlit_ui/styles.py`, no bloco:

```css
ABA VALIDAÇÃO E DIVERGÊNCIAS / DIAGRAMA DE WORKFLOW
```

Os principais tokens são:

```css
--workflow-diagram-background-color
--workflow-diagram-border-color
--workflow-step-current-circle-background-color
--workflow-step-current-text-color
--workflow-step-completed-circle-background-color
--workflow-step-pending-circle-background-color
--workflow-connector-completed-color
--workflow-connector-pending-color
```

Esses tokens permitem alterar cor de fundo, borda, preenchimento dos círculos, texto das etapas, conectores, tamanhos e espaçamentos do diagrama sem alterar o motor de cálculo.

## Atualização UX da aba Validação e divergências

A aba **Validação e divergências** foi ajustada para funcionar como uma tela de conferência do ciclo de vida do processo, evitando ações que possam confundir o status depois do cálculo.

Mudanças aplicadas:

- O botão **Confirmar revisão humana deste processo** foi removido dessa aba.
- O status de revisão humana deve ser confirmado na aba **Cálculo e documentos**, onde o usuário efetivamente altera ou revisa parcelas e parâmetros.
- A seção **Detalhamento textual das etapas** foi removida, porque o diagrama já mostra a sequência completa.
- A etapa final foi renomeada para **Exportado para Excel**.
- A etapa **Exportado para Excel** é marcada automaticamente quando o usuário clica em **Baixar resultado em Excel** após o cálculo.

Fluxo recomendado:

```text
Documentos → Extração automática → Revisão humana → Cálculo → Exportação Excel
```

No diagrama, a etapa 6 significa que o resultado calculado foi efetivamente exportado/baixado em Excel. Se o usuário alterar parcelas ou parâmetros depois da exportação, o processo deve ser revisado e calculado novamente.


## Atualização de UX: validação e cálculo recolhível

A aba **Validação e divergências** agora usa um diagrama de fluxo com a etapa 1 descrita como **Recebimento dos documentos**. Quando o processo já possui documentos associados, a etapa concluída informa **Documentos carregados**, evitando a mensagem contraditória de etapa concluída com documentos ausentes.

Na aba **Cálculo e documentos**, as seções **Parcelas extraídas** e **Parâmetros do cálculo** são expansíveis/recolhíveis. Após clicar em **Calcular débito**, a aplicação recolhe automaticamente essas duas seções, mas mantém a ordem original da tela: primeiro entradas e validações, depois **Resumo** e **Memória de cálculo**. Se algum dado for alterado depois do cálculo, a memória anterior é invalidada e as seções de entrada voltam a ser abertas para nova revisão.

## Atualização UX: cálculo bloqueado sem validação humana

O cálculo agora só pode ser executado depois de validação humana explícita das informações. Na aba **Cálculo e documentos**, o usuário deve revisar parcelas e parâmetros e clicar em **Confirmar validação humana das informações**.

Regras aplicadas:

- processos com erros bloqueantes não podem ser marcados como revisados;
- o botão **Calcular débito** fica desabilitado enquanto o processo não estiver validado por humano;
- alterações manuais salvas em parcelas ou parâmetros também registram revisão humana e atualizam o status do processo para `revisado`;
- depois do cálculo, o status passa para `calculado`;
- se o usuário alterar algum dado após o cálculo, o resultado anterior é invalidado e o processo volta para revisão.

Essa regra afeta somente a camada Streamlit/UX. O motor de cálculo em `src/judicial_calc/` não foi alterado.

## Atualização UX: diagrama simplificado e bloqueio visual de cálculo

A aba **Validação e divergências** agora exibe o diagrama do ciclo de vida somente com:

- título da etapa;
- status da etapa, por exemplo **Concluída**, **Etapa atual** ou **Pendente**.

As descrições textuais internas de cada etapa foram removidas para evitar redundância visual. A sequência continua sendo:

```text
Recebimento dos documentos → Extração automática → Revisão pendente → Revisão concluída → Cálculo concluído → Exportado para Excel
```

Na aba **Cálculo e documentos**, o bloco **Código para usar no run_exemplo.py** foi ocultado da interface para simplificar a experiência do usuário final. A função utilitária continua no código apenas como apoio técnico.

Também foi reforçada a trava visual do cálculo: enquanto a validação humana não for confirmada, a aplicação mostra uma mensagem de bloqueio e mantém o botão **Calcular débito** desabilitado. O cálculo só é liberado após o usuário revisar as informações e clicar em **Confirmar validação humana das informações**.

## Atualização UX: diagrama responsivo e validação humana vigente

A aba **Validação e divergências** passou a usar um diagrama responsivo com quatro macroetapas:

```text
Recebimento dos documentos → Extração automática → Validação humana → Cálculo
```

A etapa **Exportado para Excel** não aparece mais no diagrama. A exportação continua sendo registrada em metadados e versões do processo, mas foi removida do fluxo visual para evitar confusão com o cálculo.

Para dados mockados, o estado inicial esperado é:

- **Recebimento dos documentos**: concluída;
- **Extração automática**: concluída;
- **Validação humana**: etapa atual;
- **Cálculo**: pendente.

O cálculo agora exige validação humana vigente. Isso significa que não basta o processo estar com status textual `revisado`: a aplicação salva um hash de `parcelas` e `params` no momento em que o usuário clica em **Confirmar validação humana das informações**. Se parcelas ou parâmetros forem alterados depois, esse hash deixa de bater, a validação é invalidada e o cálculo volta a ficar bloqueado até nova confirmação humana.

As alterações visuais do diagrama ficam em `streamlit_ui/styles.py`, nos tokens `--workflow-*`. O layout usa `flex` responsivo para distribuir as etapas em toda a largura disponível e evitar espaços vazios quando etapas são removidas do fluxo.

## Atualização v31 — validação humana e estilo dos botões

Esta versão corrige o fluxo de validação humana antes do cálculo na interface Streamlit.

Principais pontos:

- O cálculo só é executado quando o usuário confirma a validação humana das parcelas e dos parâmetros.
- A confirmação salva um hash das informações validadas. Se parcelas ou parâmetros forem alterados depois, a validação expira e o cálculo volta a ser bloqueado.
- Metadados internos de workflow, auditoria e validação humana não são mais interpretados como edição do usuário, evitando que a validação recém-confirmada seja removida no rerun do Streamlit.
- Os botões principais da área de cálculo, incluindo **Confirmar validação humana das informações**, **Calcular débito** e **Baixar resultado em Excel**, usam os mesmos tokens visuais em `streamlit_ui/styles.py`.

Para alterar as cores desses botões, edite os tokens:

```css
--main-primary-button-background-color
--main-primary-button-background-hover-color
--main-primary-button-text-color
--main-primary-button-border-radius
--main-primary-button-font-weight
```
