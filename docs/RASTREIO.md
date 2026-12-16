# Documento de Rastreio — OpenAPI Rules Bank

Este documento é um caderno de bordo do projeto. A ideia é registrar, em texto
corrido, as ideias que motivaram cada etapa, o que foi de fato implementado, o
que foi mudado e por quê, e o que foi testado — de forma que sirva como matéria-prima
para a escrita da dissertação de mestrado mais adiante. Não pretende ser documentação
técnica (isso está no README e no código); pretende contar a *história* das decisões.

Ele não é versionado (está no `.gitignore`), justamente por ser um registro pessoal e
em evolução. A cada mudança relevante no projeto, acrescente um parágrafo novo em vez
de reescrever o que já está aqui.

Última atualização: 2026-10-28 (adendo 21–28/out ao fim).

---

## A ideia central

O objetivo do projeto é transformar uma especificação técnica normativa do 3GPP
(por exemplo, a TS 28.532) em um "banco de regras" (rules bank) estruturado, que
possa depois orientar a geração de APIs OpenAPI compatíveis com o 3GPP. A intuição
é que grande parte do trabalho de escrever uma OpenAPI conforme uma spec 3GPP é, na
prática, um trabalho de leitura e tradução: entender o que o texto normativo exige e
mapear cada exigência para um elemento concreto de uma OpenAPI (um caminho, um método,
uma propriedade de schema, uma resposta, um parâmetro). O projeto tenta automatizar
esse trabalho de tradução usando um pipeline de múltiplos agentes de LLM.

A escolha por múltiplos agentes, e não um único prompt grande, veio da percepção de
que a tarefa tem etapas de naturezas diferentes — planejar o que extrair, extrair,
questionar criticamente o que foi extraído, validar e consolidar — e que separar essas
responsabilidades torna cada etapa mais controlável, mais fácil de depurar e mais
auditável. Cada agente é um nó de um grafo (implementado com LangGraph), e o estado
compartilhado flui entre eles.

Uma segunda decisão estrutural importante foi processar o documento **seção por seção**,
com um laço de refinamento em cada seção, em vez de processar o documento inteiro de
uma vez. Isso mantém os erros localizados, permite refinar apenas o que falhou e evita
reprocessar tudo quando só um trecho precisa de correção.

---

## Como o pipeline funciona hoje

O fluxo começa por um leitor (Reader) que carrega o documento 3GPP principal — já
convertido de `.docx` para Markdown numa etapa de pré-processamento — e o divide em
seções. Também carrega documentos auxiliares opcionais, um YAML de release anterior
(quando se está construindo regras para uma release mais nova) e a referência da
especificação OpenAPI.

Em seguida vem um construtor de contrato (ContractBuilder), o nó mais recente do
pipeline. Ele constrói, apenas a partir do texto da spec, um "contrato de escopo" do
serviço-alvo: o que o serviço faz, quais são suas capacidades, seus conceitos-chave e
quais termos indicam que uma regra pertence — ou não pertence — a ele. Esse contrato é
depois injetado no planejador e no extrator para que ambos saibam o que está dentro e o
que está fora do escopo do serviço.

O planejador (Planner) lê os títulos e prévias das seções e decide o que extrair de
cada uma, com prioridade e foco. O extrator (Extractor) processa a seção corrente e
produz regras brutas, cada uma associada a um trecho normativo e a um mapeamento para
um elemento OpenAPI. O refletor (Reflector) faz uma auto-crítica: por regra, avalia se
ela está bem fundamentada no texto e se o mapeamento está correto, atribuindo uma
confiança; por seção, analisa o que ainda estaria faltando. O validador (Validator) faz
a verificação estrutural (tipos e consistência do mapeamento) e depois uma validação
semântica em estágios, decidindo o que é válido, o que precisa de correção, o que deve
ser dividido e o que deve ser descartado. Por fim, o construtor (Builder) monta e salva
o banco de regras em JSON depois de cada seção.

O laço de feedback tem uma característica de projeto deliberada: o refletor *analisa*,
mas quem *decide* é o validador, e o extrator só age no que o validador manda. Essa
separação foi introduzida para evitar que o extrator reagisse a sugestões ainda não
confirmadas — o validador é a única fonte de instruções de correção.

---

## Histórico das decisões e mudanças

**Início (março de 2026).** O projeto começou com a estrutura básica do grafo e os
primeiros códigos do fluxo. Logo em seguida veio a montagem do RAG (indexação da
referência OpenAPI no Qdrant) — a ideia era dar aos agentes um contexto de consulta
sobre a própria especificação OpenAPI, para ancorar os mapeamentos. Ainda em março
foram implementados, um a um, os nós de extração, reflexão, validação e construção, cada
um testado isoladamente. Já nessa fase apareceu a necessidade de tratar corretamente o
comportamento de "loop-back" (voltar a uma seção para corrigi-la), que foi ajustado no
validador e no extrator.

**Redesenho do laço de feedback (abril de 2026).** A primeira versão do laço se mostrou
insuficiente, e houve um redesenho amplo: schemas, prompts e estado foram retrabalhados
para separar melhor os canais de feedback. Nesse período também entrou o coletor de
diagnóstico (DiagnosticCollector), motivado pela necessidade de enxergar o que acontecia
a cada iteração — sem essa telemetria era difícil entender por que uma seção repetia ou
por que uma regra falhava. A mudança mais significativa foi transformar a validação
semântica em um processo de três estágios (inicialização da seção, veredito por regra e
revisão da reflexão), tornando a decisão do validador mais explícita e auditável. Os
prompts do extrator e do planejador foram melhorados em seguida, com base no que os
diagnósticos revelaram sobre a qualidade das extrações.

**Empacotamento e entradas reais (maio–junho de 2026).** O código foi reorganizado para
um pacote instalável, e os runs de documento completo passaram a ser salvos separadamente
dos parciais. A grande mudança de junho foi lidar com as entradas reais do 3GPP: as specs
vêm em `.docx`, então foi criada uma etapa de pré-processamento que as converte para
Markdown com o pandoc antes do pipeline rodar. Também passou a ser possível escolher qual
documento OpenAPI do Annex A seria o alvo e fornecer um YAML de release anterior como
contexto. A referência OpenAPI passou a ser buscada por versão configurada — a versão
3.0.1 foi escolhida por ser a que casa com os inputs 3GPP, mantendo prompts e validação
genéricos quanto à versão. O argumento `--target` foi tornado obrigatório, porque a
escolha do serviço-alvo é essencial para dar foco à extração. No fim de junho foi
adicionado um helper de estado inicial e um checkpointer opcional no grafo, pensando em
acionar o pipeline a partir de um host externo (uma UI de chatbot) com o mesmo estado
inicial da linha de comando.

**Contrato de escopo do serviço (julho de 2026).** A mudança conceitual mais recente foi
abandonar o uso do Annex A (o YAML embutido na spec) como contexto de extração. A ideia
anterior era extrair a subseção do YAML alvo do Annex A e injetá-la nos prompts; isso foi
descartado em favor de construir as regras **apenas a partir das seções normativas** da
spec. O raciocínio: o YAML do Annex A é a *resposta pronta*, e usá-lo como contexto
arriscava fazer o pipeline copiar a solução em vez de derivá-la do texto normativo — o
que enfraqueceria a tese de que é possível gerar regras a partir do texto. No lugar do
Annex A entrou o ContractBuilder, que constrói um entendimento explícito e enxuto do
escopo do serviço a partir do próprio texto e o usa para filtrar regras fora de contexto
(por exemplo, reconhecer que uma menção a alarme pertence a outro serviço de gerência, e
não ao serviço-alvo), sem despejar o YAML inteiro no prompt.

**Nota de recuperação (30/set).** Os parágrafos de agosto e setembro abaixo foram
RECONSTRUÍDOS em 30/set a partir do histórico da conversa, das memórias do projeto e dos
arquivos Problems_ProvMnS: em 28/set uma ferramenta externa sobrescreveu este documento
(não versionado) com a versão de julho, apagando os registros originais destas sessões. O
código correspondente não se perdeu (está nos commits do git). Detalhes em
[memória: 28set-revert-event].

**Qualidade de regras vs. o YAML oficial (agosto de 2026).** Validando o pipeline contra o
YAML oficial da PerfMnS, uma sessão longa expôs uma família de defeitos e a lição central
de que, onde o pipeline errava de forma sistemática, a causa era quase sempre uma regra
genérica demais ou um contexto ausente numa fase que decide — não uma falha pontual do
modelo. Consertos daquela sessão: (a) o cliente LLM ganhou timeout e retry (uma chamada
pendurada travava o run por minutos); (b) a seção do POST passou a ser classificada como
recurso, não mapeamento, pelo critério de ter tabela de respostas — o que destravou as
respostas 204/4XX/5XX que antes se perdiam; (c) a fase de escopo (Fase 3) deixou de
descartar as próprias respostas da seção, exigindo evidência literal nas regras já criadas;
(d) o par 4xx/5xx deixou de ser fundido ou barrado por caixa (prompt enfático + normalização
determinística); (e) split deixou de matar uma regra atômica válida (um 5XX não é split de
um 4XX). O modelo migrou para gpt-5.6-luna via OpenRouter, com uma melhora clara.

**Dar contexto às fases que decidem (agosto/setembro).** A lição acima virou método. O
`reflection_confidence` foi redefinido como `reflector_score` — mede se a regra deve estar
no conjunto final, não a fidelidade ao texto — e passou a acionar o descarte. O veredito da
pré-análise (campos herdados via allOf, dono do schema) passou a ser propagado às três
fases que calculam regras faltantes (Reflector fase 2, Validator estágios 1 e 3), para que
um campo herdado nunca fosse pedido como faltante; e as fases por-regra passaram a ver as
regras irmãs da seção, para não alucinar que falta um irmão já extraído. Consolidou-se que
cada alvo recebe UMA classificação — correção OU faltante, nunca as duas. Resultado: os
campos herdados de NotificationHeader deixaram de vazar, e o enum PerfMetricDirection voltou
a bater o YAML oficial. Também se descobriu que "todas as regras válidas" não é "todas as
regras presentes": o request_body do POST podia sumir sem deixar marca de erro — é preciso
medir cobertura contra o ground truth (ver [memória: request_body_lost-562]).

**Notificação é callback só quando o consumidor hospeda o endpoint (setembro).** A regra
absoluta "notificação é callback, nunca path" reprovava o path_operation legítimo do
endpoint que o próprio serviço expõe (o POST no /notificationSink). Trocou-se por um critério
genérico: callback quando o destino é um endereço que o consumidor fornece em runtime; path
quando é um recurso fixo que o serviço hospeda. Sem citar caminhos concretos.

**Referência externa: a regressão do ErrorResponse e a direção de "adiar para a seção
futura" (setembro).** Ao voltar ao PerfMnS, uma regressão apareceu: o `$ref` da resposta de
erro perdeu o nome do arquivo YAML da spec onde o tipo é publicado — saía
"#/components/schemas/ErrorResponse" (interno) em vez de
"TS28623_ComDefs.yaml#/…/ErrorResponse". A causa, medida e registrada em detalhe nos
arquivos Problems_ProvMnS (§3.23), foi uma mudança anterior — a separação entre "tipo
importado" e "spec apenas citada como contexto" — que tornou a fase 1 rigorosa: ela passou
a só registrar a origem quando uma mesma linha nomeia o tipo e a spec juntos. Isso eliminou
uma origem falsa (um tipo local atribuído a outra spec), mas eliminou também vínculos que a
fase 1 antes inventava e que por acaso acertavam — o ErrorResponse era um deles. E não é
caso de aceitar a perda: há gancho textual real (a tabela de tipos cita "TS 28.623 [44]"),
então a regra de vínculo é que não está reconhecendo uma tabela que a satisfaz — uma
hipótese é o número de referência "[44]" colado ao "TS 28.623" não casar com a forma limpa.
O impacto medido é grande: ~30 ocorrências, um quarto das regras do ProvMnS. A ordem (a
seção que usa o tipo roda antes da que o declara) agrava, mas não é a raiz. Construiu-se o mecanismo
de "adiar": a seção que usa, sem saber o arquivo, não emite a regra; a seção futura que
declara o tipo a emite com o nome do arquivo; nenhuma estrutura nova de estado, o tipo fica
na memória com arquivo vazio (pendente) e é atualizado quando conhecido. O mecanismo foi
construído e verificado em unidade, mas nos testes NÃO disparou: a fase 1 da seção que usa
nem reconhece o ErrorResponse como externo (a spec só é declarada depois), então o gatilho
do adiamento não ativa. Ficaram mapeadas duas soluções complementares — a fase 1 conseguir
marcar um tipo usado-sem-origem como externo-a-descobrir, e o ContractBuilder popular a
memória de imports cedo (mas ele só lê o preview das seções, que não alcança as declarações;
reordenar exigiria uma varredura completa, custosa). Detalhe em
[memória: errorresponse-ref-regression]. Também se alinhou, com o repo irmão
openapi_generator, seis divergências entre os dois e o YAML oficial — a principal do lado do
rulesbank sendo que o endereço de um query_parameter precisa carregar o método
(paths.<path>.<method>), senão o generator não sabe a que operação o parâmetro pertence.

---

## O que foi testado e o que se aprendeu

O projeto tem testes unitários rápidos (conversão de `.docx` e o parsing de seções, que
precisa lidar tanto com títulos em estilo ATX quanto setext, já que versões diferentes do
pandoc produzem formatos diferentes) e testes de integração que rodam o pipeline de fato
contra o LLM — um sobre o documento completo e outro com escopo reduzido a dez seções,
mais rápido e mais barato para iterar. Há também notebooks exploratórios por nó, que
foram o principal instrumento de teste manual durante o desenvolvimento de cada agente.

