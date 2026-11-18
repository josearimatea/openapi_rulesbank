# User errata for 3GPP TS 28.532 (written by the user, not part of the spec)

Drafting errors of the spec, checked against the official OpenAPI YAML published for
it. Where the spec writes a wrong form below, use the correct form, everywhere: schema
names, $ref targets, references, enum values, media types and rule text.

## Type names

| Spec writes (wrong) | Correct |
|---|---|
| NotifyAttributeValueChanges | NotifyMoiAttributeValueChanges |
| NotifyMOIAttributeValueChanges | NotifyMoiAttributeValueChanges |
| NotifyMOICreation | NotifyMoiCreation |
| NotifyMOIDeletion | NotifyMoiDeletion |
| NotifyMOIChanges | NotifyMoiChanges |
| NotifyMoiEvent (heading of clause 12.1.1.4.1a.10) | NotifyEvent |
| Error-Response | ErrorResponse |
| mOIChanges (SS parameter name, table 12.1.1.2.5-1) | moiChanges |

These are TYPE (schema) names only. The "MOI" -> "Moi" change applies to them and to
nothing else.

## Notification names

The notification names keep "MOI" in capitals: notifyMOICreation, notifyMOIDeletion,
notifyMOIAttributeValueChanges, notifyMOIChanges, notifyEvent. They name the callbacks
and are the notificationType values. Only these forms are wrong:

| Spec writes (wrong) | Correct |
|---|---|
| noitifyMOIChanges (enum CmNotificationTypes) | notifyMOIChanges |
| notifyAttributeValueChanges | notifyMOIAttributeValueChanges |
| notifyMOIAttributeValueChange (without the final "s") | notifyMOIAttributeValueChanges |

Clause 12.1.1.4.1a.10 defines the type NotifyEvent: its table says "Definition of type
NotifyEvent"; only its heading says NotifyMoiEvent.

## PATCH media types

The spec writes two media types twice. They are the same media types:

| Spec writes (wrong) | Correct |
|---|---|
| application/vnd.3gpp.merge-patch+json | application/3gpp-merge-patch+json |
| application/vnd.3gpp.json-patch+json | application/3gpp-json-patch+json |

The PATCH request body has four media types, one rule each: application/merge-patch+json,
application/3gpp-merge-patch+json, application/json-patch+json and
application/3gpp-json-patch+json.

## Contradiction in the spec

Table 12.1.1.1.8-1 (changeMOIs) maps modificationsIn to "query". Clause 12.1.1.1.4.2
(modificationList) and the PATCH method clause put the same data in the request body. It is
the PATCH request body, not a query parameter.

## Information the spec does not give

Stated only by the official OpenAPI document (annex A), not by the spec text. Use it as given.

Where types are defined:
- ErrorResponseDefault, ErrorResponsePatch, ErrorResponseGet: imported from TS 28.623, file
  TS28623_ComDefs.yaml.
- SpecificProblem: imported, file TS28532_FaultMnS.yaml.

GET 200 has three media types: application/json ($ref Resource),
application/vnd.3gpp.object-tree-hierarchical+json ($ref Resource) and
application/vnd.3gpp.object-tree-flat+json (array of $ref Resource).

PATCH responses (from TS 32.158 clauses 6.4.2 and 6.4.3, which the spec refers to):
- 200: application/json, $ref Resource.
- 204: no body.

The callback notifyMOIChanges request body has two media types, both with $ref
NotifyMoiChanges: application/json (RESTful solution set, clause 12.1.1.2.5) and
application/yang-data+json (YANG/NETCONF solution set, clause 12.1.3.2.5, which reuses the
RESTful mapping with this media type). The consumer's notification endpoint receives
notifications from producers of either solution set, so the request body accepts both. The
"and not application/json" of clause 12.1.3.2.5 applies to a NETCONF/YANG producer only.

Resource is oneOf [the object of clause 12.1.1.4.1a.1, anyOf of the NRM resource types].
The anyOf lists these $refs, all of them under #/components/schemas/:
- TS28623_GenericNrm.yaml: resources-genericNrm
- TS28541_NrNrm.yaml: resources-nrNrm
- TS28541_5GcNrm.yaml: resources-5gcNrm
- TS28541_SliceNrm.yaml: resources-sliceNrm
- TS28536_CoslaNrm.yaml: resources-coslaNrm
- TS28312_IntentNrm.yaml: resources-intentNrm
- TS28104_MdaNrm.yaml: resources-mdaNrm
- TS28105_AiMlNrm.yaml: resources-AiMlNrm
- TS28538_EdgeNrm.yaml: resources-edgeNrm
- TS28317_RanScNrm.yaml: resources-RanScNrm
- TS28623_FileManagementNrm.yaml: resources-fileMgmtNrm
- TS28623_ManagementDataCollectionNrm.yaml: resources-mgmtDataCollectionNrm
- TS28623_MnSRegistryNrm.yaml: resources-mnSRegistryNrm
- TS28623_PmControlNrm.yaml: resources-pmControlNrm
- TS28623_QoEMeasurementCollectionNrm.yaml: resources-qoEMeasuremetCollectionNrm
- TS28623_SubscriptionControlNrm.yaml: resources-subscriptionControlNrm
- TS28623_ThresholdMonitorNrm.yaml: resources-thresholdMonitorNrm
- TS28623_TraceControlNrm.yaml: resources-traceControlNrm
- TS28319_MsacNrm.yaml: resources-msacNrm
