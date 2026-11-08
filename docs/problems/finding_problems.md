# Findings — apoio aos documentos de problemas

Criado em 03/nov/2026 | última atualização em 07/nov/2026

Evidência detalhada do que se descobre ao investigar um problema. O estado de cada problema
fica na versão viva, [03_Problems_ProvMnS.txt](03_Problems_ProvMnS.txt) (antes de 07/nov, em
[02_Problems_ProvMnS_LEGACY_ate_20261107.txt](02_Problems_ProvMnS_LEGACY_ate_20261107.txt)); aqui fica o que foi medido, de onde veio
e o que isso muda. Os números valem para a data e a rodada indicadas.

## N.6 — sonda de 03/nov/2026: por que as retidas são reprovadas

**Rodada.** Código de `97065e0`, antes de qualquer conserto. 14 seções pelo grafo real, sem o
Planner, com foco genérico. 23 minutos, 233 chamadas, US$ 0,85.

- Sonda: `tests/investigation/provmns/test_held_emission_provmns.py`
- Log: `data/outputs/diagnostic/held_emission_provmns_20261103.log`
- Vereditos inteiros: `data/outputs/diagnostic/ProvMnS/diagnostic_28532-i20_20261103_202129.json`

**Limite.** A memória de tipos chega à 184 só em parte como no run completo, e os números
variam entre rodadas (02/nov: 40 emitidas, 13 aprovadas). A sonda mostra o mecanismo; a
cobertura só vale no run completo.

### O que aconteceu na seção 184

| | Regras |
|---|---:|
| Emitidas | 42, em 33 endereços distintos |
| Aprovadas | 5 |
| Descartadas | 33 |
| Com correção pendente | 4 |

Ao fim da sonda, 27 endereços de regras retidas não estavam no banco.

### O que os motivos inteiros mostraram

1. **A causa principal é julgar a regra pela seção que a emite, não as cópias.**
   - Dos 33 descartes, 20 são de endereço com uma regra só: não havia cópia nenhuma.
   - 29 dos 33 não têm nenhuma cópia aprovada na mesma tentativa.
   - Remover cópias alcança no máximo 9 regras (42 regras em 33 endereços).
   - **Isso corrige o que eu havia dito antes:** que remover cópias eliminaria boa parte dos falsos
     duplicados.
2. **A reprovação nasce no Reflector.** Ele sugeriu descartar 32 dos 33, com score médio 0,07, e
   em 27 diz que a regra não pertence à seção. O Validator segue. Exemplo, regra 8 (PUT 200):

   > "this rule does not belong to Section 184. [...] The rule is owned by the resource HTTP PUT
   > clause, Section 172, where the same [...] has already been emitted and validated. It is
   > therefore a cross-section duplicate"

   A regra só tinha sido **retida** na 172. Nunca foi validada lá, e não existe outra no banco.
3. **Instruir pelo prompt não bastou.** O texto de `format_section_verdict` e os prompts já dizem
   para não rejeitar uma retida por não estar no texto da seção. O "written in section 172" da
   lista é lido como prova de que a regra existe.
4. **Correções abaixo do limite somem (N.17).** As 4 correções, todas em corpos de callback, somam
   9,5%, abaixo dos 10%. Não houve nova tentativa.
5. **Descarte por correção hipotética.** Regras 6 e 20: "correcting openapi_value to [...] would
   duplicate". Regras que usam a grafia `vnd.3gpp` da spec saem porque a correção imaginada as
   tornaria cópia de outra.

### O que isso muda no conserto

Só remover cópias e ajustar o texto não resolve. É preciso proteger a regra no código.

- **Opção A:** seguir julgando na seção que emite, convertendo descarte em envio à revisão final.
- **Opção B (recomendada):** a seção que resolve o tipo só completa o `$ref`. A regra é julgada na
  revisão final, pela seção que a escreveu, cujo texto a sustenta.

**Por que B:** ataca a causa, porque o Reflector e o Validator passam a ler o texto certo, e a
revisão já registra descartes e vê o que foi validado de verdade. Nessa etapa, "duplicata" passa a ser
real. **Risco a medir:** mais chamadas no fim do run, embora uma regra hoje já seja julgada uma vez.

### Media types perdidos ainda ao reter

