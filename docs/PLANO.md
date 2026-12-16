# Plano — OpenAPI Rules Bank

Criado em 15/dez/2026, a pedido do usuário, como o plano geral do repo. Os planos de uma mudança
só continuam em `docs/plano_*.md`; o porquê de cada decisão vai para o `docs/RASTREIO.md`. Cada
item é marcado `[FEITO dd/mmm]` quando concluído.

---

## 1. Padronização das pastas de insumo (15/dez/2026) — [FEITO 15/dez no rulesbank]

Registrado nas discussões do `openapi_experiments`; o mesmo item está nos planos dos outros três
repos.

O mesmo tipo de arquivo tem um nome diferente em cada repo do workspace (conferido em 15/dez nos
quatro; o `openapi_chatbotUI` e o `qdrant_3gpp_rag` não têm pasta própria desses arquivos):

| O que é | rulesbank | generator | analysis | experiments |
|---|---|---|---|---|
| YAML oficial da 3GPP | `data/inputs/yamls/` | `data/inputs/legacy/<MnS>/` | `data/inputs/reference/<MnS>/` | `data/inputs/<id>/reference/<MnS>/` |
| norma OpenAPI (OAS) | `data/references/openapi_reference/` | — | — | — |
| spec 3GPP em markdown | `data/inputs/3gpp/md/` | `data/inputs/3gpp/` | `data/inputs/specs/` | `data/inputs/<id>/specs/` |

**Decidido (usuário, 15/dez):** `reference` fica para a **norma OpenAPI**, como já está no código
do rulesbank (`OPENAPI_REFERENCE_DIR`; o `qdrant_3gpp_rag` também cita esse caminho num teste).
O nome da pasta diz **o que o arquivo é**, não o papel dele: o mesmo ProvMnS 17.7.0 é "legado" no
generator e "gabarito" no analysis; o papel é dado pela flag do CLI (`--legacy-openapi`,
`--legacy-yaml`) ou pelo manifesto do experimento.

**Proposta:** `official/<MnS>/` para os YAMLs oficiais da 3GPP nos quatro repos.

**A decidir (vale para os quatro, decidir uma vez):**
1. o generator passa de `legacy/` a `official/`, ou fica `legacy/` (lá o nome não conflita com a
   norma);
2. o rulesbank passa de `yamls/` a `official/`;
3. os nomes dos arquivos seguem o padrão do analysis, `TS<spec>_<MnS>_v<versão>.yaml`, em todos;
4. a pasta das specs ganha um nome só nos quatro (ex.: `specs/`).

**Decidido para o rulesbank (usuário, 15/dez):**
- item 2: **sim** — `data/inputs/yamls/` → `data/inputs/official/<MnS>/` (uma subpasta por MnS);
  [FEITO 15/dez, `aa0a739`]
- item 3: **não agora** — fica como ponto para o futuro (ver abaixo);
- item 4: **sim** — `data/inputs/3gpp/` → `data/inputs/specs/`, com a markdown **continuando em
  `md/`** (`data/inputs/specs/md/`). [FEITO 15/dez, `2807d5b`]

Padrão de pastas do rulesbank depois da mudança:

```
data/
  references/openapi_reference/   # norma OpenAPI (OAS) — não muda
  inputs/
    official/<MnS>/               # YAMLs oficiais da 3GPP (antes: yamls/, sem subpasta)
    specs/                        # .docx das specs (antes: 3gpp/)
      md/                         # markdown que o pipeline lê (antes: 3gpp/md/)
    auxiliary/                    # errata — não muda
```

Documentos históricos (RASTREIO, problemas, logs de run) citam os caminhos antigos e não são
reescritos: a mudança é anotada no RASTREIO quando for feita.

**O que muda aqui com `yamls/` → `official/<MnS>/`** (item 2, decidido):
- **nenhum código** lê `data/inputs/yamls/`: não há constante em `config/paths.py`, e o
  `--legacy-yaml` recebe o caminho (isto vale só para a pasta dos YAMLs; a das specs muda código,
  ver abaixo);
- **o texto dos prompts**, que vai ao LLM, cita a pasta 7 vezes:
  `prompts/rule_type_definitions.py` (linhas 86, 118, 142, 234, 310, 406, nas notas
  "[Verified: … in data/inputs/yamls]") e `prompts/extractor_prompts.py` (linha 402). Trocar o
  caminho muda o prompt: o banco gerado a partir daí sai de outro prompt. O commit do rulesbank
  **não** fica registrado (conferido em 15/dez: nem o metadado do banco nem o
  `data/inputs/manifest.json` do analysis têm esse campo; só se descobre cruzando a data do banco
  com o `git log`). Melhor fazer antes de começar os experimentos do `openapi_experiments`, para
  todos os runs usarem o mesmo prompt. Em vez de trocar o caminho, tirá-lo do texto: ver o item 2;
