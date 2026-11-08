# Plano final — resolver o que falta depois do run da ProvMnS de 02/nov/2026

Criado em 02/nov/2026, depois de reler `plano_regra_adiada.md` e
`plano_correcao_regras_guardadas.md` e conferir cada item no código e nos logs. O estado de cada
problema está em `problems/02_Problems_ProvMnS_LEGACY_ate_20261107.txt`. O material do run está em
`run_provmns_20261102/`.

Cada fase é descrita ao usuário antes de mudar código.

## Ponto de partida

| | ProvMnS 15/set | ProvMnS 02/nov | PerfMnS 28/out |
|---|---:|---:|---:|
| Cobertura | 81/113 (71,7%) | 76/113 (67,3%) | 14/15 |
| Fidelidade | 73,6% | 77,6% | 100% |
| Extras | 39 | 19 | 3 |
| Duplicatas | 2 | 0 | 0 |
| Force-include | 14 | 1 | 0 |
| Custo | US$ 1,65 | US$ 1,78 | US$ 0,24 |

A cobertura caiu por N.6, que também impede medir seis outros itens. Por isso ele vem antes de tudo.

## O que os planos antigos deixaram

### Já resolvido, não entra neste plano

- **Guardadas:** Etapas 0, 1, 1b (filtros e anexo), 4, 5 e 6.
- **Adiada:** peças 1 a 5; defeitos 4a, 4b e 4c da cascata.
- **Substituído por decisão posterior:** o reducer `_merge_pending` (virou `completed_in`); "o
  agente da seção completa a regra" (o código completa, `fd1450f`); "com anexo não há o que
  adiar" (o `306bf6c` decidiu que a origem se responde pelo texto da spec, não pelo anexo).

### Ainda pendente, entra neste plano

| Pendência | Origem | Fase |
|---|---|---|
| `_dedupe_rules` fica com a primeira, não com a validada | Etapa 3 | 1 |
| CHECK 1 não cobre tipo definido em tabela | Etapa 2 | 3, só se R.3 voltar |
| Score-limite do fallback sem caso válido medido | adendo da adiada | 3 |
| Critérios do PerfMnS com Reflector e Validator vendo regras inteiras | Etapa 7 | 2 |
| Pergunta de agosto: reprovada entra por force-include ou só é registrada? | ação do Extractor | 4 |
| N.5 headers | "depois deste plano" | fora por enquanto |

## Regras de trabalho

- Causa antes de conserto, e conserto genérico: nada específico de uma MnS ou de um YAML.
- Toda mudança é medida na ProvMnS e na PerfMnS. A PerfMnS não pode piorar.
- Sem hipótese sem verificação: o log tem de mostrar o motivo antes de se concluir.
- Depois de cada fase, corrigir o próprio item no Problems, não só acrescentar texto.

## Fase 0 — o log mostra o motivo inteiro (N.16)

**Aplicada no código em 03/nov; falta a medida na sonda.**

- Com `LOG_LEVEL=DEBUG`, logar por inteiro o motivo do Validator e o raciocínio do Reflector.
- Guardar as regras reprovadas em arquivo à parte, no relatório de diagnóstico, sem entrar no banco.
- Só observação, sem mudar comportamento.

**Medida:** numa sonda, cada reprovação aparece inteira.

## Fase 1 — nenhuma regra retida se perde (N.6, N.17)

**A sonda de 03/nov mudou esta fase:** a causa principal é julgar pela seção que emite, não as
cópias, então o item 2 abaixo depende de escolher entre as opções A e B de
[problems/finding_problems.md](problems/finding_problems.md).

1. **Remover cópias na emissão** (`extractor_node`). Cada endereço sai uma vez, com a identidade
   por tipo de regra do Builder: media types diferentes continuam regras separadas.
2. **Reflector e Validator não descartam retida na seção que a emite.** Pedido de descarte não
   apaga a regra: ela segue para a revisão final, a única etapa que descarta, com registro em
   `held_rules_discarded`. É a decisão do usuário: durante as seções ninguém descarta retida.