Ao longo do desenvolvimento, os artefatos de saída registrados mostram a evolução dos
experimentos: primeiro runs parciais (fim de março a meados de abril), depois runs de
documento completo (a partir de meados de abril), com os resultados "finais" arquivados
separadamente. Os relatórios de diagnóstico concentram-se no período de abril, quando o
laço de feedback estava sendo redesenhado e era mais importante observar o comportamento
iteração a iteração.

Os aprendizados que motivaram mudanças foram, em resumo: (1) um laço de feedback ingênuo
não basta — foi preciso separar análise de decisão para o pipeline convergir sem o
extrator "perseguir" sugestões instáveis; (2) sem telemetria por iteração é praticamente
impossível depurar um pipeline de agentes, o que justificou o diagnóstico; (3) usar a
resposta pronta (o YAML do Annex A) como contexto compromete a validade do experimento,
o que levou ao contrato de escopo derivado só do texto.

---

## Pendências e ideias em aberto

Há uma refatoração de schema ainda pendente (renomear os campos de reflexão e adicionar
um indicador explícito de validação à regra validada), adiada por não ser bloqueante.
Novas ideias e mudanças devem ser acrescentadas aqui conforme surgirem, sempre com o
registro do *porquê* — que é a parte que mais interessa para a dissertação.

---

## Erro de grafia na própria spec (3GPP TS 28.532) — `NotifyAttributeValueChanges`

Registro de um defeito que não é nosso: está no texto da 3GPP e dava erro no pipeline.

