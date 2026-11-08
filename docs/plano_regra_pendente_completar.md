# Plano — a regra deixa de ser adiada: é criada na origem e completada depois

Criado em 03/nov/2026 e reescrito em 07/nov/2026, depois de verificar todo o fluxo atual no código.
Cobre **só esta alteração**. Resolve o N.6 de `problems/02_Problems_ProvMnS_LEGACY_ate_20261107.txt`; a evidência está em
`problems/finding_problems.md`. Substitui as Peças 2 a 5 do `plano_regra_adiada.md`, a revisão final
de 29/out e a Fase 1 do `plano_final_problemas_20261102.md`.

**Estado em 07/nov:** aplicado na branch `feature/complete-pending-rules`. Sonda da ProvMnS: 0 regras
pendentes fora do banco (eram 27 endereços). PerfMnS completa: igual a 28/out. A verificação recusou
5 complementações corretas de tipo local (N.20); o prompt foi corrigido, sem medição. Falta o run
completo da ProvMnS. Detalhe em `problems/finding_problems.md`.

## O problema

Hoje, uma regra cujo `$ref` aponta para um tipo sem origem conhecida é guardada em `deferred_rules` e
não é criada. Na seção que resolve o tipo, o código a emite inteira, com o id daquela seção, e
Reflector e Validator a julgam pela seção errada. Na sonda de 03/nov, a 184 recebeu 42 regras e reprovou
37; 27 endereços não chegaram ao banco.

## Decisões tomadas com o usuário

1. A regra pendente é **uma regra como qualquer outra**, julgada na origem e com as mesmas regras,
   inclusive descarte. Só o destino do `$ref` pode ficar incompleto.
2. O Extractor continua devolvendo as regras pendentes **numa lista à parte**, como `deferred_rules`
   hoje. É ela que diz o que está pendente, sem o código adivinhar.
3. Na seção que resolve o tipo, **o código completa a regra**, com o que a pré-análise já deixou na
   memória de tipos. O Reflector verifica só a complementação; o Validator entra só se o Reflector
   duvidar (score abaixo de 0,7).
4. **Fim do run (opção 1):** sem novo julgamento. A regra que nunca se completou fica como foi aprovada,
   com uma nota de que nenhuma seção declarou a origem do tipo. A revisão final deixa de existir.

## O novo fluxo

### 1. Seção de origem

- Fases 1 e 2 marcam os tipos sem origem, como hoje.
- O Extractor devolve as regras em duas listas: `rules` e `pending_rules`. Uma regra pendente é escrita
  completa, na forma de hoje: `$ref` interno ao tipo e o tipo em `references` com `file` vazio.
- **Proteção no código**, reaproveitando o ramo atual:
  - regra pendente sem `$ref` volta para `rules`;
  - regra pendente cujos tipos esta seção já resolveu é completada e volta para `rules`;
  - regra em `rules` com `$ref` para um tipo pendente desta seção passa para `pending_rules`.
- As duas listas seguem **juntas** para o Reflector e o Validator. A pendente vai marcada pelo campo
  `pending_ref_types` no dicionário da regra.
- O veredito diz que o destino do `$ref` desses tipos está pendente e que isso não é erro. O texto já
  existe na revisão final atual ("do not invent an origin, and do not fail the rule for that alone"),
  e será reaproveitado.

### 2. Registro do que falta completar

Quem registra é o Validator, quando aprova uma regra marcada com `pending_ref_types`. Ela entra na
memória daquele tipo, em `awaiting_completion`, com a forma aprovada e a chave da regra.

- Regra descartada na origem nunca entra.
- Regra corrigida entra na forma corrigida.
- O Builder registra também a regra pendente incluída à força ao fim das tentativas.
- A chave inclui o valor, para os media types de um corpo não se fundirem. Hoje se fundem: ver "Defeito
  encontrado".

### 3. Seção que resolve o tipo: o código completa