`extractor.py` identifica a regra retida por `(seção, tipo de regra, objeto, campo)`, sem o valor. Os
media types de um corpo têm o mesmo objeto e campo, então só o primeiro fica guardado. No run de 02/nov,
a 174 reteve 4 corpos do PATCH com `Resource`, e só 1 chegou à lista emitida na 184; a 152 reteve 4 (2
por tipo), e chegaram 2. Ou seja, parte dos corpos do PATCH se perdeu antes do julgamento.

### Desenho escolhido com o usuário

Depois desta sonda, ficou decidido não adiar mais a criação da regra: ela é criada e julgada na origem, e
depois o agente só a completa. Plano: [plano_regra_pendente_completar.md](../plano_regra_pendente_completar.md).
Isso substitui as opções A e B acima.

## N.6 consertado — sonda e run de 07/nov/2026 com o fluxo novo

**Rodadas.** Código da branch `feature/complete-pending-rules`: a regra com `$ref` pendente é criada e
julgada na origem, e o código completa o `$ref` na seção que resolve o tipo
([plano_regra_pendente_completar.md](../plano_regra_pendente_completar.md)).

- Sonda ProvMnS, as mesmas 14 seções de 03/nov: 25 minutos, 261 chamadas, US$ 0,73. Log:
  `data/outputs/diagnostic/held_emission_provmns_pendingref_20261107.log`.
- Run completo PerfMnS: 8 minutos, 95 chamadas, US$ 0,24. Log:
  `data/outputs/diagnostic/full_perfmns_pendingref_20261107.log`; banco
  `rules_bank_28532-i20_full_20261107_144516.json`.

### Sonda ProvMnS: 03/nov × 07/nov

| | 03/nov (fluxo antigo) | 07/nov (fluxo novo) |
|---|---|---|
| Regras com `$ref` pendente fora do banco | 27 endereços | 0 |
| Julgadas pela seção que resolve o tipo | 42 regras | nenhuma: só 26 complementações verificadas |
| Complementações aceitas / recusadas | — | 21 / 5 (ver N.20) |
| Tipo nunca resolvido (N.7) | — | 4 regras no banco, com nota |

Voltaram: os corpos do PUT e do PATCH, o 200 do PUT e do GET, `scope`, `filter` e `dataNodeSelector` e
os `4XX`/`5XX` das operações e dos callbacks.

### PerfMnS: sem regressão

Igual ao banco de 28/out pelo instrumento (14/15, fidelidade 100%, os mesmos 3 extras). As 6 regras com
`$ref` pendente (`4XX`/`5XX` da 251; `observedPerfMetricValue`, `thresholdValue`, `hysteresis` e
`observedPerfMetricDirection` da 255) foram completadas na 253, na 261 e na 263, todas com score 1,0
no Reflector, sem chamar o Validator.

### N.20 — a verificação recusou complementações corretas

As 5 recusas são de tipos LOCAIS (`Resource`, `PatchItem`, `NotifyMOICreation`). Para tipo local, nada
muda: o `$ref` pendente já estava na forma interna, e a referência aparece como
`(this document)#Resource`. O Reflector, regra 3 da 184:

> "the AFTER reference is still shown as "(this document)#Resource", exactly as in BEFORE, rather
> than the required settled local target "#/components/schemas/Resource" with file "". Thus the
> completion check fails."

O Validator confirmou nas 5. O prompt agora explica a notação e diz que, para tipo local, ANTES e
DEPOIS idênticos é o correto. Ainda sem medição.

### O que a sonda mostrou além do N.6

- **N.21:** 6 corpos do PATCH, contra 4 no oficial; a spec escreve `vnd.3gpp.…` em uma cláusula e
  `3gpp-…` em outra.
- **N.22:** `/{notificationTarget}` como path voltou, na 182.
- **P9:** o PUT `default` com `$ref` para `Resource` continua.
- **N.9:** a chave dos callbacks saiu `{request.body#/notificationTarget}`.

## N.19 — nome de tipo com segmento faltando (sonda de 03/nov/2026)

A 182 reteve o corpo de `notifyMOIAttributeValueChanges` com o tipo `NotifyAttributeValueChanges`,
sem o segmento `Moi`. Esse nome nunca casa com o tipo definido. A regra foi à revisão final, gastou 3
tentativas de correção de `references` e saiu XX. O run de 02/nov não teve esse caso, então ele varia
entre rodadas. A Etapa 4 do plano de regras guardadas já avisava desse limite.