**Onde:** seção **12.1.1.3.2.4.3.1** (a operação POST do recurso de callback), na
**Tabela 12.1.1.3.2.4.3.1-2** ("Data structures supported by the POST Request Body on
this resource"). No arquivo-fonte que o pipeline lê,
`data/inputs/3gpp/md/28532-i20.md`, a tabela está na **linha 5964** (a chamada à tabela
está na linha 5951, o título na 5954).

**O defeito:** a coluna "Data type" dessa tabela, redigida à mão, grafa o mesmo conjunto
de tipos de três formas inconsistentes. Para o tipo das mudanças de atributo, escreve
**`NotifyAttributeValueChanges`** — **faltando o "Moi" no meio**. O nome canônico, usado
no heading da cláusula do tipo e no `components/schemas` do YAML oficial, é
**`NotifyMoiAttributeValueChanges`**. As quatro linhas da tabela mostram a inconsistência
lado a lado:

- `NotifyMOICreation` — "MOI" em maiúsculas (nem a forma do callback nem a do schema)
- `NotifyMOIDeletion` — idem
- `NotifyAttributeValueChanges` — **sem "Moi" nenhum** (o erro em questão)
- `NotifyMoiChanges` — por acaso, a forma canônica do schema

**Alcance:** a forma sem "Moi" aparece **1 vez** contra ~22 das formas corretas, e o
lapso **atravessa as três releases** sem correção (i00, i20, k00). As specs 28.622 e
28.623 não contêm essa grafia nenhuma vez.

**Por que dava erro:** a coluna "Data type" de uma tabela não nomeia nem o callback nem o
schema — só os *headings* ("Notification \<name\>", "Type \<Name\>") mantêm a forma
correta nas três releases. O Extractor, ao tirar o nome da coluna, produzia a grafia
errada e gerava uma regra duplicada (o defeito registrado como 3.1a).

**Conserto (não na spec — é erro da 3GPP):** instruir os agentes a nunca tirarem o nome
de uma coluna de tabela. Ficou no bullet "NAMES: THREE KINDS, THREE PLACES, NEVER
CONVERTED INTO EACH OTHER" do Extractor e na regra correspondente do Validator. O
requisito final é apenas **não duplicar** — sair com o nome errado é tolerável, porque a
fonte é a que erra. Detalhe completo e as contagens por release estão em
`01_Problems_ProvMnS_LEGACY_ate_20260920.txt` (§3.7).

---

## Endereçamento e coerência do contrato (18–20/out/2026)

Uma série de consertos com um fio comum: o contrato de cada rule_type — a forma que
`openapi_object`, `openapi_field` e `openapi_value` devem ter — estava escrito em quatro
lugares que não concordavam entre si (o prompt do Extractor, a validação determinística
`rules_check`, as descrições do schema `rules.py` que o structured output leva ao LLM, e
o `rule_types.py` do gerador). O critério de cada decisão foi sempre o YAML oficial e a
referência OpenAPI 3.0.1, nunca uma convenção entre os dois repositórios.

**Parâmetro de query na operação, de path em qualquer nível (§3.22, commit 0cd5be3).**
Os query parameters saíam endereçados no path (`paths./{className}={id}`), o que em
OpenAPI os oferece a todos os métodos. Nos seis YAMLs oficiais o query parameter está
sempre dentro de uma operação (inclusive sob DELETE, no StreamingDataMnS), então o
endereço passou a carregar o método (`paths.<path>.<method>`), exigido pelo prompt e pelo
`rules_check` — qualquer método, não só GET. Já o path parameter aparece nos dois níveis
(no path item quando compartilhado por todos os métodos, como no ProvMnS; dentro da
operação no FaultMnS e no StreamingDataMnS), e o prompt deixou de afirmar que ele é sempre
do path. O "caso b" do §3.22 (path_operation com o método no field) não era defeito: é o
contrato que o gerador lê.

**Endurecimento das checagens (commit 64a520b).** O método no endereço do query parameter
passou a exigir a forma canônica com ponto (`.get`, não `/get`). No callback, o objeto
passou a exigir o método da OPERAÇÃO QUE REGISTRA antes de `.callbacks.` — que não é o
método de entrega: é `put` no ProvMnS e `post` no FaultMnS e no FileDataReportingMnS,
enquanto a entrega é sempre `post` (no field). Medido no banco i20, o Extractor já
produzia a forma certa; a checagem é rede de segurança, não correção de erro ativo.

**Seis defeitos de coerência, achados por leitura cruzada (commit 59c7cfe).** Não vinham
de medição do banco, por isso nunca tinham entrado no Problems. Ficou a regra de processo:
mudar o contrato de um rule_type em qualquer dos quatro lugares obriga rever os outros
três no mesmo passo. Os seis foram consertados:
- **CC.1 (b55e0bb)** — os exemplos do `OpenAPIMapping` (`'NrCellDu'`, `'type'`, `'$ref'`)
  eram formas que o próprio `rules_check` rejeita, e chegavam ao modelo junto do prompt.
  Viraram as formas válidas por rule_type, com placeholders genéricos, sem valores de uma
  spec específica.
- **CC.2 (0dea7c7)** — o `rules_check` não olhava o objeto de `response` e `request_body`;
  um objeto sem método passava e o gerador descartava a regra em silêncio. Passou a exigir
  `….<method>.responses` / `….<method>.requestBody`, aceitando também o caminho de
  callback. Zero falsos positivos nas 41 regras reais do banco.
- **CC.6 (d60ed59)** — propriedade que é array: o Extractor usava quatro formas diferentes.
  Pela referência OpenAPI uma propriedade É um Schema Object e `items` é campo dele, logo
  a forma é `properties.<nome>.items` (7 casos nos YAMLs); o que distingue um elemento de
  outro é o valor (`$ref` para tipo nomeado, tipo simples senão). Sufixos como
  `.description` passaram a ser rejeitados.
- **CC.5 (c49030d)** — o Planner falava em "sete tipos" e omitia o callback, podendo
  excluir seções de notificação. Passou a listar os oito.
- **CC.3 + CC.4 (b0ac2e5)** — a identidade de duplicata era contraditória: o Validator
  ignorava o valor e o Builder sempre o incluía. Passou a ser por tipo: em `request_body` e
  `response` o valor conta (o PATCH do ProvMnS tem 4 media types e o GET 200 tem 3 — eram
  descartados como duplicata, §3.19); nos demais o endereço é único por construção e o
  valor não conta (funde o enum `[UP]`/`[DOWN]`, §3.27, e o callback repetido, §3.24).

**Reconhecer o tipo importado que só uma seção posterior declara (commit 6d398a4).** Ver
a seção seguinte: o CHECK 4 da Fase 1 marca como import pendente um tipo que aparece
sozinho numa célula de tabela de resposta/corpo.

**Do lado do gerador**, o usuário alinhou o `rule_types.py` aos parâmetros (query na
operação; path em qualquer nível). Ficaram anotados, ainda abertos: o endereço do callback
aceita "path registrador com o método no field" e o planner usa o método de entrega como
registrador; o `address` do path_parameter contradiz a própria orientação; o regex aceita
`/get` (tolerância, benigna).

**Infraestrutura (6ac2a99):** o modelo de embedding e o acesso ao Qdrant passaram a vir do
pacote `qdrant_3gpp_rag`.

**Lição.** Vários desses defeitos passaram porque cada conserto foi feito no ponto pedido,
sem reler os outros três lugares do contrato — e alguns foram introduzidos no próprio
passo de conserto (um comentário que contradizia o prompt recém-alterado). Daí a regra de
processo acima.

## De onde vem o nome do arquivo YAML de um `$ref` externo (§3.23/§3.26)

Investigação de 19/out/2026, sobre o maior defeito aberto: tipos importados de outra
spec (ErrorResponse, Dn, Filter, …) saíam com `$ref` **interno** em vez de externo
(`TS28623_ComDefs.yaml#/…`). Perseguindo *por que*, cheguei a onde a informação do
nome do arquivo realmente mora — e a conclusão reorienta o conserto.

**O reconhecimento do import melhorou, mas o filename continua faltando.** Rodando o
teste `tests/investigation/provmns/test_imported_type_origin.py` (ProvMnS, extractor
real, seções em ordem de documento), os 11 tipos importados passaram a ser reconhecidos
com a spec (`spec=TS 28.623` em todos), mas **todos** com `file=—` → 0 `$ref` externos,
10 internos. A spec chega; o nome do arquivo não.

**Por quê: o nome do arquivo não está no texto normativo de nenhuma spec — só nos
anexos OpenAPI.** Verificado:
- Na TS 28.532, `TS28623_ComDefs.yaml` aparece **só no Anexo A** (o YAML-alvo, proibido
  de usar — é a própria resposta). O corpo e a tabela de imports (12.1.1.4.1-2) dão o
  nome do tipo + "TS 28.623", **nunca** o `.yaml`.
- Na TS 28.623 (a spec de origem), `ComDefs` aparece **só no Anexo C** (61×); as 2
  ocorrências "no corpo" são entradas do índice que apontam para o Anexo C. O corpo
  normativo também não traz o nome do arquivo.
- Reordenar as seções **não resolveria** (corrige uma hipótese que eu havia levantado e
  estava errada): a informação não está em nenhuma seção do corpo, em ordem nenhuma.

**Existe, porém, uma CONVENÇÃO normativa de nomes de arquivo — e está no corpus RAG,
fora de anexo.** Recuperada do `3gpp_rel18_all` (cláusula "Conventions for Open API
specification files", 5.2.9.6 / 5.3.6, da família de specs de regras 3GPP):
> o nome = `TSxxyyy` + `_` + (nome da API **ou**, para dados comuns, o token do grupo
> comum — ex. `CommonData`) + `.yaml`; *"unless a specific file name is indicated in the
> Annex of a 3GPP specification"*.
Exemplos normativos citados: `TS29122_CommonData.yaml#/…`, `TSabcde_Nxxx_Yyy.yaml#/…`.

**A ressalva que define a decisão:** a convenção dá a FORMA e o PREFIXO para qualquer
spec (`TS28623_…`), mas o TOKEN exato do grupo comum **varia por família** — a série 29
usa `CommonData`, a TS 28.623 usa **`ComDefs`**. E o que diz que a 28.623 usa justamente
`ComDefs` (e não `CommonData`) só aparece **no Anexo C da 28.623** — ou seja, a própria
exceção que a cláusula prevê ("unless indicated in the Annex"). Então a convenção pura
produziria `TS28623_CommonData.yaml`, que está errado; o certo (`ComDefs`) só se confirma
no anexo.

**Decisão (19/out/2026): usar `ComDefs` para os tipos comuns da TS 28.623, registrando a
ressalva.** O token `ComDefs` vem do conhecimento de que a 28.623 o usa — informação que,
no fim, só o anexo confirma. Portanto NÃO é derivação pura da convenção nem extração do
corpo: é um token fornecido/conhecido, e deve ser tratado como tal (o canal honesto é o
`helper_context`, que por precedência vence a convenção e deixa registrado que veio de
fora da spec). O que É derivável e genérico (e pode sair da convenção 5.2.9.6 do corpus):
o prefixo `TSxxyyy_` e a estrutura `…_<grupo>.yaml#/components/schemas/<Tipo>`. O que NÃO
é derivável sem o anexo: o token exato `ComDefs` da família 28.x.

Mapeamento tipo→arquivo verificado nos 6 YAMLs oficiais (como evidência, não como fonte
da solução): os tipos comuns — ErrorResponse, NotificationHeader, Dn, Filter, Uri,
NotificationId, DateTime, Float, AttributeNameValuePairSet, AttributeValueChangeSet — são
**sempre** `ComDefs` (96 de 108 refs externas, 1-para-1, sem exceção). O tipo genérico
`resources` espalha-se por 8 arquivos NRM diferentes e **não** é derivável do nome —
esse é o §3.10 (anyOf dos NRMs), já delegado ao gerador/helper_context, fora deste escopo.

**Estado:** o CHECK 4 (commit 6d398a4) fechou o reconhecimento do import (spec presente,
tipo marcado como externo/pendente, deferred dispara). Falta ligar o FILENAME: para os
comuns da 28.623, `ComDefs` via helper_context/convenção, com registro no Reflector de
que foi derivado e de onde; para os NRMs, declarar gap sem inventar. Fonte de verdade e
numeração em `02_Problems_ProvMnS_LEGACY_ate_20261107.txt` §3.23/§3.26.

### A solução implementada: cascata de resolução do filename

Decidido e implementado em 19/out/2026, depois de estabelecer que o nome do arquivo não
existe em texto normativo (só em anexo) e que **não** é derivável do número da spec.

**Onde a definição realmente mora (recapitulando, porque orienta a solução):**
- O nome do arquivo (`TS28623_ComDefs.yaml`, `TS28623_GenericNrm.yaml`, …) só aparece
  **nos anexos OpenAPI**: Anexo A da TS 28.532 (o YAML-alvo) e Anexo C da TS 28.623 (as
  definições comuns). O corpo normativo de ambas dá o tipo + "TS 28.623", nunca o `.yaml`.
- Existe uma **convenção de nomes normativa** no corpus, fora de anexo — cláusula
  "Conventions for Open API specification files" (5.2.9.6 / 5.3.6, das specs de regras
  da **série 29**, ex. TS 29.501): o nome = `TSxxyyy` + `_` + (nome da API **ou**, para
  dados comuns, um token como `CommonData`) + `.yaml`. Ela dá a FORMA e o prefixo para
  qualquer spec, mas o TOKEN do grupo comum varia por família (série 29 → `CommonData`;
  série 28 → `ComDefs`), e esse token exato só o anexo confirma. Por isso a convenção
  sozinha não basta — serve de estrutura, não de resposta.

**A ideia central (o que o usuário pediu):** não hardcodar `ComDefs` (se fosse isso,
bastava o prompt). O anexo contém o CATÁLOGO COMPLETO de pares `tipo → arquivo` que o
documento usa — todos os ~10 arquivos da série 28 mais os de outras. A solução extrai
esse catálogo e usa o arquivo CERTO para cada tipo, genérico para qualquer spec/arquivo.

**Determinístico onde é seguro, LLM onde é ambíguo** (verificado contra o anexo do
ProvMnS: 21/21 refs capturados pelo regex, 0 perdidos, nenhuma forma alternativa):
- O código varre o anexo e monta `tipo → {arquivos}`. Dos 13 tipos, 12 mapeiam para UM
  arquivo (ErrorResponse, Dn, Filter, NotificationHeader, Uri, … → `ComDefs`;
  `Subscription` → `FaultMnS`; `TraceJob` → `GenericNrm`). 1 é AMBÍGUO: `resources`
  aparece em 9 arquivos NRM (cada NRM publica o seu).
- **Um arquivo só** → o código resolve (determinístico, seguro).
- **Vários arquivos** → o código NÃO escolhe; entrega as opções e a **LLM** decide pelo
  contexto da cláusula (qual NRM). O `resources` é exatamente o §3.10, aqui tratado pela
  mesma máquina em vez de delegado por fora.

**A cascata de prioridade** (`resolve_external_filename` em `tools/rag_tools.py`), para
no primeiro degrau que oferece algum arquivo:
1. **helper_context** — o arquivo que o USUÁRIO fornecer (upload opcional); maior
   autoridade, override humano explícito. Vazio quando o usuário não dá nada.
2. **anexo do documento** — lido SÓ pela função (regex), nunca enviado a prompt nenhum;
   pulado quando o documento não tem anexo (releases novas antes do YAML existir).
3. **RAG do corpus** — primeiro filtrado pela spec de origem, depois busca ampla.
4. nada responde → filename vazio, regra ADIADA (gap declarado), nunca inventada.
Em cada degrau o código lê o CONJUNTO de arquivos do tipo: um → resolve; vários →
devolve as opções com sufixo `:ambiguous` para a LLM escolher.

**Peças de código:**
- `utils/parsers.py` — a entrada excluída do anexo passa a guardar seu `content` (só o
  anexo), para o reader poder consultá-lo; os excluídos não chegam ao Planner, então a
  regra "não extrair regras do anexo" continua valendo.
- `nodes/reader.py` — monta `annex_text` separado (campo próprio no state), usado apenas
  pela cascata.
- `tools/rag_tools.py` — `_files_for_type_in_text` (extração determinística, tolera os
  escapes `\_`/`\#` do pandoc — sem isso a leitura do anexo falhava em silêncio) e
  `resolve_external_filename` (a cascata, devolve `(filename, options, source)`).
- `nodes/extractor.py` — na gravação da memória: filename único → grava + registra a
  fonte no `note`; ambíguo → grava vazio e registra as opções no `note`.
- `prompts/section_analyzer_prompts.py` — Q2b: a LLM, ao ver "filename AMBIGUOUS … choose
  among: …" no note, escolhe o arquivo cujo NRM/domínio bate com a cláusula; só das
  opções listadas; se a cláusula não decide, deixa vazio e reporta gap.

**Registro de proveniência:** toda resolução vai para o `note` da memória — "resolved via
helper_context/annex/rag" ou "AMBIGUOUS via … among: …" — então o Reflector e o banco
mostram DE ONDE veio cada filename. Nenhum nome é derivado do número da spec; nenhum é
chutado.

### Adendo — 20/out/2026: o adiamento, revisto

Ao revisar o mecanismo de "adiar" (setembro, docs/plano_regra_adiada.md), três
descobertas mudaram a leitura do que foi feito:

**A premissa estava errada quanto ao que vem da seção futura.** Supunha-se que a seção
que declara o tipo traria o nome do arquivo YAML. Não traz: a tabela "Data types
imported" dá `ErrorResponse   TS 28.623 [44]` — o tipo e a SPEC, nunca o `.yaml` (0
ocorrências de `28623_ComDefs` no corpo do i00, 96 no anexo). E a seção que usa o tipo
(`| ErrorResponse | 4xx/5xx | … |`) não tem nem a spec. Então adiar continua tendo
motivo, mas o que se espera da seção futura é a spec, não o arquivo.

**Só a metade de guardar foi implementada.** A seção que usa o tipo não emite a regra e
o Reflector/Validator não reclamam da falta; mas nada a emite depois. Conferido no
código: a lista de adiados só é lida para a própria seção, só o nome do tipo é guardado
(não a regra), e o prompt do Extractor ainda manda não emitir regra de outra seção. Os
prompts afirmavam que "a seção declarante emite a regra" sem que isso existisse. Na
prática, adiar era perder a regra em silêncio — e não faz sentido adiar sem emitir
depois.

**A hipótese do "[44]" (parágrafo de setembro) foi descartada.** A causa medida em 19/out
(Problems §3.23, hipótese b) é o tipo aparecer ISOLADO na célula da tabela de resposta,
longe da cláusula que o pareia com a spec — não o número de referência colado ao
"TS 28.623".

**Medição** (12 tipos importados declarados no corpo da TS 28.532, sem LLM): o anexo
resolve 10; o RAG resolve 2, com ou sem a spec (saber a spec não ajuda o RAG); os 2 que o
anexo não tem não aparecem em nenhum YAML oficial — não são usados.

**Decisões.** Mantém-se o adiamento, completando a parte que falta (a seção futura emite
a regra; no fim, as que sobrarem saem marcadas). A ordem para o nome do arquivo fica:
helper_context > anexo > RAG > fallback final pela convenção `TS<spec>_ComDefs.yaml`. No
fallback, a regra sai com o score do Reflector no limite de aceitação e o Reflector
explica que a cascata não achou e que se usou a convenção. Com anexo, não há o que
adiar. Também ficaram anotados três defeitos da cascata a corrigir: a Fase 2 decide
adiar antes de a cascata resolver o arquivo; as opções ambíguas não chegam à LLM porque
a memória formatada omite a nota; e a busca da definição do tipo é pulada sem motivo
quando a spec ainda é desconhecida.

---

## Adendo — 21 a 28/out/2026: regras guardadas, RAG reindexado, definições únicas

**A regressão do PerfMnS e a lição de medir nos dois.** O run completo do PerfMnS de
20/out saiu pior que os de agosto e setembro (21 regras, 14 validadas, US$ 0,52). Todas as
mudanças de 18–20/out tinham sido medidas só no ProvMnS. A partir daí ficou como regra:
cada mudança é medida no ProvMnS E no PerfMnS, com os logs guardados em
data/outputs/diagnostic/ (o log de 20/out se perdeu em /tmp). A sonda
tests/investigation/perfmns/test_held_rules_perfmns.py passou a ser o instrumento,
rodando pelo grafo real (Extractor → Reflector → Validator → Builder) só as seções
envolvidas. As causas medidas viraram R.1–R.7 em 02_Problems_ProvMnS_LEGACY_ate_20261107.txt e o plano em
docs/plano_correcao_regras_guardadas.md.

**O RAG reindexado (25–26/out).** A herança perdida (R.1) não era do fluxo: o corpus
tinha só 7 trechos da TS 28.623, e a definição do NotificationHeader não vinha. O
corpus foi reindexado no repositório qdrant_3gpp_rag (bge-base, trechos por árvore de
títulos, com metadados como `defines`, `annex`, `spec_number`). Aqui o fluxo foi alinhado:
a spec processada sai inteira das buscas no corpus (vem só da coleção dela, indexada no
mesmo formato e sem o anexo — o anexo é o YAML que se quer gerar, não conhecimento); a
definição de um tipo importado é pedida pelo metadado `defines`; uma spec citada como
contexto é buscada só nela; e o Reflector exclui a própria seção pelo metadado de
cláusula, não pelo texto. Com isso o allOf do NotificationHeader voltou.

**As regras guardadas, emitidas uma vez (27/out).** As cópias do hysteresis não vinham
de seções diferentes, e sim do retry da seção que resolve o tipo: a regra guardada era
reemitida a cada tentativa, e — o ponto principal — continuava com o id da seção que a
guardou. O Reflector e o Validator a julgavam pelo veredito daquela seção, onde o tipo
ainda estava guardado, e mandavam "mover para deferred_rules"; o Extractor obedecia e
criava mais cópias. Agora a regra completada é emitida uma única vez, como regra da seção
que resolveu o tipo; o Extractor é avisado, em toda tentativa, das regras que o código já
emitiu e não deve escrever; e uma cópia que ele escreva mesmo assim é descartada pelo
código, que é quem sabe qual é a sua. Junto: regra guardada sem $ref (ou com o tipo já
resolvido) volta ao fluxo em vez de sumir (R.2); `Error-Response` e `ErrorResponse` são o
mesmo tipo (R.5); e uma correção pedida que o Extractor não responde fica pendente até
ser respondida, uma entrada por regra — a nova instrução substitui a antiga, e o
Validator recebe a que já falhou para escrever outra mais clara. Na sonda do PerfMnS as
16 regras saíram validadas, sem cópia.

**O callback espúrio e a decisão de uma definição única (27–28/out).** O PerfMnS ganhava
um callback que o YAML oficial não tem. A investigação mostrou que a mesma ideia errada —
"recurso no consumidor é callback" — estava espalhada: no Extractor (um parágrafo de
julho que um conserto de agosto não removeu), no Planner (o texto do CC.5), na Fase 2, e
cada etapa tinha a sua própria redação de callback vs path. A referência OpenAPI resolve
sem ambiguidade: um callback pertence a uma operação-mãe da API e sua chave é uma
expressão avaliada na requisição/resposta dessa operação. O PerfMnS não tem operação
nenhuma ("Mapping of operations" vazia), logo não pode ter callback; o ProvMnS e o
FileData têm a operação que carrega o endereço. Decidiu-se então ter UMA definição de
cada um dos oito tipos de regra (prompts/rule_type_definitions.py), escrita no código,
com duas partes rotuladas — REFERENCE (citação literal da OpenAPI 3.0.1, com o objeto de
origem) e 3GPP CONVENTION (o que é observado na spec e nos YAMLs, com onde foi
verificado) — e entregue igual a todas as etapas que decidem ou julgam tipo de regra. Uma
categoria intermediária, "derivado", foi descartada: na revisão, a maior parte era a
referência reescrita e o resto estava com o rótulo errado. As redações próprias de cada
prompt saíram. Resultado na sonda do PerfMnS: nenhum callback. Na sonda do ProvMnS
apareceu um path_operation em `/{notificationTarget}` (validado), porque a convenção do
placeholder estava só na definição de callback; isso e outras observações ficaram
guardados em data/outputs/diagnostic/provmns_callbacks_20261028/ para análise.

**O Planner e o contrato (28/out).** Duas descobertas sobre o que o Planner escolhe. A
primeira: o nível LOW do prompt pedia literalmente "sections that provide mapping context
or overview", e ele escolhia cláusulas só em prosa (Description, URI) como "apoio" — que
não geram regra e só gastam tentativas. O LOW passou a ser só tabela que traz regras ou
fatos de que outras seções dependem (como a tabela de tipos importados), e cláusula só em
prosa saiu. A segunda: o Planner decide por uma prévia de 500 caracteres, e a cláusula do
POST do PerfMnS começa por uma tabela de query parameters vazia — as tabelas do corpo e das
respostas ficam depois do corte, e ela às vezes ficava de fora. A linha de cada seção
passou a trazer, lidos por código do texto inteiro, os títulos de todas as tabelas (com a
marca "(empty: n/a)") e os sinais de cada tipo de regra — métodos, paths, códigos de
status, media types, tipos de dado —, com o vocabulário tirado das mesmas definições. Os
sinais são delicados: casamento de padrões lê palavra em outro sentido (um JSON Pointer de
exemplo como path, um valor como código de status). Os casos vistos e o estreitamento de
cada um estão anotados no próprio código, e há uma chave para desligar
(settings.PLANNER_SECTION_SIGNALS) se um run mostrar o Planner enganado por um sinal
errado. Por fim, as seções do formato de arquivo XML entravam no plano porque o contrato
apontava como bloco de stage 3 a cláusula-pai do serviço, que contém também outras
soluções; o localizador passou a apontar a cláusula da própria solução RESTful HTTP, e o
resumo do que fica fora de escopo passou a usar a mesma profundidade.

Discutiu-se também mandar ao Planner o texto inteiro das seções: cabe (o bloco RESTful
da ProvMnS tem ~32 mil tokens), mas é grande para uma decisão de seleção. Ficou-se com
informação estrutural, copiada e não interpretada, que custa pouco: além dos títulos das
tabelas, o nome das colunas de cada uma (lido da linha de cabeçalho nos dois formatos de
tabela que a conversão do .docx produz) e o caminho de títulos acima da seção — uma
cláusula que se chama só "POST" ou "URI" passa a dizer de que recurso é. Os metadados do
RAG (`defines`) foram considerados e descartados: não deixariam lento, mas também são
calculados por regra de texto e só ajudam em seções de tipo, que o título já identifica.
Os sinais ficaram ligados, com a chave e o aviso.

Ainda no Planner, ao medir 5 rodadas por MnS, apareceram duas instabilidades, e as duas
eram de formato, não de julgamento. A primeira: duas seções de borda (o overview de
recursos da PerfMnS; a cláusula URI de `{notificationTarget}` da ProvMnS) caíam entre duas
regras que se contradiziam para elas — o LOW mandava incluir "overview table" e a regra de
prosa mandava excluir "contexto/apoio"; e uma frase herdada do CC.5 ("do NOT exclude it
for lacking a path") servia de brecha para o Planner incluir prosa por ser sobre callback.
A regra de prosa passou a ser decidida pelo campo `tables:` da linha (tabela com conteúdo
nunca é excluída como prosa) e a frase saiu. A segunda: com duas listas livres
(escolhidas, excluídas), o modelo às vezes esquecia uma seção — não a escolhia nem a
excluía — e, em 2 de 5 rodadas da PerfMnS, devolveu identificadores que não eram os
`section_id` oferecidos, e o plano inteiro foi descartado. A resposta passou a ter um
schema montado a cada chamada, com um campo obrigatório por seção oferecida
(`s<section_id>`): o modelo não escreve identificador e não pode deixar seção sem
decisão. Resultado: 5 de 5 planos idênticos nas duas MnS, toda seção com decisão e
motivo, nenhuma resposta inválida. Os sinais por padrão ficaram desligados: medidos com e
sem, a diferença foi de uma seção de borda por MnS, dentro da variação, sem ganho que
compensasse o risco de falso positivo.

**Regras retidas, campo herdado e o que Reflector e Validator enxergam (28–29/out).** O run completo
da PerfMnS de 28/out 20:06 deu 18 regras, uma XX: `properties.notificationType` de
NotifyThresholdCrossing, retida na 255 e nunca resolvida. O campo é herdado — vem do
NotificationHeader pelo `allOf`, e no YAML oficial NotifyThresholdCrossing não tem essa
propriedade nem `NotificationType` aparece em lugar nenhum. A Fase 2 tinha marcado o campo
como herdado; o Extractor o pôs em `deferred_rules` mesmo assim. A causa era uma ordem de
decisão que nenhum texto dava: o caso 3 das REFERENCE CASES mandava "toda regra" com tipo
retido para `deferred_rules`, "inclusive propriedade de schema", e as regras de herança
mandavam não emitir o campo; para um campo herdado de tipo retido as duas valiam, e o
modelo escolheu reter. Mudar só a Fase 2 não bastaria: o código acrescenta à lista de
retidos todo tipo sem origem declarada, o que está certo (a lista é de tipos, não de
regras). O conserto foi pela regra: o Extractor passou a responder três perguntas em
ordem — a regra pertence a esta seção? (campo herdado, regra de outra seção ou pulada não
é escrita em lugar nenhum); o que ela escreve?; vai para `rules` ou `deferred_rules`? —, e
`deferred_rules` passou a ser descrito como lugar só de regra que deve existir e espera a
origem do tipo. Descartar no código a retida de campo herdado foi considerado e
recusado: a retida é o rastreio do que faltou e não pode sumir sem julgamento.

Para isso, as retidas que nenhuma seção resolve ganharam uma revisão final: o Builder,
no fim do plano, acrescenta uma entrada por seção que as reteve; o Extractor as entrega
sem chamada de extração; Reflector e Validator as julgam uma vez, com o veredito da seção
de origem e a nota de que não são retidas de novo. Correção volta ao Extractor até a
última tentativa (e a última versão fica, não validada, se continuar errada); descarte
sai do banco e fica em `metadata.held_rules_discarded`, com o motivo. A busca de "regras
faltando" fica desligada nessa revisão: o lote tem só as retidas, e compará-lo com a
seção inteira faria cobrar regras que já estão no banco.

Run completo da PerfMnS de 28/out 23:15: 17 regras, 17 OK, US$ 0,24 (antes 18, uma XX,
US$ 0,27). O `notificationType` não foi escrito; as quatro retidas legítimas da 255 e
as de ErrorResponse da 251 foram resolvidas pelas seções (261, 263, 253), e a revisão
final não precisou rodar — só foi exercitada numa simulação sem LLM.

Nesse run a 242 usou as 3 tentativas por uma regra "faltante" que nunca apareceu. Uma
sonda só da 242 (tests/investigation/perfmns/test_missing_rules_perfmns.py) mostrou o
texto: era a própria regra validada — o Reflector disse que ela "identifica o método POST
mas não o path". As listas de regras com que Reflector e Validator comparam iam resumidas: na
checagem de faltantes do Reflector, tipo, nome e `rule_text` cortado em 80 caracteres,
sem o mapping; no Validator, sem o `openapi_object`, que é onde está o path. Quando o
path caía depois do corte, o agente via um POST sem path. Toda lista de regras que um deles
lê passou a ir inteira (utils/parsers.format_rule), assim como os motivos de descarte e
as instruções de correção, que também eram cortados. Sonda da 242: antes 1 em 3 com a
faltante fantasma, depois 5 em 5 de primeira.

## 03 a 07/nov/2026: a regra pendente criada na origem, consertos e o run completo

**Fase 0 (03/nov).** Com `LOG_LEVEL=DEBUG`, o log mostra o motivo inteiro do Validator e o raciocínio do
Reflector, e o relatório de diagnóstico guarda cada regra inteira, inclusive as reprovadas (N.16). O modo
de diagnóstico estava desligado e sua importação, quebrada.

**N.6: julgar pela seção errada (03/nov).** A sonda das 14 seções reproduziu a perda com os motivos
inteiros: a 184 recebeu 42 regras retidas e reprovou 37; em 27 o Reflector dizia que a regra "não
pertence à seção 184". A causa era julgar a regra pela seção que a emitia, não as cópias. Detalhe em
`problems/finding_problems.md`.

**O fluxo novo (07/nov, `plano_regra_pendente_completar.md`).** A regra cujo `$ref` aponta para um tipo
sem origem declarada é criada e julgada **na própria seção** (`pending_rules`); aprovada, espera o tipo
na memória (`awaiting_completion`). A seção que resolve o tipo completa o `$ref` por código, o Reflector
verifica só a mudança e o Validator entra só com score abaixo de 0,7. A regra que nunca se completa fica
no banco com nota (`rules_never_completed`); a revisão final deixou de existir. Decisões do usuário no
caminho: a regra pendente é uma regra como qualquer outra; o Extractor a devolve numa lista à parte; quem
completa é o código, porque o valor do `$ref` já é conhecido pela pré-análise.

**Consertos do mesmo dia.** N.20: o prompt de verificação recusava a complementação correta de tipo
local, em que ANTES e DEPOIS são iguais. N.22: um placeholder do endereço do consumidor não é path.
N.17: o limite de nova tentativa passou de 10% a 0. N.18(a): `_dedupe_rules` fica com a validada. P9: um
corpo de resposta sem código de status não vai para `default` (os 46 `default` dos YAMLs são de erro).
N.8: `required` só com nomes de propriedade. N.10: o Reader reconhece título de cláusula escrito como
texto comum. N.12: uma propriedade array é uma regra só, como a spec e o YAML a escrevem. N.23: as etapas
de faltantes recebem a lista "pular" da Fase 3 e as regras validadas de outras seções no mesmo path ou
schema.

**Mudanças no instrumento (`openapi_analysis`).** O `items` de propriedade deixou de ser regra própria
(113 -> 107 alvos na ProvMnS v18.2.0), e um `default` do oficial passou a ser coberto pelos `4XX`/`5XX` do
banco na mesma operação. Os números anteriores foram recalculados com o instrumento atual.

**Run completo da ProvMnS, sem a errata (07/nov, `docs/run_provmns_20261107/`).** Cobertura 95/107
(88,8%), contra 87 em 15/set e 83 em 02/nov; fidelidade 83,9%; 12 faltantes; 123 regras; US$ 1,99 em
683 chamadas. Confirmados: N.6 (35 complementações, nenhuma regra pendente fora do banco), N.22, P9, N.8
(lixo), N.12, N.10 (a seção é lida, mas com o nome do título, `NotifyMoiEvent`). O N.23 não estava
aplicado neste run.

**Correção de uma conta minha.** Eu disse que o N.17 custou US$ 0,21. Não custou nada neste run: as 20
novas tentativas teriam acontecido com o limite antigo. Os US$ 0,21 a mais contra 02/nov vêm de mais
chamadas (683 contra 554), porque regras que antes se perdiam agora são julgadas; o custo por chamada
caiu 9%. As novas tentativas sem resultado foram as da 175 e da 176, que viraram o N.23.

**Análise do que restou (07/nov, sem rodar nada).** Cada faltante, extra e valor diferente foi conferido
no texto da spec e no YAML oficial. O que resta ficou numa versão nova e curta dos problemas,
`problems/03_Problems_ProvMnS.txt`; o documento completo foi marcado item a item. Saíram
quatro defeitos novos, todos com causa achada no log ou no código:
- **N.24:** o Validator descartou uma regra como duplicata de si mesma (204 do callback notifyMOIChanges).
- **N.25:** a linha `error` das tabelas IS, que não tem código de status, ganhou um código inventado. Isso
  produziu os `4XX`/`5XX` repetidos e o 400 do PATCH.
- **N.26:** o Builder inclui à força até regras descartadas.
- **N.27:** a linha "n/a | map(...)" do Resource não vira `additionalProperties`.

O N.9 também ganhou causa: a spec define a variável da URI como o campo `notificationRecipientAddress`.

**A coluna M, revista.** Eu tinha classificado os `required` a mais como spec x YAML. Não é. Pela regra que
o `openapi_analysis` já usa, um `required` a mais é erro quando rejeita uma mensagem que a spec aceita, e
`M` é um qualificador de suporte, não presença no JSON. A descrição da própria spec torna condicionais
`PatchItem.from`, `PatchItem.value`, `MoiChange.value` e `Scope.scopeLevel`. Nesses campos o oficial
está certo e o banco erra. Lição: a classificação "spec x YAML" exige ler a descrição da linha, não só a
coluna S.

**Outra correção minha.** O registro antigo dizia que o `yang-data+json` do callback notifyMOIChanges era
lacuna da fonte. Não é: a 12.1.3.2.5, do solution set YANG/NETCONF, o exige. O que o tira do banco é o
Planner, que exclui o 12.1.3 de propósito. Fica como decisão de escopo.

## Erros de redação da spec (3GPP TS 28.532)

Seção à parte para os erros que estão no texto da 3GPP, e não no pipeline. Cada um foi conferido
no arquivo que o pipeline lê (`data/inputs/3gpp/md/28532-i20.md`, linhas citadas) e na release
seguinte (`28532-k00.md`). O primeiro caso tem registro detalhado acima, em "Erro de grafia na
própria spec".

**Política (decisão de 13/set/2026):** não se faz o pipeline adivinhar a grafia certa; o
requisito é só **não duplicar**. Sair com o nome errado é aceitável. A exceção em aberto é o caso
em que o erro quebra uma referência (`NotifyEvent`, abaixo).
**Substituída em 07/nov:** a forma certa entra pela errata do usuário (ver a decisão no fim desta
seção). O pipeline continua sem adivinhar, e a coluna "Estado" diz se a errata já cobre o caso.

### Grafia de nomes

| Erro na spec | Onde (i20) | Forma correta e frequência | Na k00 | Efeito no pipeline | Estado |
|---|---|---|---|---|---|
| `NotifyAttributeValueChanges`, sem "Moi" | tabela 12.1.1.3.2.4.3.1-2, L5964 | `NotifyMoiAttributeValueChanges`, 6x (contra 1) | persiste | tipo retido nunca casa com o definido (N.19); não se repetiu em 07/nov | **na errata** |
| `NotifyMOICreation`, `NotifyMOIDeletion`, "MOI" em maiúsculas | mesma tabela, L5962-5963; 12.1.1.4.1, L6036 | `NotifyMoiCreation` 5x (contra 2), `NotifyMoiDeletion` 6x (contra 2) | persiste (2x cada) | grafia minoritária no `$ref`; casa pela normalização de caixa (R.5) | **na errata** |
| `NotifyMOIAttributeValueChanges`, `NotifyMOIChanges` | tabela 12.1.1.4.1-1, L6040, L6044 | `NotifyMoiAttributeValueChanges`, `NotifyMoiChanges` | persiste (1x cada) | mesmo caso da linha acima | **na errata** |
| Título `12.1.1.4.1a.10 Type NotifyMoiEvent` | L7199 | `NotifyEvent`: a tabela da própria seção (L7201), as tabelas de tipos (L5969, L6048), o anexo e o YAML oficial | persiste | run de 07/nov: o schema saiu `NotifyMoiEvent` (5 extras + 4 faltantes) e o allOf saiu XX (N.10, N.26) | **na errata**, a medir |
| `noitifyMOIChanges`, letras trocadas | enum `CmNotificationTypes`, L7305 | `notifyMOIChanges` | persiste | 07/nov: o banco saiu certo (`notifyMOIChanges`) | **na errata** |
| `Error-Response`, com hífen | PerfMnS, 12.3.1.2.3.2.1.3.1 POST, L8600 | `ErrorResponse` | persiste | o tipo retido não casava com o resolvido (R.5) | consertado no código (hífen e caixa casam) e **na errata** |
| Media types do PATCH com duas grafias | `vnd.3gpp.merge-patch+json` e `vnd.3gpp.json-patch+json` em 12.1.1.1.4.2 (L5186, L5192); `3gpp-merge-patch+json` e `3gpp-json-patch+json` em 12.1.1.3.2.1.3.3 (L5823, L5829) | o YAML oficial usa só a forma `3gpp-…` (3x contra 2) | persiste | 6 corpos do PATCH contra 4 no oficial (N.21), confirmado em 07/nov | **na errata**, a medir |
| `mOIChanges`, "OI" em maiúsculas | SS parameter name, tabela 12.1.1.2.5-1, L5516 | `moiChanges` (29x contra 1) | corrigido na k00 | 07/nov: o banco saiu certo | **na errata** (achado e acrescentado em 07/nov) |
| `notifyAttributeValueChanges`, sem "MOI" | descrição na tabela 12.1.1.3.2.4.3.1-2, L5964 | `notifyMOIAttributeValueChanges` | persiste | texto de regra; nenhum efeito medido | **na errata** (achado e acrescentado em 07/nov) |
| `notifyMOIAttributeValueChange`, sem o "s" | descrição do enum, L7303; títulos 12.1.2.2.4 e 12.1.3.2.4 (XML e YANG) | `notifyMOIAttributeValueChanges` | persiste | as cláusulas 12.1.2 e 12.1.3 ficam fora do plano | **na errata** (achado e acrescentado em 07/nov) |

### Contradição dentro da spec

| O que diverge | Onde (i20) | O que o oficial faz | Estado |
|---|---|---|---|
| `modificationsIn` como **query** | changeMOIs, tabela 12.1.1.1.8-1, L5311 (k00: L5126, igual) | nenhum query param; o mesmo dado (`modificationList`) é o **corpo** na 12.1.1.1.4.2 e na cláusula SS do PATCH | 1 extra no run de 07/nov (N.11); **na errata** (07/nov) |
| `scope` e `filter` do DELETE | IS 12.1.1.1.5-1 diz `n/a`; SS 12.1.1.3.2.1.3.4-1 diz `O` | não tem | spec x YAML; o `openapi_analysis` conta como melhoria |

### O que a spec não diz (e por isso está na errata)

Fatos do YAML oficial que não estão em nenhum texto da spec. Procurei no corpo da 28.532 (até o Anexo A, L11512),
na `28623-i40.md` e na parte do FaultMnS. Nenhum agente teria como deduzi-los, porque estão só no Anexo A, que é o
próprio YAML. Ler o Anexo seria copiar a resposta. Entram como **entrada a mais do usuário** (bloco "Information the
spec does not give" da errata), que registra que vieram de fora da spec. Por isso não contam como defeito do pipeline.
Lista conferida em 13/nov contra a errata atual.

| Fato do oficial | O que a spec traz | Efeito sem a errata | Na errata |
|---|---|---|---|
| `ErrorResponseDefault`, `ErrorResponseGet` e `ErrorResponsePatch` vêm de `TS28623_ComDefs.yaml` | só os nomes, nas tabelas IS→SS; não estão na tabela de importados 12.1.1.4.1-2 nem no texto da 28623-i40.md | `$ref` local (N.7) | sim (07/nov) — mas ainda sem efeito: a Fase 1 não lê a errata (N.7, 04) |
| `SpecificProblem` vem de `TS28532_FaultMnS.yaml` | só o nome, como tipo de campo (L5544, L7221) | `$ref` local (N.7) | sim (07/nov) — mesmo caso |
| GET 200 com três media types: `application/json` e `vnd.3gpp.object-tree-hierarchical+json` (`$ref Resource`), `vnd.3gpp.object-tree-flat+json` (array de `Resource`) | nada | 2 faltantes | sim (07/nov) |
| PATCH: 200 com `Resource` (`application/json`) e 204 sem corpo | saída e status sem código; delega à TS 32.158 cl. 6.4.2/6.4.3 | 2 faltantes | sim (07/nov) |
| Corpo do callback notifyMOIChanges com `application/json` **e** `application/yang-data+json` | a 12.1.1.2.5 (REST) dá `application/json`; a 12.1.3.2.5 (YANG/NETCONF) reusa o mapeamento com `yang-data+json` "and not application/json". Cada uma fala do produtor do seu solution set; juntar os dois foi escolha do autor (o endpoint do consumidor recebe dos dois) | só um media type | sim (08/nov) |
| `Resource` = `oneOf` [objeto da 12.1.1.4.1a.1, `anyOf` dos 19 NRMs] | "contained in the NRM definitions", sem nomes; a lista cresce por decisão editorial a cada release | composição faltando (N.31) | sim (07/nov), com o arquivo e o nome de cada NRM |
| ~~`ErrorResponseGet` no `default` do GET~~ | **entrada errada** (corrigida em 12/nov): a spec escreve `ErrorResponseGet` na tabela IS→SS do GET (L5093); o `ErrorResponse 4xx/5xx` da tabela SS é outra resposta | — | **retirada** (12/nov) |

**Os `$ref` do oficial e a errata** (conferido em 13/nov: os 47 `$ref` distintos do YAML Rel-18 contra o corpo da
spec sem o anexo). O nome do arquivo `.yaml` **nunca** aparece no texto da spec, para nenhum tipo. Quando a spec diz
de qual spec o tipo vem, o pipeline acha o arquivo sozinho (anexo ou corpus); a errata só entra quando a spec não dá
a origem ou nem o nome:

| `$ref` do oficial | Na spec | Na errata |
|---|---|---|
| 19 NRMs do `anyOf` do `Resource` (ex.: `TS28541_NrNrm.yaml#/components/schemas/resources-nrNrm`) | nem o nome nem o arquivo | sim: arquivo e nome de cada um |
| `ErrorResponseDefault/Get/Patch` (`TS28623_ComDefs.yaml`) | só o nome, sem a origem | sim: origem e arquivo |
| `SpecificProblem` (`TS28532_FaultMnS.yaml`) | só o nome, sem a origem | sim: origem e arquivo |
| `ErrorResponse` (`TS28623_ComDefs.yaml`) | nome e origem (uma seção da spec); o arquivo veio do anexo na seção 200 | só a grafia (`Error-Response`) |
| `Dn`, `Filter`, `Uri`, `NotificationHeader`, `NotificationId`, `AttributeNameValuePairSet`, `AttributeValueChangeSet` (`TS28623_ComDefs.yaml`) | nome e spec de origem (TS 28.623) | não precisa |
| 15 tipos locais (`Resource`, `Scope`, `PatchItem`, `MoiChange`, `Notify*`…) | definidos na própria spec | só a grafia de alguns nomes |

Fora da errata de propósito: `MoiChange.path` como `$ref Uri` (D.7) — o banco segue a spec (`string`) e está certo;
ver "Escolha do autor em que o banco já está certo", abaixo.

**Decisão do usuário (07/nov): vai para a errata toda informação que falta para produzir o banco**, seja erro
de redação, seja fato que só o YAML oficial define. Assim a errata também mapeia o que a spec não dá. Todos
os itens acima foram acrescentados a `data/inputs/auxiliary/user_errata_28532.md`, que passou de 1.452 para
4.081 caracteres. O Reader cortava cada arquivo auxiliar em 2.000 (fixo no código); desde 08/nov o limite é
`AUX_DOC_MAX_CHARS = 16000` em `settings.py` (N.28).

### Errata: as decisões e o motivo de cada entrada (consolidado em 08/nov/2026)

A errata (`data/inputs/auxiliary/user_errata_28532.md`, entrada `--aux`) é o canal para o que o pipeline **não
tem como deduzir** lendo a spec. Ela não conserta o pipeline: se a informação está na spec ou numa spec que a
cobre, o certo é o pipeline ler, e a falta é defeito dele. Critério de cada entrada, com o motivo:

**1. Erro de redação da spec** — a spec escreve um nome ou media type errado, e a forma certa é a que a própria
spec usa na maioria das vezes, a do anexo e a do YAML. O pipeline não deve adivinhar qual grafia vale (política
de 13/set, substituída em 07/nov pela errata). Entradas: os nomes da tabela "Grafia de nomes" acima
(`NotifyMoi*`, `NotifyEvent`, `noitifyMOIChanges`, `Error-Response`, `mOIChanges`,
`notifyAttributeValueChanges`, `notifyMOIAttributeValueChange`) e os media types `vnd.3gpp.*-patch+json` do
PATCH.

**2. Contradição dentro da spec** — duas cláusulas dizem coisas diferentes, e só o YAML mostra qual vale.
Entrada: `modificationsIn` (query na 12.1.1.1.8-1, corpo do PATCH na 12.1.1.1.4.2 e na cláusula SS).

**3. Escolha do autor do YAML** — o YAML faz algo coerente com a spec, mas que nenhum texto da spec diz; é
decisão editorial de quem escreveu o YAML (ou fato que só o Anexo A, que é o próprio YAML, registra). Ler o
Anexo seria copiar a resposta. Entradas:
- `ErrorResponseDefault/Patch/Get` em `TS28623_ComDefs.yaml` e `SpecificProblem` em `TS28532_FaultMnS.yaml`
  (o arquivo de cada tipo; a spec dá o nome, nunca o `.yaml`);
- ~~o `default` de erro de cada método (PUT/DELETE `ErrorResponseDefault`, PATCH oneOf, GET `ErrorResponseGet`)~~
  — **retirada em 12/nov** (decisão do usuário): a spec já escreve o tipo de cada método nas tabelas IS→SS (i20
  L5029 PUT, L5093 GET, L5148 DELETE, L5218-5227 PATCH "ErrorResponseDefault, or ErrorResponsePatch", com o media
  type de cada um), e "erro sem código vai em `default`" é regra geral do OpenAPI, que fica no código/prompt. A
  linha ainda fazia o pipeline trocar o tipo dos 4XX/5XX do GET (N.32) e descartar os do DELETE (N.33). O banco de
  15/set, sem errata, já tinha o `default` do GET e do DELETE e os 4XX/5XX certos;
- os três media types do GET 200 (json, `object-tree-hierarchical+json`, `object-tree-flat+json`);
- o 200 (`Resource`) e o 204 do PATCH (a spec delega à TS 32.158 6.4.2/6.4.3);
- o `yang-data+json` no corpo do callback notifyMOIChanges, junto com `application/json`: a 12.1.1.2.5 (REST)
  dá `application/json`, a 12.1.3.2.5 (YANG/NETCONF) reusa o mapeamento com `yang-data+json` "and not
  application/json" — cada uma fala do produtor do seu solution set; o YAML junta os dois porque o endpoint do
  consumidor recebe de produtores de qualquer um, mas a spec não diz para juntar;
- o `anyOf` dos 19 NRMs em `Resource` (a spec diz "contained in the NRM definitions", sem nomes; a lista cresce
  por decisão editorial a cada release).

**Regra da errata** (usuário, 12/nov): só entra o que é **específico daquela spec e daquela MnS** — erro de
redação ou contradição da spec, a consertar ao gerar, e a escolha do autor para o YAML daquela MnS. Regra geral
nunca: tudo o que é geral fica no código/prompt, e as decisões nossas ficam explicadas no texto (04_Problems,
RASTREIO). Ex.: a contradição `AdditionalText` × `string` (N.34) e o alcance da linha do `default` (N.32/N.33)
são consertos do pipeline, não entradas da errata.

**O que NÃO vai para a errata** (decisões do usuário, 08/nov):
- regra geral de outra spec que se aplica a todas as MnS — ex.: "only the id is required" (TS 32.158 7.6): o
  pipeline deve consultar a spec de regras de projeto (N.30), não a errata;
- informação que a própria spec escreve e o pipeline não guarda — ex.: `style`/`explode` dos query params, que a
  tabela do GET escreve (D.3): é o formato da regra que deve guardar;
- defeito de leitura do pipeline (título sem estilo, corte do documento, chave do callback): conserto no código ou
  nas definições.

**Escolha do autor em que o banco já está certo — fora da errata** (decisão do usuário, 10/nov). Aqui o YAML
oficial escreve diferente do banco, mas o banco segue a spec e aceita os mesmos valores. Não é erro de redação
nem lacuna, então **não entra na errata**. Fica registrado só como caminho, caso um dia se queira o banco
idêntico ao do autor: aí bastaria uma entrada no critério 3 com o valor dele.
- `MoiChange.path` (D.7 do 04_Problems): a spec (tabela 12.1.1.4.1a.4) diz `string`, e o banco (seção 205)
  escreveu `type: string`. O Rel-18 escreve `$ref: 'TS28623_ComDefs.yaml#/components/schemas/Uri'`, e o `Uri`
  da 28.623 é `type: string`. **O banco está certo:** segue literalmente a tabela da spec, e o valor aceito é o
  mesmo (qualquer string); o oficial só dá nome ao tipo, porque o campo guarda segmentos de caminho de URI. A
  medição de 09/nov o julgou "different, but right (same meaning)". Entrada possível, se um dia se quiser igual
  ao autor: "MoiChange.path: `$ref TS28623_ComDefs.yaml#/components/schemas/Uri`".


### Respostas de erro: `default` × `4XX`/`5XX` na mesma operação (D.10 e N.37, 09–10/nov/2026)

**O problema.** A spec escreve o erro de cada método em **dois lugares**, com tipos diferentes: a tabela de
mapeamento IS→SS diz "erro → <tipo>" **sem código** (vira `default`), e a tabela do método diz "ErrorResponse
4xx/5xx" **com código** (vira `4XX` e `5XX`). Cada seção gera a sua regra e está certa sozinha; juntas, a mesma
operação fica com as duas formas. No PUT são 3 regras de 2 seções:

| Regra | Seção | De onde vem na spec | Endereço | Valor |
|---|---|---|---|---|
| 1 | 163 | tabela de mapeamento ("erro", sem código) | `put.responses.default` | ErrorResponseDefault |
| 2 | 188 | tabela do método ("ErrorResponse 4xx/5xx") | `put.responses.4XX` | ErrorResponse |
| 3 | 188 | idem | `put.responses.5XX` | ErrorResponse |

Pela OpenAPI, um erro 404 casa com o mais específico (`4XX`); `default` só vale para código não declarado. Com
`4XX` e `5XX` declarados, nenhum erro chega ao `default`: uma das formas sobra. Um `oneOf [A, B]` num `default` é
**uma** regra só (o valor carrega os dois tipos).

**Oficial × banco (run de 09/nov):**

| Operação | Oficial (Rel-18) | Banco (09/nov) | Situação do banco |
|---|---|---|---|
| PUT | `default` → ErrorResponseDefault | `default` → ErrorResponseDefault (163)<br>`4XX`, `5XX` → ErrorResponse (188) | as duas formas juntas |
| PATCH | `default` → oneOf [ErrorResponseDefault, ErrorResponsePatch] | `default` → oneOf [ErrorResponseDefault, ErrorResponsePatch] (167)<br>`4XX`, `5XX` → ErrorResponse (190) | as duas formas juntas |
| GET | `default` → ErrorResponseGet | `default` → ErrorResponseGet (164)<br>`4XX`, `5XX` → ErrorResponseGet (189) | as duas formas; nos ranges o tipo está errado (N.32) |
| DELETE | `default` → ErrorResponseDefault | `default` → ErrorResponseDefault (168) | só `default`; os ranges da spec foram descartados (N.33) |
| 5 callbacks | `default` → ErrorResponse | `4XX`, `5XX` → ErrorResponse (198) | só os ranges: melhoria |

O oficial põe **uma** resposta de erro por operação, sempre em `default`. `ErrorResponse` (callbacks) e
`ErrorResponseDefault/Get/Patch` (operações) estão no mesmo arquivo, mas em operações diferentes: isso não é
conflito. A questão é ter as duas formas **na mesma** operação (não é defeito do banco; ver abaixo).

**Decisão final (usuário, 12/nov): o banco gera as três; a D.10 vale só no `openapi_analysis`.** O banco
continua gerando `default`, `4XX` e `5XX` na mesma operação, como hoje, sem lógica a mais, para o usuário conhecer
tudo o que a spec escreve. Gerar as três, quando a spec escreve as três, **não é erro**: usar `default` ou
`4XX` + `5XX` é preferência do usuário (ou do autor, na errata do `openapi_generator`). Na medição, a forma que
sobra conta como **extra não útil (decisão do usuário)**, e o relatório diz qual configuração usar. O desenho do
Validator descrito em "Onde aplicar" abaixo **não será feito**; fica como registro. Continuam defeitos do banco
só o N.32 (tipo errado nos ranges do GET), o N.33 (ranges do DELETE descartados) e o `$ref` local (N.7).

**Por que são três regras — não é erro, é como a spec é (13/nov).** A spec escreve o erro de cada método em duas
seções que não se citam. No GET:

| Seção | O que a spec escreve | Regra gerada | Por quê |
|---|---|---|---|
| 12.1.1.1.3 Operation getMOIAttributes (164), Table 12.1.1.1.3-2, L5093 | `status \| response body \| error \| ErrorResponseGet` (sem código) | `get.responses.default` → `ErrorResponseGet` | convenção geral do prompt (`rule_type_definitions.py` L217-231): corpo de erro sem código vira `default`; nunca um código que a linha não escreve |
| 12.1.1.3.2.1.3.2 HTTP GET (189), Table 12.1.1.3.2.1.3.2-3, L5786 | `ErrorResponse 4xx/5xx` | `get.responses.4XX` e `5XX` → `ErrorResponse` | a spec escreve o código; "4xx/5xx" vira duas regras |

O schema (`ErrorResponseGet`) é o formato do corpo, não um código; `4XX`/`5XX` são faixas de código. Com `4XX` e
`5XX` declarados, o `default` nunca é usado para erro, e os schemas diferem (o do método × o genérico). O oficial usa
só o `default` com o tipo da tabela IS→SS; no PATCH, `oneOf`, porque a spec liga o tipo ao media type do pedido
(L5225-5228 e L5352-5354). **Decisão do usuário (13/nov): nenhuma lógica nova** — o banco gera as regras `4XX`/`5XX`
e as `default` como a spec escreve, e o autor decide depois, ao gerar o YAML, quais usar. A convenção do prompt
também torna desnecessária a linha retirada da errata (o erro do PATCH em `400`, visto em 15/set, não deve voltar; conferir no próximo run).

**A decisão (D.10, do usuário, 10/nov; tabela final de 12/nov).** Por operação, só no `openapi_analysis`:

| Na mesma operação | `default` | `4XX` / `5XX` | Configuração sugerida |
|---|---|---|---|
| só `default` | certo | — | — |
| só `4XX` + `5XX` | — | melhoria | — |
| `4XX` + `5XX` + `default`, mesmo valor | extra não útil (decisão do usuário) | melhoria | `4XX` + `5XX` |
| `4XX` + `5XX` + `default`, valores diferentes | certo | extra não útil (decisão do usuário) | `default` |
| `default` + um só range | certo (o `default` cobre o que falta) | o range: extra errado (faltou o par) | — |
| um só range, sem `default` | faltando | o range: errado | — |

Em qualquer caso, um `$ref` local para tipo não definido é errado (N.7).

**Determinístico, sem LLM e sem nome de tipo.** A tabela só compara os valores. O critério de 10/nov
("genérico × específico" decidido pela LLM com a spec e o RAG) foi **substituído** em 12/nov: escolher a
configuração é do usuário, não do banco nem do juiz, então não há o que a LLM decidir. Continua valendo que nenhum
nome de tipo entra em código ou prompt.

**Onde aplicar** (texto de 10/nov; a parte do banco ficou só como registro em 12/nov). No `openapi_analysis` é
fácil: o `default` oficial está ao lado, e a contagem trata o grupo da operação como uma unidade (isso também acaba com vereditos diferentes para valores iguais, como o GET `4XX`
"errado" e o `5XX` "melhor" na medição de 09/nov). No banco é difícil: as duas formas nascem em seções distantes
(163 e 188), e a evidência de "específico" está no texto de uma só delas. Desenho proposto (N.37, nada mudado no
código): o **Validator decide quando a segunda forma aparece** — o `find_duplicate` (N.24) passa a procurar também
resposta de erro já validada na mesma operação; o Validator recebe a regra antiga e o texto da seção dela
(`parsed_sections` fica no estado o run todo); descarta a nova (já existe) ou a antiga (novo: uma lista de
retiradas que o Builder filtra ao escrever o banco). Alternativa avaliada: uma passada global no Builder da última
seção, depois de completar os `$ref`; exige nó novo ou LLM no Builder. O `openapi_generator` não resolve isto: ele
escreve o que a regra diz (lá, PROBLEMS.md R3 e "Não são defeitos", cuja tabela está desatualizada).


### Nenhum nome nem resposta da 28.532 nas definições de regra (13/nov/2026) — DESFEITO em 17/nov

**Desfeito em 17/nov (decisão do usuário: voltar as 25 mudanças, sem alteração).** O run de 16/nov mostrou que
as notas não eram só registro: eram exemplos resolvidos de regras gerais, e três regressões batem exatamente com o
que saiu (04, N.38, N.39 e N.8/Resource):
- a chave do callback voltou a `{request.body#/notificationTarget}` — o mesmo defeito do N.9, consertado em 08/nov
  com a regra pelo papel do campo e "os nomes só no [Verified]" (03, N.9);
- o path da 162 saiu `/{URI-LDN-first-part}/{className}={id}` — a variável que a TS 32.158 4.4.2 põe no servidor;
- o `required` do Resource: o Extractor escreveu `[id]` e o Reflector o trocou por `[id, attributes]` pela tabela,
  sem a citação da TS 32.158 7.6, que nem era da 28.532: é a regra de projeto geral (decisão de 08/nov).
O argumento para tirar ("dá ao LLM a resposta") não se sustenta nessas notas: os valores vêm de normas gerais (TS
32.158, TS 28.622, referência OpenAPI) ou do próprio texto da spec (L5928), e servem de exemplo. Medir a
generalização é tarefa de um run de outra MnS/spec, não de tirar exemplos que funcionavam. As notas que
protegem a PerfMnS (path concreto do consumidor, callback só com operação que carrega o endereço) nem tinham sido
medidas. O `docs/RULE_CONVENTIONS_EVIDENCE.md` foi apagado: era cópia das notas, que voltaram ao prompt.
Os outros prompts com nomes da 28.532 em exemplos: rever com este critério (exemplo de regra geral fica), não
retirar.

Registro de 13/nov, como foi decidido então:

O `rule_type_definitions.py` (o bloco que todas as etapas leem) trazia, em cada convenção 3GPP, uma nota
"[Verified: …]" dizendo onde ela foi observada: tabelas, tipos e o conteúdo dos YAMLs da 28.532 — por exemplo
"PatchItem — YAML required [op, path]", "Scope has no required", "Resource — YAML required [id]". Num run da 28.532
isso dá ao LLM a resposta do YAML oficial (copiar a resposta, e a medição fica inflada); em outra spec, puxa para os
nomes e as formas da 28.532. E nem ajudou: com a nota no prompt, o `required` de `PatchItem` e `Scope` saiu errado (N.8).

**Decisão do usuário (13/nov): tem que mudar.** As 20 notas saíram do prompt, sem alteração, para
[`docs/RULE_CONVENTIONS_EVIDENCE.md`](RULE_CONVENTIONS_EVIDENCE.md), por tipo de regra — continuam servindo a nós para
reconferir uma convenção quando uma spec nova divergir. No texto das regras, os exemplos com nomes da 28.532 viraram
formas neutras, e a regra de projeto do `required` de um recurso deixou de citar a TS 32.158 7.6 (a Fase 1 a busca
no RAG da spec de regras de projeto, N.30). Os outros prompts (Extractor, pré-análise, Validator, Reflector,
ContractBuilder) ainda têm nomes da 28.532 em exemplos: a tratar caso a caso (04, N.32/N.33).


### A errata em todas as camadas (N.7, 12–13/nov/2026)

**O problema.** A errata existe para corrigir a spec e dar o que ela não dá, então a regra certa muitas vezes
**contraria o texto da seção ou não tem apoio nele**. Mas ela não chegava a todas as camadas, nem com a autoridade
certa:

| Onde | Antes de 13/nov | Efeito |
|---|---|---|
| Reader | errata e YAML legado misturados no `helper_context` | sem como dar à errata uma precedência própria |
| Prompts | "supporting documents… OVERRIDES the modelling conventions"; precedência "clause > auxiliary context"; o Extractor proibia virar regra o que estava só no "auxiliary context" | a errata ficava abaixo do texto e não podia acrescentar regra; no run de 09/nov o Reflector marcou o 204 do PATCH (vindo da errata) por não estar "verbatim" na seção (log L1736) |
| Pré-análise, Fase 1 | não recebia a errata | os tipos que só a errata localiza (`ErrorResponse{Default,Get,Patch}`, `SpecificProblem`) ficavam com origem "não dita" e `$ref` local (N.7) |
| Pré-análise, Fase 2 | recebia, mas a Q1 a proibia como fonte da spec | idem |
| Pré-análise, Fase 3 | não recebia | candidatas sem o que a errata acrescenta (provável N.31) |
| Checagem do `$ref` completado | não recebia | uma origem dada pela errata não contava |

Mesmo padrão já visto com o veredito da pré-análise (`section_analysis_by_id`): uma informação que só uma camada
vê é julgada de novo, pelo texto cru, pelas camadas seguintes.

**Decisões do usuário (13/nov).**
- `--aux` é a errata (sem flag nova); o YAML legado sai do `helper_context` para um campo próprio.
- Precedência, em todos os prompts: **errata > texto da spec > YAML legado > convenções**.
- Sem campo de proveniência na regra ("de qual entrada da errata veio"): não dar mais tarefa ao Extractor; só
  entra se o run mostrar Reflector/Validator tratando como erro um valor da errata.
- Sem chamada nova (uma chamada inicial que distribuísse cada entrada para o seu lugar foi avaliada e descartada:
  decidir seção e etapa de cada entrada é uma decisão nova que pode falhar sem aviso).
- O ContractBuilder fica de fora (só nomes de operações).

**O que mudou (13/nov).**
- `graph/state.py`: `helper_context` = só a errata; campo novo `legacy_yaml_context`. `nodes/reader.py` separa.
- `prompts/user_context.py` (novo): `ERRATA_BLOCK`, `LEGACY_YAML_BLOCK`, `USER_CONTEXT_BLOCK` — um texto só, em
  todas as chamadas: a precedência; "uma regra que segue a errata está certa e nunca é erro do Extractor; o que
  ela acrescenta tem que existir; onde ela cala, não decide nada".
- Planner, Fase 2, Extractor, Reflector (regra, seção), Validator (faltantes iniciais, regra, revisão final): o
  bloco comum, e os nós passam `legacy_yaml_context`. Nos prompts de faltantes: o que a errata acrescenta e não
  existe é faltante.
- Fase 1: recebe a errata; **CHECK 3b** ("a errata liga o tipo a uma spec → importado"). Fase 2, Q1: aceita a
  errata. O arquivo vem da busca que já existia (o anexo).
- Fase 3 e checagens do `$ref` completado: recebem a errata.
- Frases de precedência reescritas no Extractor, no Validator e no Reflector.
- Testes: `tests/unit/test_user_context.py` (5 novos); 56 testes de unidade passam.

**A medir** (run ProvMnS e PerfMnS com `--aux`): os `$ref` do N.7 e do `SpecificProblem` externos; as candidatas
da 202 com o `oneOf` (N.31); nenhuma regra que segue a errata corrigida ou marcada pelo Reflector/Validator.


### 17–18/nov/2026: o bloco de presença desfeito, a chave do callback, descartes e skips

Depois do run de 16/nov (04, "RUN DE 16/nov"), **decisão do usuário: consertar tudo e verificar em probe antes de
qualquer run completo**, perguntando antes de rodar.

**N.8 — desfeito.** O bloco "PRESENCE CONDITIONS" (fe4ed2c, 0bf7e16) consertou o Scope e quebrou MoiChange,
CorrelatedNotification e PatchItem.op: os mesmos 4-5 trechos com "absent" (de `value`, `nodeValue`, `scope`,
`scopeLevel`, `systemDN`) passavam em quase toda busca e entravam sob o cabeçalho de cada atributo. Antes de decidir,
um teste só de busca (Fase 1 real, busca real, sem Extractor) comparou o filtro por trecho com um filtro por frase
(palavra de ausência + o nome do atributo) em ProvMnS, FileDataReportingMnS, PerfMnS e na 28.622: o por trecho deixa
passar ~95% dos atributos; o por frase acerta pelo motivo certo só `scopeLevel`, `fileCompression` e
`anonymizationOfMdtData`, acerta por acaso na ProvMnS e erra na 28.622 ("When hysteresis is absent … thresholdValue").
Achar o nome na frase não diz de quem a frase fala. O usuário escolheu desfazer e aceitar o erro conhecido (Scope e
PatchItem), em vez de pôr o LLM a julgar cada frase (ganho medido: só o Scope).

**N.38b — grafia dos callbacks (errata).** A seção "Type and notification names" juntava renomeações de tipo
(`NotifyMOICreation` → `NotifyMoiCreation`) com nomes de notificação, sob "use the correct form, everywhere"; com a
errata na Fase 3 (13/nov), a 173 passou a escrever `callbacks.notifyMoiCreation`. A errata agora separa "Type names"
("the MOI → Moi change applies to them and to nothing else") de "Notification names" (mantêm MOI). Probe: 2/3 → 3/3.
A mudança que dizia "SpecificProblem: imported from TS 28.532" foi testada e descartada (a Fase 1 deixou de listar o tipo).

**N.38a — a chave do callback.** Não era regressão: o código de 09/nov (worktree em 7b0385d) também errava (1/3). A
frase que nomeia o campo ("notificationTarget … see notificationRecipientAddress defined in clause 4.3.22.2 in TS
28.622") está na tabela de variáveis da 12.1.1.3.2.4.2; a 173 nunca a recebe (os contextos stage 2/3 do Extractor
não a trazem; a busca direta, sim, em 1º). Discutido com o usuário se a informação devia ir direto ao Extractor ou
pela Fase 2: **pela Fase 2**, porque ela já decide a âncora do callback e entrega um valor decidido; o Extractor não
recebe texto solto para interpretar. Partes determinísticas no código (`utils/uri_placeholders.py`): o gatilho (um
`{X}` que é a URI inteira), a busca, o recorte da linha e a conferência do campo (escrito na linha, forma de
identificador, não o nome do placeholder). A Fase 2 só lê o campo (passo C2); o Extractor recebe "CALLBACK KEY
(decided in pre-analysis from <definição>)", e o veredito leva o mesmo ao Reflector e ao Validator. Sem LLM: 6 de 437
seções recebem o bloco; a FileDataReportingMnS fica `unresolved` (sua definição não nomeia o campo).

**N.40b — "já descartado".** O pulo comparava seção, tipo, nome e campo: a correção pedida no mesmo endereço (209,
`required [moiChanges]`) era pulada. Agora `discarded_key` = o `pending_key` inteiro (com objeto e valor).

**N.40a — o skip da Fase 3.** Voltava em prosa e nada o conferia; a 207 pulou `correlatedNotifications` porque a 206
o tinha em outro schema. Agora cada skip traz objeto e campo, e o código o mantém só se uma regra validada em outra
seção tem exatamente esse endereço (`confirm_skips`); o resto volta às candidatas.

**N.40c — respostas descartadas na 198.** O Reflector estendeu o skip de um callback (da 173) às respostas que a
198 define sob ele. O veredito agora diz que cada entrada do skip cobre só o objeto e o campo que nomeia.

**N.39 e Resource — causas confirmadas, sem código novo.** Ambos vinham do eadd5da (desfeito em 17/nov): a Fase 3 e
o Reflector só lêem as definições de regra, e nelas faltavam o exemplo servidor × path e a citação da TS 32.158 7.6.
Fica a fragilidade da mesma família do N.38a: a informação que decide está em outra cláusula (a tabela de variáveis
da URI) ou em outra spec (a TS 32.158, que só a Fase 2 recebe), e quem decide são os exemplos das definições.

Testes de unidade: 86 (61 + 25 novos: `test_uri_placeholders`, `test_discarded_key`, `test_confirm_skips`).

**Run completo ProvMnS de 18/nov** (decisão do usuário, com tudo consertado; 126 regras, US$ 2,30, 53 min; 04,
"RUN DE 18/nov"). Certos: os 5 callbacks (chave e grafia), o path, as 15 respostas da 198, Resource `[id]`, o
`oneOf`/`anyOf` com os 19 `$ref`, o SpecificProblem com o arquivo da FaultMnS, a 207 e a 209; N.7, N.32-N.36
continuam certos. Em relação a 09/nov: 9 itens antes errados agora certos, 2 piores — o `required` do MoiChange
ganhou `value` (a condição está em outra cláusula, a família do N.8: **aceito pelo usuário**, como o PatchItem) e
o GET 200 saiu duplicado (164 e 189).

**O skip refeito (N.40a, depois do run).** A duplicata vinha do `confirm_skips`: o LLM separa mal objeto e campo
(14 skips legítimos removidos) e, pior, o prompt mandava copiar o endereço da linha existente — a conferência só
provava que a linha existia, e o próprio caso do N.40a (copiar o endereço da NotifyMoiCreation) passaria. Um
remendo de prefixo resolveria só a primeira parte; o usuário pediu para investigar melhor. **Decisão: o código
decide o que já existe.** A Fase 3 escreve cada candidata com tipo, objeto, campo e media types (`CandidateRule`)
e não decide mais skip; `skip_by_address` marca uma candidata como já existente quando uma regra validada em outra
seção tem o mesmo tipo, objeto e campo e, se houver, os mesmos media types (request body sem media type, nunca).
Só o formato do banco e a forma `tipo/subtipo` de media type. Um endereço mal escrito não é reconhecido e cai nas
barreiras que já existiam (o Validator julga cópia com as 5 regras mais parecidas; o Builder tira cópia exata):
no pior caso uma duplicata, nunca uma regra perdida.
- Sem LLM, sobre os bancos finais de 09, 16 e 18/nov: só os 3 GET 200 da 189 seriam pulados; nenhuma regra certa.
- Probe (pré-análise + Extractor nas 39 seções, regras finais de 18/nov como "já validadas"): 193 candidatas, 91%
  com endereço igual a uma regra real, 63 marcadas como já existentes — todas certas, inclusive o GET 200 da 189;
  207 e 209 não marcadas. As 18 que não batem (campo de callback com a expressão ou o nome da notificação em vez de
  `post`) caem nas barreiras de antes. Uma descrição do campo copiada do Extractor reduziria isso: deixada de lado,
  para não mexer mais sem necessidade.
- Comparação das três versões do skip: o LLM decide (perdeu a 207 em 16/nov); `confirm_skips` (1 duplicata, não
  protege o N.40a); `skip_by_address` (0 perdidas, 0 duplicatas no probe). Falta um run completo com ela.
Testes de unidade: 90 (`test_confirm_skips` trocado por `test_skip_by_address`, 11 testes).


### `oneOf`/`anyOf` como regra: convenção do banco (N.31, 18/nov/2026)

**O problema.** No run de 16/nov a regra `components/schemas/Resource · oneOf` saiu com o valor em prosa ("The
generic Resource object is the local Resource schema; its alternatives are the NRM schemas…"), sem nenhum `$ref`, e
a regra do `anyOf` com os 19 NRMs não existiu. A errata diz **o quê** (Resource é `oneOf` [o objeto da 12.1.1.4.1a.1,
`anyOf` dos NRMs], com os 19 `$ref`), mas nenhuma definição de regra dizia **como** escrever isso.

**Onde está escrito.** Em nenhum lugar que decida a forma da regra:
- a referência OpenAPI 3.0.1 só diz que cada membro de `oneOf`/`anyOf` é um Schema Object, "inline or referenced"
  (`openapi_spec_3.0.1.md` L2269-2270): a forma do YAML é válida, mas a norma não fala de regras;
- a 28.532 não diz que o Resource é `oneOf`: só o YAML oficial (anexo) — por isso está na errata, em "Information
  the spec does not give";
- o formato do banco é nosso, e o instrumento que o mede (openapi_analysis) também.

**Decisão do usuário (18/nov): convencionar, igual ao que as outras specs e MnS têm.** Conferido nos 8 YAMLs de
`data/inputs/yamls`: 7 schemas têm `oneOf` no raiz, com quatro formas de membro — objeto inline, composição
aninhada, primitivo, `$ref`:

| YAML | Schema | Membros do `oneOf` |
|---|---|---|
| ProvMnS (Rel-17, 17.5, Rel-18) | Resource | objeto inline, `anyOf` aninhado |
| FaultMnS | ProbableCause | `anyOf` aninhado, integer |
| FaultMnS | SpecificProblem | string, integer |
| FaultMnS | ThresholdLevelInd | objeto inline, objeto inline |
| PerfMnS | PerfMetricValue | integer, `$ref` |

A convenção é a forma em que o openapi_analysis já extrai esses schemas (`rulesbank/extraction.py`: desce pelas
composições e endereça tudo pelo schema raiz; o valor de uma composição é a lista de membros; a comparação exige o
mesmo conjunto de `$ref`). Rodado o extrator dele nos 7 (código, sem LLM), por exemplo o Resource dá 8 regras:
`oneOf` = `[object, anyOf: [<19 $ref>]]`, `anyOf` = `[<19 $ref>]`, as 4 propriedades, `required [id]`,
`additionalProperties`.

**O que mudou (18/nov), `rule_type_definitions.py`, convenção de `schema_property`** — genérica, sem nome da 28.532
fora do [Verified]:
- `oneOf`/`anyOf` é UMA regra no schema raiz, valor = a lista dos membros em ordem, cada um pela sua forma: tipo
  nomeado → `$ref: '<ref>'` (com o arquivo, se externo); primitivo → o tipo; objeto inline → `object`; composição
  aninhada → `<palavra-chave>: [<membros>]`. `references` com todos os `$ref`, os aninhados inclusive. Nunca prosa.
- Uma composição aninhada como membro é TAMBÉM uma regra própria no raiz (`oneOf: [object, anyOf: [A, B]]` vem com
  `anyOf: [A, B]`).
- As propriedades, o `required` e o `additionalProperties` de um membro objeto inline são regras do raiz; o membro
  `object` é o objeto que essas regras descrevem (como no `allOf`, em que o 2º membro são as propriedades próprias).
- [Verified] com os 7 schemas acima, como o openapi_analysis os lê.

**Limite conhecido (do generator, não da medição).** Endereçando pelo raiz, as regras não dizem a qual membro
inline cada propriedade pertence. Com um objeto inline só (Resource) não há dúvida; com dois (FaultMnS
ThresholdLevelInd: `up` num, `down` no outro) o openapi_generator não consegue remontar os membros. E hoje o
generator (`patcher_prompts.py`, "SCHEMA COMPOSITION") só sabe pôr as propriedades próprias no 2º membro de um
`allOf`: falta ensiná-lo a pôr no membro `object` de um `oneOf` as propriedades/`required`/`additionalProperties`
do raiz, e a tratar a regra `anyOf` do raiz como o membro aninhado, não como palavra-chave solta. Pendência do
openapi_generator.

**A verificar:** probe da 202 (as duas regras com os 19 `$ref`; o resto do Resource sem mudança).


### Pastas de insumo e referências internas no prompt (15/dez/2026)

**O que motivou.** Ao padronizar as pastas de insumo do workspace (plano em `docs/PLANO.md`, item 1),
apareceu que o prompt citava a pasta dos YAMLs oficiais: 7 notas `[Verified: …]` diziam "in
data/inputs/yamls", contavam os nossos arquivos ("the eight TS 28.532 YAMLs", "the six") e o que
há neles ("the 46 `default` responses", "the 25 array properties"), e uma citava outro repo ("as
the openapi_analysis extraction reads them"). **Decisão do usuário:** o texto que vai ao modelo
não carrega o que só faz sentido para nós.

**O que foi feito, nesta ordem (um commit cada):**
1. `1ea2fcb` — as 7 notas dizem "the published TS 28.532 YAMLs"; sai o caminho, as contagens e o
   nome do repo. Fica o que verificam, os números de tabela e cláusula da spec e os valores dos
   exemplos. Levantado montando todos os prompts e as descrições dos schemas de saída (só o que vai
   ao LLM): fora essas notas, nenhum caminho, N.x, data de run, linha de log ou nome de `.py` no
   texto enviado (estão só em comentários e docstrings).
2. `2807d5b` — `data/inputs/3gpp/` → `data/inputs/specs/`, a markdown continuando em `md/`. Esta
   pasta é lida por código: `INPUTS_3GPP_DIR`/`INPUTS_3GPP_MD_DIR` viraram
   `INPUTS_SPECS_DIR`/`INPUTS_SPECS_MD_DIR`, `TSPEC_DATA_TEST_FILE` foi para o caminho novo, os 5
   scripts de `tests/investigation/` que escreviam o caminho à mão passaram a usar a constante, e
   o README e as docstrings acompanharam. Conferido sem LLM: o reader lê a i20 do caminho novo (437
   seções para o Planner, como antes) e o conversor acha os dois `.docx`.
3. `aa0a739` — `data/inputs/yamls/` → `data/inputs/official/<MnS>/` (uma subpasta por MnS, nomes de
   arquivo como estavam). Nenhum código lia a pasta; como `data/inputs/` não é versionada, a
   mudança está só no disco. O exemplo `--legacy-yaml` do README, que citava um arquivo que nunca
   existiu, agora aponta para `official/ProvMnS/rel17_TS28532_ProvMnS.yaml`.

**Fora daqui, a saber:** o `scripts/sync_data.py` do openapi_analysis copia os YAMLs oficiais de
`openapi_rulesbank/data/inputs/yamls` — o sync dele deixa de achá-los até ser ajustado (fora do
escopo: o usuário pediu só este repo).

**Ponto para o futuro:** renomear os 8 arquivos para `TS28532_<MnS>_v<versão>.yaml` (o padrão do
analysis), lendo a versão de `info.version`, não do nome.

**Caminhos antigos nos documentos.** O RASTREIO, o 03, o 01/02 e os logs de `docs/run_provmns_*`
citam `data/inputs/yamls` e `data/inputs/3gpp`: são registro do que foi feito na época e não foram
reescritos. No 04 (versão viva) só o ponteiro do cabeçalho para o YAML de referência foi atualizado.


### Títulos sem estilo: o padrão é o qdrant_3gpp_rag

O conserto do Reader de 07/nov (`_promote_plain_clause_headings`) foi feito sem olhar o `qdrant_3gpp_rag`,
que já tinha resolvido o mesmo problema em 01/nov (`spec_sections.py`, commit `b886257`), com a regra
medida em 920 arquivos do corpus. A regra de lá exclui a frase quebrada que começa com número (pontuação
final, maiúscula depois do número, tamanho) e exige que o número continue a numeração do título anterior. A
daqui não tem esses filtros. Nos 4 documentos de entrada as duas promovem as mesmas 7 linhas da i20, mas a
regra certa é a do qdrant. Ela vem para cá e depois vai para o `openapi_analysis` e o `openapi_generator`,
que hoje não leem título sem estilo (N.29).

**08/nov — o corte do documento passou a ser o do qdrant.** Ao comparar as duas lógicas, a diferença maior
estava no corte, não na regra de título: `parse_sections` cortava com `split('## ')`. Os 22 títulos de nível 1
não cortavam (o texto de "12 Management services -- Stage 3" ficava dentro da 11.6.2; o de "4 Overview" a "11"
dentro da 3.2), os níveis 3+ deixavam um `#` solto no fim da seção anterior e o título levava a âncora do
pandoc. O índice RAG da spec já usava o corte do qdrant, então um run tinha dois cortes do mesmo documento.
Agora `parse_sections` chama `split_sections(text, unstyled_titles=True)` do `qdrant_3gpp_rag` e a regra
própria saiu. Comparado antes e depois na i20 e na k00: nenhuma seção sumiu, entraram as 22 de nível 1, o resto
difere só no `#` e na âncora. Os `section_id` mudam (+14 na 12.1.1; a 184 vira 198). Mudança feita, a verificar na sonda e
revisar (não está dada como consertada). No generator, `parse_sections` passou a chamar o mesmo `split_sections` (na i20 ganha
os 7 títulos sem estilo, que lá nunca tinham sido lidos). No analysis o índice que roda já usava o corte do qdrant
(`chunk_spec_sections`); o corte próprio de `judge/spec_index.py` só é chamado pelos testes.

**08/nov — o limite dos arquivos auxiliares (N.28).** O Reader cortava cada `--aux` em 2.000 caracteres, fixo no
código, e a errata tem 4.081: metade sumia sem aviso. Agora o limite é `AUX_DOC_MAX_CHARS = 16000`
(`config/settings.py`, decisão do usuário), o Reader registra no log o tamanho de cada arquivo e o limite, e avisa
quando corta. O teste `tests/unit/test_aux_doc_limit.py` falha se a errata passar do limite. A verificar no log
da sonda e revisar.

**08/nov — o que entra à força na última tentativa (N.26).** Conferido no código: ao fim das 3 tentativas, a
correção não feita entrava à força (certo), o descarte decidido na última tentativa também entrava (errado: foi
assim que o DELETE 5XX e o NotifyEvent.allOf chegaram ao banco), e a regra faltante pedida e nunca criada sumia
sem registro (as Etapas 1 e 3 não rodavam na última tentativa e o Builder limpava a lista). Decisão do usuário:
incluir o que o Validator pediu e o Extractor não conseguiu consertar; descarte de verdade fica fora. Agora o
Builder não inclui descarte, usa a chave completa (`pending_key`, que separa os media types), e o banco ganha
`metadata.unresolved_missing`: na última tentativa a Etapa 1 roda só para confirmar o que ainda falta da lista
pedida antes (opção B, preferida à de guardar a lista sem conferência, que teria falsos positivos). Mudança feita, a
verificar na sonda e revisar.

**08/nov — descarte por duplicata só com cópia (N.24).** No run de 07/nov o 204 do callback notifyMOIChanges foi
descartado como duplicata de si mesmo, e nenhum código conferia a cópia alegada. O veredito agora traz
`duplicate_of` (o endereço da cópia), o código procura uma regra nesse endereço (a própria não conta), e sem cópia a
regra é julgada de novo com essa informação; se o Validator insistir sem cópia, a regra fica. Mudança feita, a verificar
na sonda e revisar.

**08/nov — corpo sem código: sucesso não, erro em `default` (D.1, N.25).** A regra do P9 ("corpo sem código nunca em
`default`") nasceu do `Resource` que a 148 pôs em `default` no run de 02/nov, aprovado pelo Reflector com a frase da
referência OpenAPI ("default: responses other than the ones declared"). A referência não separa sucesso de erro; a
spec separa: os códigos de sucesso estão na cláusula do método. Mas a regra ficou larga demais e tirou do corpo de
erro o único lugar certo: o Extractor inventou 4XX/5XX/400 (N.25). Conferido nas três fontes: referência (default =
o que os códigos não cobrem), spec (tabela IS com "error | ErrorResponseDefault" sem código; cláusula do método com
200/201 e "ErrorResponse | 4xx/5xx") e YAML oficial (`default: ErrorResponseDefault`; PATCH oneOf; sem 400). Decisão
do usuário: corpo de sucesso sem código não vira regra; corpo de erro sem código vira `default`; código citado só
como exemplo ("such as 400") não vira regra. Mudança no prompt, a verificar na sonda e revisar.

**08/nov — as specs de regras de projeto (N.30) e a conferência de N.9, N.27, N.8.** Conferido nas fontes: o ponteiro
da chave do callback aponta para uma propriedade do corpo (referência OpenAPI), o campo que carrega o endereço do
consumidor (ProvMnS `notificationRecipientAddress`, FileDataReporting `consumerReference`); a linha `n/a |
map(array(object))` é o `additionalProperties` do Resource (referência, YAML oficial e TS 32.158 7.7); e a TS 32.158
7.6 diz "only the id is required", o que fecha o `Resource.attributes` do N.8. Essa regra está no corpus, mas a
cláusula Type Resource não cita a 32.158 e o pipeline só busca em spec citada (N.30). O usuário recusou pô-la na
errata (é regra geral da 32.158, não falta da 28.532). Para o N.30 foram avaliadas três formas: busca automática
por código em todo título que define algo (54 buscas na ProvMnS, pergunta fixa — um primeiro código foi escrito sem
aprovação e revertido), só nas seções Type, e a escolhida (C): o Reader lê a cláusula 2 References e acha as specs
de regras de projeto pelo título (32.158 e 32.160 na 28.532); a Fase 1 da análise da seção recebe essa lista e
decide se consulta e com que pergunta, pelo mesmo canal das specs citadas. Nada aplicado ainda.

**08/nov — N.9, N.27 e N.8 nas definições.** `callback`: o ponteiro da chave é o campo do corpo da inscrição que
carrega o endereço do consumidor, nunca o nome do placeholder da URI. `schema_property`: linha sem nome com tipo
`map(T)` é o `additionalProperties` (valor T como o de uma propriedade); `required` só lista os atributos M com nome
que a spec não torna condicionais (na descrição ou em outro lugar), e uma regra de projeto no contexto que diga o que
é sempre obrigatório decide a lista. O N.30 (a Fase 1 consultar as specs de regras de projeto) fica para depois, à
parte, porque muda o prompt da Fase 1. Ponto aberto: o openapi_analysis conta o `additionalProperties` da raiz do
Resource como duas regras (ele e o `items`), o banco escreve uma. Mudança no prompt, a verificar na sonda e revisar.

**08/nov — o instrumento conta o mapa do Resource como uma regra (openapi_analysis, sem commit).** O problema estava
no instrumento: a exceção de 07/nov fazia o `items` do valor do `additionalProperties` do Resource virar a regra
`Resource · items`, que diz que o Resource é um array. Agora o valor de um `additionalProperties` da raiz é parte
dessa regra, como o de uma propriedade. Só a ProvMnS muda (107 -> 106 regras oficiais); 222 testes de lá passam.
A verificar e commitar lá antes de rodar as análises; medições de antes e de depois não se comparam no total.

**08/nov — N.30 aplicado como campo da Fase 1; a primeira checagem não pediu.** O Reader lê a cláusula 2 References e
passa as specs de regras de projeto (32.158, 32.160) à Fase 1, que ganhou o campo opcional `design_rule_queries`; o
Extractor só busca se o campo vier preenchido. Checagem só da Fase 1 em Type Resource, Type PatchItem e Enumeration
ScopeType: o campo veio vazio nas três. Pendente: reforçar o critério no prompt ou voltar à busca só nas seções Type.

**08/nov — o critério do N.30 reescrito.** O prompt não punha o campo na tarefa nem no pedido final, o critério era
abstrato e puxava para o vazio. Conferido nas specs de regras de projeto: a TS 32.160 6.1.10 diz que o qualificador M
não é presença no JSON e que só o "id" fica no required — para a representação de recurso/objeto gerenciado, não para
todo tipo (o PatchItem oficial tem required [op, path]). O critério ficou: preencher só quando a seção define a
representação de um recurso; deixar vazio nos demais casos, listados. A convenção do N.8 diz o mesmo. Segunda
checagem: a Type Resource pede a 32.158 (required e objetos contidos) e a 32.160; PatchItem, MoiChange e ScopeType
não pedem; a busca traz o "Only the id is required". A verificar na sonda e revisar.

**08/nov — busca do N.30 sem anexo, sem repetição, com pergunta nos termos da spec.** As buscas do campo novo passaram
a filtrar `annex: False` e a descartar trecho já trazido na seção; a instrução do `subject` pede um conceito, nos
termos da spec de regras de projeto. Na Type Resource, pelo fluxo real: a 32.160 agora traz a 6.1.10 em 1º lugar,
nenhum exemplo de anexo vem, e a Fase 2 escreveu "id (string, required)", o mapa como `additionalProperties` e "não
tornar objectClass, objectInstance, attributes required". PatchItem, MoiChange e ScopeType não pedem. Fica a ver o
volume de texto (~39 mil caracteres na Type Resource) e se o Extractor segue a guia (sonda).

**08/nov — D.2 e D.3 fechadas.** D.2: o `yang-data+json` do callback fica só na errata, agora com a explicação (cada
cláusula fala do produtor do seu solution set; juntar os dois foi escolha do autor do YAML). D.3: `style`/`explode`
estão na spec (tabela de query params do método), não são escolha do YAML; o formato da regra nunca os previa. A
definição `query_parameter` passou a pô-los no valor, depois do schema, só quando a spec escreve. Sonda pelo grafo
real (GET e DELETE, `data/outputs/diagnostic/query_style_provmns_20261108.log`): os 7 parâmetros saíram como a spec e
o oficial, e passaram no Validator. Falta conferir o generator.

**Conferido no YAML oficial (07/nov):** todos são erros da spec. O ProvMnS v18.2.0 só usa a
forma correta, e nenhuma das erradas aparece nele: `NotifyMoiAttributeValueChanges`,
`NotifyMoiCreation`, `NotifyMoiDeletion` e `NotifyEvent` (schema na L532 e `$ref` do callback na
L158), o enum `CmNotificationTypes` com `notifyMOIChanges` (L360-367) e os media types do PATCH só
na forma `3gpp-merge-patch+json` e `3gpp-json-patch+json`, ao lado de `merge-patch+json` e
`json-patch+json` (L292-309). O PerfMnS v18.1.0 usa `ErrorResponse`, sem hífen (L42).

Repare no `NotifyEvent`: nos outros casos, o título da cláusula tinha a grafia certa e a tabela
errava. Por isso a regra do Extractor diz que o nome vem do título ("A NAME IS TAKEN FROM ITS
DEFINING HEADING"). Neste caso é o contrário: o título erra e a tabela acerta.

### Formatação: títulos sem estilo de título

Sete títulos de cláusula estão no corpo do documento como texto comum, sem o estilo de título do
Word, e por isso o markdown não os marca com `#`: 11.1.1.4a.1 (L2350), 12.1.1.2.6 (L5519),
12.1.1.4.1a.10 (L7199) e 12.1.3.2.2, 12.1.3.2.3, 12.1.3.2.4, 12.1.3.2.6 (L8094-8436). Na k00, o
12.1.1.4.1a.10 tem estilo. O conteúdo de cada um caía na seção anterior; o do 12.1.1.4.1a.10 é a
definição de `NotifyEvent` (N.10). Consertado no Reader em 07/nov (`_promote_plain_clause_headings`),
sem medição. O RASTREIO do `openapi_analysis` registra o mesmo problema na busca do juiz (o título
do `notifyEvent` sem estilo, deixado para o `qdrant_3gpp_rag`).

**Decisão de 07/nov: a errata entra como entrada do usuário.** Os erros de redação acima vão num
documento auxiliar escrito pelo usuário, `data/inputs/auxiliary/user_errata_28532.md`, passado com
`--aux` (helper_context). Ele dá a forma errada, a correta e a instrução de usar a correta em
nomes, `$ref`, referências, enums, media types e texto. Assim nenhuma grafia de uma spec entra no
código, e fica registrado que a correção veio de fora da spec. O Reader corta cada auxiliar em
2.000 caracteres: o arquivo tem 1.452. A partir do próximo teste ele é a entrada do usuário; as
sondas de `tests/investigation` já o passam por padrão. O run completo da ProvMnS iniciado em 07/nov
antes desta decisão roda SEM a errata.