3. **Correção pendente não some (N.17).** Vale para toda regra. Uma correção abaixo do limite de 10%
   causa nova tentativa, ou a regra sai marcada. Decidir na descrição qual das duas.
4. **Texto em `format_section_verdict`:** "escrita na seção X" não significa validada lá nem
   presente no banco.
5. **`_dedupe_rules` fica com a validada** (Etapa 3).

**Medida:** sonda com 148, 149, 152, 156, 172–175, 182 e 184, mais a sonda da PerfMnS. Os 18
endereços voltam, cada um uma vez, e todo descarte fica registrado.

## Fase 2 — medir de novo

Run completo das duas MnS, passando pelo `openapi_analysis`.

**Só aqui dá para medir:** media types do PATCH (§3.19), GET 200 (§3.4, N.3b), respostas do PUT
(§1.2), Resource (R.7), PUT default (P9), `4XX`/`5XX` dos callbacks.

**Referência:** cobertura de até cerca de 86/113 (76%). É estimativa, não meta garantida. Se a
medição contradisser o plano, as fases seguintes mudam.

## Fase 3 — consertar por causa

Cada item começa confirmando a causa, com uma sonda nas duas MnS.

| Item | O que se sabe | Direção |
|---|---|---|
| N.9 chave de callback | L5928 cita `notificationRecipientAddress`, mas a chave sai `{notificationTarget}` | achar onde a informação se perde |
| N.15 campo tratado como tipo | a 180 inventou `TS28622_ComDefs.yaml` para um campo | fallback não vale para campo; depois medir o score-limite |
| N.10 `NotifyEvent` | L7199 não é título em markdown, e a definição cai na 194 | confirmar no Reader; tratar título sem marcação de forma genérica |
| N.13 `allOf` da 191 | o Validator pediu as propriedades dentro do `allOf`; as irmãs passaram | ver por que só a 191 |
| §2.2 `400` do PATCH | a spec diz "such as"; a revisão final aprovou | exemplo do texto não vira regra |
| N.8 `n/a` em `required` | `Resource` tem `[id, attributes, n/a]` | checagem: item de `required` tem de ser propriedade do schema |
| R.3 tipo definido em tabela | não voltou em 28/out | só mexer se voltar na Fase 2 |

## Fase 4 — decisões do usuário

Ainda não decididas. A recomendação é só uma proposta.

| Decisão | Recomendação | Motivo |
|---|---|---|
| Resto de `required` da coluna M (N.8) | manter M e registrar como spec × YAML | o oficial é inconsistente; parar de derivar pode piorar o que hoje bate |
| 200/204 do PATCH | lacuna da fonte | a tabela da cláusula só traz `ErrorResponse`; o Extractor teria de inventar |
| Forma de `items` (N.12) | ajustar o instrumento | a informação está no banco; a mudança é no `openapi_analysis` |
| `modificationsIn` (N.11) | spec × YAML | a spec traz `modificationsIn \| query` em L5311 |
| Origem nunca declarada, `ErrorResponseDefault`/`Patch` (N.7) | usar o anexo só na revisão final, e só para o arquivo | o corpo nunca declara a origem; a revisão final é o último recurso, e o anexo já é usado só por código, para o filename |
| Reprovada no banco final | manter marcada, como hoje | o consumidor filtra por `validation_passed`, e nada some em silêncio |

Depois: §3.20, tempo do run no `metadata.usage`. Rodada final das duas MnS.

## Fase 5 — ponta a ponta

Gerar o YAML pelo banco novo e passar pelo juiz do `openapi_analysis`, com i20 × v18.2.0. O
relatório com juiz mais recente é do YAML de 28/08, vindo de banco i00. Aqui voltam a ser medidos
P3, P7 e P10, do gerador.

## Fora por enquanto

§3.5 (`style`/`explode`), N.5 (headers), §3.10 (delegado ao gerador), N.14 (só correções normais),
revisão global do banco ("Problem B" de agosto, sem evidência que a justifique), sobra de
`index_openapi_reference` (sem efeito no run).