- mover os 8 arquivos para a subpasta da sua MnS: `FaultMnS/`, `FileDataReportingMnS/`,
  `HeartbeatNtf/`, `PerfMnS/`, `StreamingDataMnS/` (um cada) e `ProvMnS/` (os três:
  `rel17_TS28532_ProvMnS.yaml`, `rel18_TS28532_ProvMnS.yaml`, `TS28532_ProvMnS.yaml`), com os
  nomes de hoje (item 3 fica para depois);
- **ponto para o futuro (item 3, não agora):** renomear os 8 para `TS28532_<MnS>_v<versão>.yaml`,
  o padrão do analysis. Três da ProvMnS não dizem a versão no nome (`rel17_…`, `rel18_…` e
  `TS28532_ProvMnS.yaml`, o 17.5.0): a versão sai do `info.version` de cada arquivo, nunca do nome;
- **a pasta das specs também muda aqui (usuário, 15/dez): `data/inputs/3gpp/` → `data/inputs/specs/`**
  (item 4). Hoje ela guarda os `.docx` (`28532-i20.docx`, `28532-k00.docx`) e, em `md/`, a
  markdown que o pipeline lê. Decidido: `specs/` para os `.docx` e a markdown **continua em
  `md/`** (`specs/md/`), a separação que o conversor já usa. Ao contrário da pasta dos YAMLs,
  **esta muda código** (conferido em 15/dez):
  - `config/paths.py`: `INPUTS_3GPP_DIR` (L52) e `INPUTS_3GPP_MD_DIR` (L55) — e o nome das
    constantes passa a dizer o que são (ex.: `INPUTS_SPECS_DIR`, `INPUTS_SPECS_MD_DIR`);
    `TSPEC_DATA_TEST_FILE` (L27), o padrão dos probes e testes, com o caminho escrito à mão;
  - `scripts/convert_docx_inputs.py`: importa as duas constantes e cita a pasta na docstring e no
    texto de ajuda (L8-9, L16, L20, L43);
  - `tests/investigation/`: 4 scripts com `DOC = "data/inputs/3gpp/md/28532-i20.md"` fixo —
    `perfmns/test_held_rules_perfmns.py:32`, `perfmns/test_missing_rules_perfmns.py:23`,
    `provmns/test_callbacks_provmns.py:33`, `provmns/test_held_emission_provmns.py:29` (melhor
    passarem a usar a constante de `config/paths.py`);
  - só texto (docstrings, comentários): `main.py:17`, `graph/rule_bank_flow.py:8`,
    `tools/docx_converter.py:86`, `config/settings.py:82`, o comentário de `config/paths.py:23`;
  - `README.md`: L10, L26 e os exemplos de comando L341-347 (`--doc data/inputs/3gpp/md/…`);
  - mover os arquivos: `data/inputs/` está no `.gitignore` (só a errata é versionada), então a
    mudança dos arquivos não aparece no git — só o código e o README;
  - depois: rodar os testes de unidade e conferir sem LLM que o reader acha a spec no caminho novo
    (`--doc`, `TSPEC_DATA_TEST_FILE`) e que o conversor grava em `specs/md/`;
- `data/references/openapi_reference/` (a norma) **não muda**.

**Os outros repos, se a pasta do rulesbank mudar** (conferido em 15/dez com `git grep` nos seis):
- `openapi_analysis` — o único que **lê** a pasta por código: `scripts/sync_data.py:56`
  (`SIBLING_RULESBANK / "data/inputs/yamls"`, de onde copia os YAMLs oficiais; sem ajuste, o sync
  deixa de achá-los); os 8 `"source"` do `data/inputs/manifest.json` (o sync os regera); o
  `CLAUDE.md:51` descreve a pasta;
- `openapi_generator` — nada: usa a própria cópia (`data/inputs/legacy/`, `config/paths.py:40`);
- `openapi_experiments` — só texto (`experiments/e10_legacy_input/README.md` cita
  `rel17_TS28532_ProvMnS.yaml`);
- `openapi_chatbotUI`, `qdrant_3gpp_rag` — nenhuma referência.

---

