# Plano — a regra deixa de ser adiada: é criada na origem e completada depois

Criado em 03/nov/2026. Cobre **só esta alteração**. Resolve o N.6 de
`problems/Problems_ProvMnS.txt`; a evidência está em `problems/finding_problems.md`. Substitui
as Peças 2 e 4 do `plano_regra_adiada.md` e a parte de regras retidas do
`plano_final_problemas_20261102.md` (Fase 1).

**Nada foi aplicado.** Os textos novos dos prompts são mostrados ao usuário antes de rodar a sonda.

## O problema

Hoje uma regra cujo `$ref` aponta para um tipo sem origem conhecida não é criada: fica guardada
e o código a emite na seção que resolve o tipo. Reflector e Validator a julgam ali, pela seção
errada. Na sonda de 03/nov, a 184 recebeu 42 regras e reprovou 37, e 27 endereços não chegaram ao
banco. A regra só tinha sido escrita antes, mas foi tratada como duplicata de si mesma.

## O novo fluxo

### 1. Seção de origem: a regra é criada

A regra é **uma regra como qualquer outra e segue as mesmas regras**, inclusive descarte. A única
diferença: o `$ref` pode ficar incompleto, e só nesse ponto.

- O Extractor escreve a regra em `rules`, com o tipo no `$ref` e `file` vazio, como hoje na regra
  retida, e o tipo em um campo novo, `pending_types`.
- Reflector e Validator julgam normalmente, sem cobrar nem corrigir o destino do `$ref` de um tipo
  em `pending_types`.
- A regra aprovada entra na lista de validadas. Assim, as outras seções a enxergam como regra que
  existe de verdade.

### 2. A lista de regras a completar

`deferred_rules` e `pending_rules` deixam de guardar regra para emitir. O estado passa a ter a lista
de regras **validadas** com tipo pendente, com a identidade da regra e o tipo.

- Vem das regras validadas, não do que o Extractor devolveu. Regra descartada na origem não entra.
- A identidade inclui o valor. Assim, os media types de um mesmo corpo continuam separados (ver
  "Defeito encontrado").

### 3. Seção que resolve o tipo: o agente completa a regra

O código detecta quais tipos pendentes esta seção resolveu, com a lógica atual (`_settled_as`, cascata
do filename), e chama o Extractor em uma etapa própria, separada da extração da seção.

- **Entrada:** cada regra a completar, inteira, e o que foi resolvido (nome, origem, arquivo).
- **Saída:** só o novo `openapi_value` e as novas `references` de cada regra.
- **Proteção no código:** vale apenas a mudança nesses dois campos. Endereço, tipo e texto ficam
  como estão. O `$ref` tem de apontar para o tipo e o arquivo resolvidos.

### 4. A mesma seção: Reflector e Validator verificam a modificação

Em cada regra completada, com instrução própria, curta e sem RAG, uma chamada por regra:

- O `$ref` agora aponta para o tipo certo e para a origem resolvida?
- Só isso mudou?

**Não** julgam se a regra existe, se pertence à seção ou se é duplicata: isso já foi decidido na
origem. O Validator só pode aprovar a modificação ou pedir correção, **sem descarte**.

Correção de complementação sempre gera nova tentativa, sem depender do limite de 10%. Se as tentativas
acabarem, a regra continua pendente, como estava.

### 5. Builder: aplica a modificação

A lista de validadas só acumula (`operator.add`), então não se edita a regra nela. Um canal novo,
`rule_completions`, guarda as modificações aprovadas, e o Builder as aplica ao escrever o banco.

- A regra mantém o `section_id` de origem.
- `pending_types` fica vazio quando tudo foi completado.
- O banco de `rules_tmp` é atualizado, para as buscas verem a regra completa.

### 6. Revisão final: só o que nunca se resolveu

Continua existindo, só para regras ainda pendentes no fim, julgadas na seção de origem. Regra que seguir
incompleta sai no banco com `pending_types` preenchido, para o consumidor saber que falta a origem.

## Defeito encontrado ao mapear

`extractor.py` identifica a regra retida por `(seção, tipo de regra, objeto, campo)`, **sem o valor**.
Os media types de um corpo têm o mesmo objeto e campo, então só o primeiro fica guardado. No run de
02/nov, a 174 reteve 4 corpos do PATCH com `Resource`, e só 1 chegou à lista emitida na 184; a 152
reteve 4 (2 por tipo), e chegaram 2. Isso soma-se ao N.6 na perda dos corpos do PATCH, e o passo 2
acima o elimina.

