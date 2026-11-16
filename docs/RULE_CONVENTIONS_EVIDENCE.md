# Where each 3GPP convention of the rule type definitions was verified

Moved out of `src/openapi_rulesbank/prompts/rule_type_definitions.py` on 13/nov/2026. In the prompt these
notes named TS 28.532 types and told the LLM what the official YAMLs contain (e.g. "PatchItem — YAML
required [op, path]"): on a TS 28.532 run that hands the model the answer and inflates the measurement,
and on another spec it biases toward TS 28.532 names. The conventions stay in the prompt, written
generically; the evidence stays here, for us, to re-check a convention when a new spec disagrees.

## path_operation

- **Convention:** A spec's resource URI is the API root followed by the resource. The API root is the part the spec defines as common to every resource of the API — a root variable, the API or service name, its version, and any other variable the spec defines by pointing at a common URI structure rather than at this resource. It goes under `servers` (url and variables); only the resource part, from its first "/", is the path key.
  **Verified:** TS 28.532 ProvMnS YAML — URI {MnSRoot}/ProvMnS/{MnSVersion}/{URI-LDN-first-part}/ {className}={id}: servers url '{MnSRoot}/ProvMnS/{MnSVersion}/ {URI-LDN-first-part}', path '/{className}={id}'.

- **Convention:** The path key is the resource the spec gives, never a name built from an operation or a notification; the operation is the HTTP method on it.
  **Verified:** TS 28.532 YAMLs — no path is named after an IS operation or notification.

- **Convention:** Who hosts a resource does not decide whether it is a path. A resource the spec places on the consumer side that has a CONCRETE path is a path of the API that describes that resource; what a subscription or registration supplies there is the server root, not the path.
  **Verified:** TS 28.532 PerfMnS — table 12.3.1.2.2.1-1 maps notifyThresholdCrossing to POST /notificationSink; its YAML has paths: /notificationSink and a server root "located in the consumer side".

- **Convention:** A URI that is ONLY a placeholder for the consumer's runtime address — a variable in braces with no resource part, whose value a request of this API carries (a subscription) — is not a path of this API. It is where a callback is delivered: write the callback (see callback), never a path_operation on it. A concrete path, even on the consumer side, stays a path (above).
  **Verified:** TS 28.532 notification-mapping tables 12.1.1.2.1-1 and 12.6.1.2.1-1 map notifications to POST {notificationTarget}; none of the eight TS 28.532 YAMLs in data/inputs/yamls has a path made of a placeholder alone, and none has '{notificationTarget}'.

## path_parameter

- **Convention:** A URI variable of the API root (see path_operation: defined as common to every resource of the API, often by pointing at a common URI structure specification) is a server variable, not a path parameter. Only a variable inside the resource part of the URI is a path_parameter.
  **Verified:** TS 28.532 ProvMnS YAML — MnSRoot, MnSVersion and URI-LDN-first-part, defined by pointing at TS 32.158, are server variables; className and id are path parameters.

- **Convention:** The variable of a URI that is only the consumer's runtime address (see path_operation) is not a path parameter: there is no path to hold it.
  **Verified:** no TS 28.532 YAML in data/inputs/yamls declares a path parameter notificationTarget.

## query_parameter

- **Convention:** The published YAMLs declare query parameters on the operation that accepts them, not on the path item.
  **Verified:** the six TS 28.532 YAMLs in data/inputs/yamls.

- **Convention:** When the spec writes the parameter's serialization (style, explode — e.g. under the data type in the method's query-parameter table), openapi_value carries it after the schema, exactly as written: "<schema>; style: <style>; explode: <true|false>". When the spec writes none for that parameter, write none: the reference's defaults apply, and they are never inferred or added.
  **Verified:** TS 28.532 table 12.1.1.3.2.1.3.2-1 writes "scope | Scope | style: form explode: true" and "attributes", "fields" | array(string) | style: form explode: false", and nothing for filter and dataNodeSelector; the ProvMnS YAML has exactly those, and none on the last two.

## request_body

- **Convention:** A clause naming only a data type is carried in application/json.
  **Verified:** request bodies of the TS 28.532 YAMLs.

- **Convention:** A body's schema is the data type the spec says the body carries, written as a $ref to that type (never an inline copy). The spec may say it in a different clause from the one that says a body exists: one clause states that an operation's or notification's parameters travel "in the request body", another — typically the clause of the HTTP method on the resource — names the data type of that body, sometimes one type per operation or notification it serves. Both describe the SAME body: one request_body, whose schema is that type.
  **Verified:** TS 28.532 — the notification clauses (PerfMnS 12.3.1.2.2.2; ProvMnS 12.1.1.2.2-2.5) map parameters to "request body" without naming the type; the POST clauses (12.3.1.2.3.2.1.3.1; 12.1.1.3.2.4.3.1) name it in a "Data structures supported by the POST Request Body" table; every requestBody of the TS 28.532 YAMLs has schema $ref to that type.

## response