## Sobre a chave de callback (N.9)

Na sonda, as 5 chaves saíram `{request.body#/notificationTarget}`; no run de 02/nov,
`{notificationTarget}`. O oficial é `{request.body#/notificationRecipientAddress}`. As condições das
duas rodadas diferem, então isto só mostra que o valor não é estável.

## Análise do run completo ProvMnS de 07/nov/2026 (sem errata)

**Material.** `docs/run_provmns_20261107/`: `run_completo.log`, `banco.json`, `avaliacao_banco.json`,
`diagnostico.json`. Análise feita sobre o material, sem rodar nada. O código do run inclui N.6, N.10
(Reader), N.12, N.17, N.20, N.22, P9 e o lixo do N.8; o N.23 entrou depois.

### N.24: a duplicata não existe

Na 184, o Validator julgou 16 regras numa tentativa só. A 5ª, o 204 do callback notifyMOIChanges, saiu:

> "Discard — duplicate of the existing notifyMOIChanges callback POST response rule with
> openapi_object=paths./{className}={id}.put.callbacks.notifyMOIChanges.post.responses,
> openapi_field=204, and openapi_value=No Content; no response body." (log L6585)

Esse é o endereço e o valor da própria regra. Não havia cópia em nenhum lugar:
- o diagnóstico mostra uma única iteração da 184 com essa regra;
- a busca vetorial só indexa regras validadas (`index_validated_rule`, validator.py:756) e filtra a
  seção atual;
- o banco não tem nenhum 204 de notifyMOIChanges.

As 204 de notifyMOICreation, notifyMOIDeletion, notifyMOIAttributeValueChanges e notifyEvent, julgadas
antes e depois, passaram com score 0,98. O validator.py não tem nenhuma checagem de que a regra citada
como duplicata exista.

### N.25: a linha `error` sem código de status

As tabelas IS de saída (createMOI L5029, modifyMOIAttributes L5218, deleteMOI L5283, changeMOIs
L5345) trazem `status | response body | error | ErrorResponseDefault`, sem código. As tabelas SS das
cláusulas de método trazem `ErrorResponse | 4xx/5xx`. O que saiu no banco:

| Seção | Regra | Valor |
|---|---|---|
| 149 (createMOI) | PUT 5XX | `$ref '#/components/schemas/ErrorResponseDefault'` (nunca completado) |
| 174 (HTTP PUT) | PUT 4XX, 5XX | `TS28623_ComDefs.yaml#/.../ErrorResponse` |
| 154 (deleteMOI) | DELETE default, 4XX, 5XX | `ErrorResponseDefault` local; o 5XX entrou XX |
| 177 (HTTP DELETE) | DELETE 4XX, 5XX | `TS28623_ComDefs.yaml#/.../ErrorResponse` |
| 153 (PATCH) | PATCH 400 | `oneOf [ErrorResponseDefault, ErrorResponsePatch]` |

