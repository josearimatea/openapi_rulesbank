# Findings — apoio ao `Problems_ProvMnS.txt`

Evidência detalhada do que se descobre ao investigar um problema. O estado de cada problema
fica em [Problems_ProvMnS.txt](Problems_ProvMnS.txt); aqui fica o que foi medido, de onde veio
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

## N.19 — nome de tipo com segmento faltando (sonda de 03/nov/2026)

A 182 reteve o corpo de `notifyMOIAttributeValueChanges` com o tipo `NotifyAttributeValueChanges`,
sem o segmento `Moi`. Esse nome nunca casa com o tipo definido. A regra foi à revisão final, gastou 3
tentativas de correção de `references` e saiu XX. O run de 02/nov não teve esse caso, então ele varia
entre rodadas. A Etapa 4 do plano de regras guardadas já avisava desse limite.

## Sobre a chave de callback (N.9)

Na sonda, as 5 chaves saíram `{request.body#/notificationTarget}`; no run de 02/nov,
`{notificationTarget}`. O oficial é `{request.body#/notificationRecipientAddress}`. As condições das
duas rodadas diferem, então isto só mostra que o valor não é estável.