## 2. Tirar do prompt o que não serve ao LLM (15/dez/2026) — [FEITO 15/dez, `1ea2fcb`]

**Decisão do usuário (15/dez):** o texto que vai ao modelo não deve citar caminhos, pastas nem
outras coisas que só fazem sentido para nós. Mexe só no rulesbank.

**Como foi levantado:** montados todos os `ChatPromptTemplate` de `prompts/` e as descrições dos
schemas de saída (o que de fato vai ao LLM); procurados caminhos do repo, nomes de arquivo nossos,
outros repos, números de problema (N.x, D.x), datas de run, linhas de log e contagens dos nossos
arquivos. Comentários e docstrings não contam: não vão ao modelo. Resultado: **nenhum** N.x, data,
linha de log ou nome de `.py` no texto enviado; tudo o que sobra está em **7 notas
`[Verified: …]`**:

| Arquivo:linha | Hoje | Proposta |
|---|---|---|
| `rule_type_definitions.py:86` | "none of the **eight** TS 28.532 YAMLs **in data/inputs/yamls** has a path…" | "none of the published TS 28.532 YAMLs has a path…" |
| `rule_type_definitions.py:118` | "no TS 28.532 YAML **in data/inputs/yamls** declares a path parameter…" | "no published TS 28.532 YAML declares a path parameter…" |
| `rule_type_definitions.py:141-142` | "[Verified: the **six** TS 28.532 YAMLs **in data/inputs/yamls**.]" | "[Verified: the published TS 28.532 YAMLs.]" |
| `rule_type_definitions.py:233-234` | "the **46** `default` responses of the **eight** TS 28.532 YAMLs **in data/inputs/yamls** are all error schemas" | "every `default` response of the published TS 28.532 YAMLs is an error schema" |
| `rule_type_definitions.py:310-311` | "every root oneOf of the TS 28.532 YAMLs **in data/inputs/yamls, as the openapi_analysis extraction reads them** —" | "every root oneOf of the published TS 28.532 YAMLs —" |
| `rule_type_definitions.py:405-406` | "[Verified: no '$request' **in data/inputs/yamls**.]" | "[Verified: no published TS 28.532 YAML writes '$request'.]" |
| `extractor_prompts.py:401-403` | "the **25** array properties of the TS 28.532 YAMLs **in data/inputs/yamls** all write type and items together…" | "the array properties of the published TS 28.532 YAMLs all write type and items together…" |

O que sai, por quê:
- **o caminho** (as 7): o modelo não vê a pasta;
- **a contagem dos nossos arquivos** ("eight", "six"): deixa de ser verdade se a pasta ganhar ou
  perder arquivos — o prompt passaria a afirmar algo falso;
- **contagens dentro desses arquivos** ("46 `default`", "25 array properties"): mudam junto;
- **o nome de outro repo nosso** ("the openapi_analysis extraction").

O que **fica**, de propósito: os números de tabela e cláusula da spec (12.1.1.2.1-1, 4.3.22.2) e os
valores dos exemplos (os "19 $ref" do Resource, `notificationRecipientAddress`) — são conteúdo da
spec e do YAML oficial, ou seja, o próprio exemplo. As notas que já dizem só "TS 28.532 YAMLs"
também ficam.

Efeito esperado: nenhum no comportamento (só sai o que o modelo não pode usar). Nenhum código lê
essa pasta; os testes de unidade não leem esses textos — rodar todos depois. Fazer antes do
primeiro run dos experimentos (item 1).

**A decidir: as menções à TS 28.532 nas notas `[Verified]`.** Elas dizem onde nós observamos cada
convenção (o cabeçalho das definições: "each says where it was verified, so it can be re-checked
when a new spec disagrees") — registro para quem mantém, não para o modelo. Mas a nota tem duas
partes:
- o **rótulo** ("TS 28.532", a procedência): não acrescenta nada ao modelo;
- o **exemplo** (o campo `notificationRecipientAddress`, o path `/{className}={id}`, o Resource
  `[id]`): ajuda — em 16/nov, sem os exemplos (tirados em `eadd5da`), voltaram N.38a, N.39 e o
  Resource; o usuário decidiu em 17/nov repô-los sem alteração (RASTREIO, "Nenhum nome nem
  resposta da 28.532 nas definições de regra … DESFEITO em 17/nov").
Tirar só o rótulo e manter o exemplo quase não muda o que o modelo recebe; tirar o exemplo já
mostrou piora. Recomendação: não mexer agora.
