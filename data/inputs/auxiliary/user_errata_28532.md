# User errata for 3GPP TS 28.532 (written by the user, not part of the spec)

Drafting errors of the spec, checked against the official OpenAPI YAML published for
it. Where the spec writes a wrong form below, use the correct form, everywhere: schema
names, $ref targets, references, enum values, media types and rule text.

## Type and notification names

| Spec writes (wrong) | Correct |
|---|---|
| NotifyAttributeValueChanges | NotifyMoiAttributeValueChanges |
| NotifyMOIAttributeValueChanges | NotifyMoiAttributeValueChanges |
| NotifyMOICreation | NotifyMoiCreation |
| NotifyMOIDeletion | NotifyMoiDeletion |
| NotifyMOIChanges | NotifyMoiChanges |
| NotifyMoiEvent (heading of clause 12.1.1.4.1a.10) | NotifyEvent |
| noitifyMOIChanges (enum CmNotificationTypes) | notifyMOIChanges |
| Error-Response | ErrorResponse |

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