O valor do `$ref` já é conhecido antes da extração: a Fase 1 diz se o tipo é local ou importado e
de qual spec; a cascata do código acha o arquivo; a Fase 2 escolhe entre arquivos quando há mais
de um. Tudo fica na memória de tipos. Com ela, `_settled_as` diz que o tipo foi resolvido e
`_expected_completion` calcula o `$ref`, sem LLM. A regra completada mantém o id e o título da
**seção de origem**. Se o arquivo for ambíguo ou o nome nunca casar (N.19), a regra segue
aguardando.

### 4. Mesma seção: Reflector verifica, Validator só em caso de dúvida

- **Reflector:** no mesmo laço da Fase 1, uma chamada por regra completada, com prompt curto e sem
  RAG. Verifica só se o `$ref` aponta para o destino resolvido e se nada mais mudou. Mesma saída de
  hoje (`ReflectionResult`).
- **Score de 0,7 ou mais:** a complementação é aceita e o Validator não é chamado.
- **Score abaixo de 0,7:** o Validator confirma, também com prompt curto. Se discordar do
  Reflector, a complementação é aceita. Se confirmar o erro, a regra **fica como foi aprovada na
  origem, incompleta, com nota do motivo**. Não há nova tentativa: o `$ref` vem dos fatos da
  memória, e repetir daria o mesmo resultado (ex.: N.15).
- **Reflector Fase 2 e Validator Stages 1 e 3** (faltantes) ignoram as regras completadas: elas
  não são desta seção.

O Validator marca a entrada da memória como completada (`completed_in`, com o valor) ou recusada
(`completion_failed_in`, com o motivo). Uma entrada marcada não é processada de novo.

### 5. Builder

- Ao escrever o banco, aplica à regra aprovada a complementação aceita, encontrada pela chave.
  `validated_rules` só acumula, por isso a troca é feita na escrita.
- Complementação recusada: a regra fica como foi aprovada, com nota do motivo.
- **Fim do run:** a regra cuja entrada nunca foi completada fica no banco como foi aprovada, com a
  nota "nenhuma seção declarou se o tipo X é local ou importado; o `$ref` ficou como escrito". O
  metadata lista essas regras.

## Nomes

| Hoje | Depois | O que é |
|---|---|---|
| `deferred_rules` (saída do Extractor) | `pending_rules` | regras criadas nesta seção com `$ref` pendente |
| `pending_rules` (na memória de tipos) | `awaiting_completion` | regras aprovadas que esperam aquele tipo |
| `defer_external_refs` (veredito, Fase 2) | `pending_ref_types` | tipos sem origem nesta seção |
| `held_types` (variável do prompt) | `pending_ref_types` | idem, no prompt do Extractor |
| `completed_held_rules` (veredito) | `rules_to_complete` | regras que esta seção completa |
| `_complete_held_rule` | `_expected_completion` | completa o `$ref` com o que foi resolvido |
| `completed_in` | `completed_in` | sem mudança: em que seção foi completada |

## O que é reaproveitado sem mudar

- Detecção de tipo sem origem nas Fases 1 e 2.
- `_settled_as`, `_name_key`, `_settled_file`, a cascata do filename e `_ref_targets`.
- A forma de escrever a regra pendente.
- O caminho da memória de tipos entre seções (`_merge_ref_memory`).

## O que sai

| Onde | O que sai |
|---|---|
| `nodes/extractor.py` | emissão pelo código na seção que resolve (`held_emitted`); troca do id da regra; `_format_held_emitted`; descarte de cópia (`_slot`); registro na memória pelo Extractor (passa ao Validator); `_review_held_rules` e `HELD_REVIEW` |
| `utils/parsers.py` | os textos "held $refs (withheld on purpose)", "FINAL REVIEW OF HELD RULES" e "held rules completed and emitted in this section" |
| `prompts/reflector_prompts.py` | "a rule that should have been held", "held rules emitted in this section", "HELD $refs ARE NOT MISSING" |
| `prompts/validator_prompts.py` | idem, mais "move this rule to deferred_rules" |
| `nodes/extractor.py`, tarefa de correção | "Where an instruction says to MOVE a rule to deferred_rules" e a linha final sobre `deferred_rules` |
| `nodes/builder.py` | a montagem da revisão final no plano e a peça 5, que emitia a regra órfã |
| `graph/state.py`, `rule_bank_flow.py`, `schemas/output.py` | `in_held_review`, `held_review_discards`, `held_rules_discarded` |
| `nodes/reflector.py`, `nodes/validator.py` | os desvios de `in_held_review` |