- **Convention:** A clause can give a response BODY with no status code (an operation's mapping table: "<parameter> | response body | <name> | <Type>"). What that row makes depends on WHICH body it is: * the operation's RESULT (e.g. "attributeListOut | response body | n/a | Resource"): no response rule. Its status codes (200, 201 ...) are given by the clause of the resource's HTTP method, and the rule comes from there. Never put it under `default`. * the operation's ERROR body (the row of the "status" parameter whose SS parameter name is "error", or whose type is an error schema such as ErrorResponse...): ONE response rule with openapi_field `default` and that type as the value. When the row gives alternatives ("A, or B"), the value is oneOf of them. Never give it a status code the row does not write (4XX, 5XX, 400 ...): such a code is invented, and duplicates the 4xx/5xx responses the HTTP method clause gives (those stay as that clause writes them). `default` holds what the codes leave uncovered: in these specs, the error body.
  **Verified:** the 46 `default` responses of the eight TS 28.532 YAMLs in data/inputs/yamls are all error schemas; TS 28.532 table 12.1.1.1.2-2 gives "attributeListOut | response body | Resource" with no code, and the ProvMnS YAML carries that body in the PUT's 200 and 201, which 12.1.1.3.2.1.3.1 HTTP PUT gives; the same table gives "status | response body | error | ErrorResponseDefault" with no code, and the YAML carries it as the PUT's `default`; table 12.1.1.1.4.2-2 gives "ErrorResponseDefault, or ErrorResponsePatch", and the YAML's PATCH `default` is oneOf of the two.

- **Convention:** A status code named only as an EXAMPLE in prose ("an error response with an appropriate error response code such as \"400 Bad Request\"") declares no response: write no rule for it. The error body is the `default` above.
  **Verified:** TS 28.532 12.1.1.1.4.2 says "such as 400 Bad Request" for the PATCH; the ProvMnS YAML has no 400 response.

## schema_property

- **Convention:** An attribute whose type is a named type defined elsewhere is a $ref to that schema, never an inline copy.
  **Verified:** TS 28.532 YAMLs.

- **Convention:** A type built on a base type is allOf: [$ref to the base, its own properties]; the base's fields are not repeated.
  **Verified:** TS 28.532 PerfMnS YAML — NotifyThresholdCrossing is allOf NotificationHeader.

- **Convention:** A row with NO attribute name ("n/a" or empty) whose type is map(T) is the schema's additionalProperties: openapi_field "additionalProperties", openapi_value T written the way a property value is written (map(array(object)) -> "array of object"; a named T -> its $ref). Never "properties.n/a": "n/a" is no property name. The keys of the map are not fixed by the type (e.g. the class names of contained objects).
  **Verified:** TS 28.532 12.1.1.4.1a.1 gives "n/a | map(array(object)) | Name contained objects" and the ProvMnS YAML has Resource.additionalProperties {type: array, items: {type: object}}; TS 32.158 clause 7.7 keys a contained object by its class name and holds several instances in a JSON array; the OpenAPI reference writes a map as type object + additionalProperties.

- **Convention:** EXCEPT for the representation of a resource / managed object instance (its attributes are the object's own: "id", its class, an "attributes" object, its name-contained objects): there the support column is a requirement on the producer, not presence, and only the attributes a design rule says are always present are listed — a design rule in the section's context decides (TS 32.158 7.6, "Only the id is required to be always present"; TS 32.160 6.1.10, "some attributes like the id naming attribute shall be always present"). That rule applies to resource representations only, never to other data types.
  **Verified:** TS 28.532 PatchItem — "from: Present only for copy and move", and the value is absent for "remove" (12.1.1 stage 2, "shall be absent for remove operations") — YAML required [op, path]; MoiChange.value "Optional old value of the deleted resource" — YAML required [notificationId, op, path]; Scope.scopeLevel "shall be absent or ignored" with BASE_ONLY (Enumeration ScopeType) — YAML Scope has no required; Resource — YAML required [id], as TS 32.158 7.6.

## callback

- **Convention:** The delivery address reaches the provider in the request of one of THIS API's operations — usually a subscription: an object the consumer creates through the API's create operation, or a dedicated subscribe operation. The callback hangs off that operation. A service with no operation of its own that carries the address has no callbacks: what it describes for delivery are the receiver's paths.
  **Verified:** TS 28.532 — ProvMnS (address in the subscription created by PUT) and FileDataReporting (POST /subscriptions) YAMLs have callbacks; PerfMnS and Heartbeat, whose operation-mapping clauses are empty, have none.

- **Convention:** Where a spec maps a notification to an HTTP method and a URI, the consumer's runtime address is written as a URI placeholder (a variable in braces standing for the address), while a resource of an API is written as a concrete path. The placeholder is a clue for the test above, not a test of its own.
  **Verified:** TS 28.532 notification-mapping tables 12.1.1.2.1-1 and 12.6.1.2.1-1 ({notificationTarget} -> callbacks in the ProvMnS and FileDataReporting YAMLs); 12.3.1.2.2.1-1 and 12.4.1.2.1-1 (/notificationSink -> no callbacks in the PerfMnS and HeartbeatNtf YAMLs).

- **Convention:** The published YAMLs write the key as '{request.body#/<field>}', without the '$' of the reference's examples ('{$request.body#/id}').
  **Verified:** no '$request' in data/inputs/yamls.

- **Convention:** The <field> of the key is a property of the request body (the reference's body-reference is a JSON Pointer into the body): the field of the subscription request that carries the consumer's address. It is the field the spec names for the address placeholder ("<placeholder>: ... see <field> defined in ..."), or the field the subscription defines as the consumer's address. Never the name of the URI placeholder itself: a placeholder is not a field of any body.
  **Verified:** TS 28.532 12.1.1.3.2.4 defines {notificationTarget} as "see notificationRecipientAddress defined in clause 4.3.22.2 in TS 28.622" and the ProvMnS YAML keys its callbacks '{request.body#/notificationRecipientAddress}'; 12.6.1.3.2.4 says "contained in the notification subscription", the subscribe operation defines consumerReference as "Reference (address) of the MnS consumer", and the FileDataReporting and FaultMnS YAMLs key theirs '{request.body#/consumerReference}'.