## Mudanças por arquivo

| Arquivo | Mudança |
|---|---|
| `schemas/rules.py` | `pending_types` em `RawRule`, com padrão vazio |
| `schemas/output.py` | `pending_types` no banco final; contagem de regras pendentes no resumo |
| `graph/state.py`, `graph/rule_bank_flow.py` | lista de regras a completar; `rule_completions`; `rule_completions` no estado inicial |
| `prompts/extractor_prompts.py` | sai `deferred_rules`, o caso 3 e a Q3; entra escrever o pendente; prompt novo da complementação |
| `prompts/section_analyzer_prompts.py` | `defer_external_refs` passa a significar "tipos que ficam pendentes" |
| `nodes/extractor.py` | sai a emissão pelo código e o bloco "HELD RULES ALREADY EMITTED"; entra a etapa de completar, com a proteção do código |
| `prompts/reflector_prompts.py`, `nodes/reflector.py` | saem "should have been held" e "emitted in this section"; entram pendente na origem e verificação da modificação |
| `prompts/validator_prompts.py`, `nodes/validator.py` | saem "move to deferred_rules" e "emitted in this section"; idem |
| `utils/parsers.py` | `format_section_verdict`: pendentes desta seção e regras a completar, sem a lista de "written in section" |
| `nodes/builder.py` | aplica `rule_completions`; revisão final só sobre as pendentes |

`_complete_held_rule` deixa de escrever a regra e pode virar a referência da proteção do código.

## Ordem de execução

Commits separados, em uma branch nova, depois do commit da sonda e dos documentos atuais:

1. Esquema, estado e canal novo, sem mudar o fluxo. Testes unitários.
2. Origem: regra emitida como pendente, com instruções do Extractor, do Reflector e do Validator.
3. Complementação: etapa do Extractor, proteção do código e testes unitários dela.
4. Verificação pelo Reflector e pelo Validator; aplicação no Builder.
5. Revisão final só para pendentes; remover o que sobrou do fluxo antigo.
6. Mostrar os textos dos prompts ao usuário. Sonda ProvMnS e PerfMnS. Runs completos.

## Como medir

Mesmas sondas de antes, nas duas MnS:

- `tests/investigation/provmns/test_held_emission_provmns.py`, adaptada para o novo fluxo
- `tests/investigation/perfmns/test_held_rules_perfmns.py`
- Runs completos das duas MnS, passando pelo `openapi_analysis`

| Critério | Antes | Esperado |
|---|---|---|
| Regra escrita e perdida sem registro | 27 endereços na sonda; 18 no run | nenhuma; todo descarte com motivo no diagnóstico |
| Corpos do PATCH (4 media types no oficial) | nenhum no run de 02/nov | os escritos pela spec chegam ao banco |
| Motivo "não pertence à seção" na complementação | 27 de 33 | não se aplica: só se verifica a modificação |
| `$ref` externo que perde o arquivo | 0 | 0 |
| Cobertura da ProvMnS | 67,3% | sobe; a estimativa de até 76% é só referência |
| PerfMnS | 17 regras, 17 OK, fidelidade 100% | não piora |

## Riscos

- **Reflector e Validator insistirem em corrigir o `$ref` pendente.** Por isso o campo `pending_types`
  é lido pelo código, além da instrução. Medir na sonda.
- **Falsa duplicata na origem.** Agora a comparação é com regra validada de verdade, mas pode acontecer.
  O motivo inteiro fica no diagnóstico.
- **Banco parcial com regra incompleta.** Enquanto o run não acaba, o banco traz regras pendentes,
  mas marcadas. Se o run parar no meio, elas seguem marcadas.
- **Custo.** Muda o perfil: menos julgamentos completos, mais chamadas curtas de verificação. Medir.
- **PerfMnS.** Está boa e usa este fluxo. É onde uma regressão mais custa.

## Fora deste plano

O limite de 10% para as correções comuns (N.17), `_dedupe_rules` (N.18), N.7, N.9, N.10, N.19 e as
demais decisões do plano final. Depois deste, o restante continua pelo `plano_final_problemas_20261102.md`.