O oficial põe esse tipo em `default`: PUT e DELETE com ErrorResponseDefault, PATCH com o oneOf. O
Validator da 154 disse o certo sobre o 5XX ("this section provides an error response body but no
specific 5XX status"), e mesmo assim ele entrou (N.26).

### N.26: o force-include inclui descartes

`builder.py:212-244`: na última tentativa, todo erro com `stage == "semantic"` vira regra com
`validation_passed=False`, seja qual for o `error_type`. As 2 XX do run são descartes:
- 154 DELETE 5XX: "Discard — this section provides an error response body but no specific 5XX status".
- 197 NotifyEvent.allOf: "Discard — correcting openapi_object to components/schemas/NotifyMoiEvent
  and ...". É um descarte por correção hipotética, o padrão (e) do N.6.

A chave com que o Builder pula um erro cuja regra já foi validada é (seção, tipo, source_name,
campo), sem objeto nem valor.

### N.27: linha sem nome com tipo map(...)

Spec, Type Resource (L6097): `n/a | map(array(object)) | Name contained objects | M`. O oficial tem
`additionalProperties: {type: array, items: {type: object}}`. A 188 escreveu `properties.n/a`
("object with additionalProperties ..."). O Validator descartou ("`n/a` is a placeholder [...] it cannot
be represented as `properties.n/a`"), sem pedir a correção para o campo `additionalProperties`
(L7329-7336). Ficam faltando `Resource.additionalProperties` e `.items`.

### N.9: a chave do callback está na spec

`12.1.1.3.2.4.2` (L5928): "notificationTarget: URI of the notification target on the MnS consumer,
contained in the notification subscription, see notificationRecipientAddress defined in clause
4.3.22.2 in TS 28.622". A tabela 12.1.1.2.1-1 dá `{notificationTarget}` como Resource URI. O agente
usou o nome da variável da URI; o oficial usa o campo que ela nomeia,
`{request.body#/notificationRecipientAddress}`.

### N.8: o que a coluna M quer dizer

Regra do openapi_analysis (`docs/ALIGNMENT_PLAN.md`, seção 2): "`required` a mais: é erro quando
rejeita uma mensagem que a spec aceita. [...] `M` sozinho não decide: é requisito de suporte para o
produtor (TS 32.156 cl. 6; TS 32.160 6.1.10)." Aplicada à descrição de cada linha:

| Campo | S | O que a descrição diz | Banco exige | Veredito |
|---|---|---|---|---|
| PatchItem.from | M | "Present only for \"copy\" and \"move\" operations" (L7186) | sim | erro do banco |
| PatchItem.value | M | "New value"; um remove do RFC 6902 não leva value | sim | erro do banco |
| MoiChange.value | M | "New value of the created or updated [...]. Optional old value of the deleted [...]" | sim | erro do banco |
| Scope.scopeLevel | M | ScopeType: com BASE_ONLY e BASE_ALL "the scopeLevel parameter shall be absent or ignored" (L7339-7345) | sim | erro do banco |
| Scope.scopeType | M | sem condição | sim | extra útil (o oficial não exige) |
| Resource.attributes | M | sem condição; mas a linha `n/a` (objetos contidos) da mesma tabela também é M e não é presença obrigatória, e um merge-patch (RFC 7396) é um Resource parcial | sim | provável erro, a confirmar na TS 32.158 |

Conclusão: nesses campos o oficial segue a descrição da spec, e o banco copia a coluna. Não é
spec x YAML, como eu havia classificado antes da conferência.

### Itens que a spec não dá

Procurei no corpo da 28.532 (L4964-11512, antes do Anexo A), na 28623-i40.md e na parte do FaultMnS:

| Fato do oficial | Onde aparece | Conclusão |
|---|---|---|
| ErrorResponseDefault, ErrorResponsePatch em TS28623_ComDefs.yaml | só como tipo nas tabelas IS; fora da tabela de importados 12.1.1.4.1-2; ausentes da 28623-i40.md | só o Anexo A |
| SpecificProblem em TS28532_FaultMnS.yaml | só como tipo de campo (L5544, L7221); nenhuma cláusula o define ou importa | só o Anexo A |
| ErrorResponseGet no default do GET | em nenhum lugar do corpo; a tabela SS diz ErrorResponse | só o Anexo A |
| media types object-tree-* do GET 200 | em nenhum lugar do corpo | só o Anexo A |
| 200/204 do PATCH | "modificationsOut \| response body \| Resource" e status sem código; delega à TS 32.158 cl. 6.4.2/6.4.3 | na TS 32.158, se o corpus a tiver |
| yang-data+json no callback notifyMOIChanges | 12.1.3.2.5: "shall be \"application/yang-data+json\"" | está na spec; o Planner exclui o 12.1.3 |

### Grafias conferidas contra o YAML oficial

Comparei, por script, cada nome de schema, propriedade, callback, enum e media type do ProvMnS v18.2.0
com as grafias do corpo da spec. Além das que já estão na errata, achei:
- `mOIChanges` (L5516), contra `moiChanges`;
- `notifyAttributeValueChanges` (L5964), contra `notifyMOIAttributeValueChanges`;
- `notifyMOIAttributeValueChange`, sem o "s" (L7303 e os títulos 12.1.2.2.4 e 12.1.3.2.4).

O enum CmNotificationTypes saiu certo no banco (`notifyMOIChanges`), apesar do `noitifyMOIChanges` da
tabela.