## O que muda

| Onde | Mudança |
|---|---|
| `prompts/extractor_prompts.py` | `deferred_rules` vira `pending_rules`; caso 3 e Q3: a regra pendente vai para `pending_rules` e é julgada como as outras |
| `nodes/extractor.py` | "HOLD THESE $refs" vira "PENDING $refs"; as duas listas seguem juntas para os agentes |
| `utils/parsers.py` | o veredito diz o que está pendente e o que esta seção completa |
| `nodes/validator.py` | registra a regra pendente aprovada; confirma a complementação em dúvida; marca a memória; a chave da regra aprovada passa a incluir o objeto e o valor |
| `nodes/builder.py` | troca pela completada; nota no fim do run |

## O que é novo

1. Prompt curto de verificação da complementação, no Reflector e no Validator.
2. Validator só para complementação em dúvida; marcação na memória.
3. Aplicação da complementação no Builder, e a nota final.

## Defeitos encontrados ao mapear

`extractor.py` identifica a regra retida por `(seção, tipo de regra, objeto, campo)`, **sem o valor**.
No run de 02/nov, a 174 reteve 4 corpos do PATCH com `Resource` e só 1 chegou à 184. A chave nova
inclui o valor.

O Validator também identifica a regra aprovada sem o objeto e o valor. Um segundo media type do
mesmo corpo seria pulado como "já validado". Não aconteceu nos logs, porque os corpos do PATCH
nunca chegaram lá, mas aconteceria agora. A chave passa a incluir o objeto e o valor.

## Ordem de execução

Commits separados, na branch `feature/complete-pending-rules`:

1. Renomear variáveis e chaves, sem mudar comportamento. Rodar os testes unitários.
2. Origem: `pending_rules` julgadas junto, registro pelo Validator, textos novos.
3. Complementação pelo código; verificação pelo Reflector e, se em dúvida, pelo Validator.
4. Builder: troca e nota final; remover revisão final e peça 5.
5. Mostrar os textos dos prompts ao usuário. Sonda ProvMnS e PerfMnS. Runs completos.

## Como medir

As mesmas sondas, nas duas MnS:

- `tests/investigation/provmns/test_held_emission_provmns.py`, adaptada ao novo fluxo;
- `tests/investigation/perfmns/test_held_rules_perfmns.py`;
- runs completos, passando pelo `openapi_analysis`.

| Critério | Antes | Esperado |
|---|---|---|
| Regra escrita e perdida sem registro | 27 endereços na sonda; 18 no run | nenhuma; todo descarte com motivo no diagnóstico |
| Corpos do PATCH | nenhum no run de 02/nov | os que a spec escreve chegam ao banco |
| "Não pertence à seção" na complementação | 27 de 33 | não se aplica: só se verifica a modificação |
| `$ref` externo que perde o arquivo | 0 | 0 |
| Cobertura da ProvMnS | 67,3% | sobe; a estimativa de até 76% é só referência |
| PerfMnS | 17 regras, 17 OK, fidelidade 100% | não piora |

## Riscos

- **Reflector e Validator insistirem em corrigir o `$ref` pendente na origem.** O campo
  `pending_ref_types` vai junto da regra para o código saber. Medir na sonda.
- **Falsa duplicata na origem.** Agora a comparação é com regra validada de verdade, mas pode acontecer.
  O motivo fica no diagnóstico.
- **Regra completa trocada pela errada.** A troca é pela chave com o valor; testar com media types
  repetidos.
- **Custo.** Menos julgamentos completos: na seção que resolve, uma chamada curta do Reflector por
  regra completada, e do Validator só em caso de dúvida. Medir.
- **PerfMnS.** Está boa e usa este fluxo. É onde uma regressão mais custa.

## Fora deste plano

O limite de 10% para correções comuns (N.17), `_dedupe_rules` (N.18), N.7, N.9, N.10, N.19 e as demais
decisões do plano final. Depois deste, o restante segue pelo `plano_final_problemas_20261102.md`.
