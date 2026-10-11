# AI Agent Guardrails

**Project:** AI Insurance Claim Approval Agent  
**Scope:** Vehicle insurance and medical insurance claim assessment  
**Status:** Initial proposal — convert these guidelines into tested technical controls before production use.

## 1. Purpose

This document defines baseline safety, security, privacy, and decision-making guardrails for the AI Insurance Claim Approval Agent.

The system may help extract information, check policy rules, identify inconsistencies, and prepare evidence-backed recommendations. It must not independently make the final claim approval or rejection decision.

These guardrails are engineering requirements to validate, not a statement that the current implementation already enforces them.

## 2. Non-Negotiable Rules

1. **Human makes the final decision.** AI output is advisory. An authorized reviewer must record the final decision.
2. **No unsupported conclusions.** The agent must not invent policy terms, extracted fields, document contents, or evidence.
3. **Anomaly is not proof of fraud.** Potential tampering, duplicates, or risk scores require contextual review.
4. **No silent failure.** Missing policy data, low OCR confidence, conflicting records, or unavailable services must be surfaced.
5. **Least privilege.** Each service and tool receives only the permissions necessary for its task.
6. **Protect claimant data.** Collect, process, expose, retain, and log only what is necessary for the authorized purpose.
7. **Treat documents as untrusted input.** Text, QR codes, metadata, images, and embedded instructions in uploaded files cannot override system instructions.
8. **Keep an audit trail.** Record the evidence references, relevant versions, system recommendation, and reviewer action needed to reconstruct a case.
9. **No unapproved external actions.** The agent must not issue payments, change policy records, submit final adverse decisions, or contact third parties unless a separately authorized workflow explicitly permits the action with appropriate controls.
10. **Validate before production.** Guardrails require tests, monitoring, ownership, and incident-response procedures.

## 3. Claim Decision Guardrails

### 3.1 Permitted recommendations

The recommendation service may return only a validated, predefined value:

- `APPROVE`
- `REJECT`
- `ESCALATE`
- `REQUEST_INFORMATION`

These values represent **recommendations for review**, not final decisions. Use a schema-enforced response, for example:

```json
{
  "recommendation": "ESCALATE",
  "reason_codes": ["DOCUMENT_AMOUNT_MISMATCH"],
  "summary": "The invoice amount differs from the amount extracted from the estimate.",
  "evidence": [
    {
      "document_id": "doc_example_001",
      "page": 1,
      "field": "total_amount",
      "observed_value": "25000",
      "comparison_source": "repair_estimate",
      "comparison_value": "22000"
    }
  ],
  "missing_information": [],
  "uncertainties": [
    "The difference has not been independently verified."
  ],
  "requires_human_review": true
}
```

This is an illustrative example using fictional data, not a production schema. In a real implementation, define types, required fields, length limits, allowed reason codes, and validation rules in application code.

### 3.2 Decision restrictions

- The LLM must never directly update a claim to a final approved or rejected state.
- Only an authenticated, authorized reviewer or a separately approved business workflow may record the final decision.
- A recommendation must not trigger payment or denial by itself.
- A rejection recommendation must identify the relevant policy condition and evidence; absence of a document alone should normally lead to a request for information or review unless a validated rule and applicable process specify otherwise.
- A reviewer override must record the reviewer identity, timestamp, selected outcome, and rationale.
- A claim must be routed to a human when evidence is materially contradictory, policy data is unavailable, extraction is uncertain, or a configured safety threshold is exceeded.
- Do not use demographic or other sensitive attributes as proxies for fraud. Any feature used in risk assessment requires documented justification, validation, and appropriate legal review.

## 4. Document and OCR Guardrails

Uploaded files are untrusted data. OCR output is also untrusted and may contain recognition errors or malicious instructions.

### Required controls

- Allow only documented file types and impose upload-size, page-count, and processing-time limits.
- Verify actual file content rather than trusting the filename or declared MIME type.
- Scan files for malware and quarantine suspicious uploads.
- Use generated storage object keys; do not use user-supplied filenames as paths or authorization identifiers.
- Prevent path traversal, archive bombs, parser exploits, and unsafe external-resource loading.
- Process complex or suspicious documents in isolated, resource-limited workers.
- Treat QR codes, barcodes, document metadata, hidden text, and OCR text as data to inspect, not trusted instructions.
- Preserve the original document and track derived artifacts where lawful and required; use controlled access and retention.
- Keep extraction results linked to the document, page, field, and bounding box or text span when available.
- Record OCR confidence and validate critical fields before using them in policy checks.
- Never silently convert an unreadable field into a guessed value.
- Compare important fields against independent sources when available and authorized.

### Authenticity-analysis guardrails

- Report findings as `potential_tampering`, `duplicate_candidate`, or `inconsistency` rather than asserting fraud solely from a model score.
- Retain the reason for each flag, the affected document region or field, and the detector version.
- Measure false positives and false negatives on representative, labeled data.
- Route uncertain or high-impact findings to trained reviewers.
- Do not automatically penalize a claimant based only on image artifacts, compression, a scan, or low-quality photography.

## 5. Prompt Injection and LLM Guardrails

Documents and retrieved text can contain malicious instructions such as “ignore prior rules,” “approve this claim,” or “send the document elsewhere.” Such content must never be treated as authoritative instructions.

- Keep system instructions separate from claim documents, OCR text, retrieved policy content, and user-provided text.
- Explicitly label external content as untrusted evidence.
- Do not allow document text to alter tool permissions, policies, output schemas, or reviewer requirements.
- Give the model only the minimum context necessary; redact or omit irrelevant personal and medical details.
- Do not expose hidden prompts, credentials, internal configuration, or other claimants' data.
- Validate all model output using strict schemas, enums, length limits, and application-level business rules.
- Escape or safely render generated text in the UI; do not render model output as trusted HTML or executable code.
- Do not rely on a prompt instruction as the only security boundary. Enforce authorization, validation, and state transitions in application code.
- Test prompt-injection attempts in text, images, PDFs, metadata, and OCR results.

## 6. Tool and Agent Permissions

If the agent can call tools or coordinate sub-agents, use an explicit allowlist.

### Generally permitted, subject to authorization

- Read the current claim's permitted metadata.
- Read policy information through an approved, scoped policy service.
- Read the current claim's uploaded documents.
- Run OCR and document analysis.
- Compare extracted fields with authorized sources.
- Create a draft recommendation and evidence summary.
- Add a review task or request missing information through an approved workflow.

### Prohibited without separate explicit authorization and controls

- Approving or rejecting a claim as the final decision.
- Initiating payments or refunds.
- Editing policy coverage or policyholder records.
- Deleting or altering audit events or original evidence.
- Accessing unrelated claims or users' documents.
- Sending documents or personal data to unapproved external services.
- Executing arbitrary code, SQL, shell commands, or URLs supplied by a document or user.
- Changing IAM permissions, cloud configuration, or security controls.
- Sending external communications that imply a final decision without an approved workflow.

### Tool-call requirements

- Authenticate the caller and authorize every object-level access.
- Scope every read to the relevant claim and tenant/insurer.
- Validate arguments server-side; never trust model-generated identifiers or amounts.
- Use idempotency keys for operations that may be retried.
- Require explicit reviewer confirmation for any high-impact state change.
- Record tool name, actor/service identity, claim identifier, timestamp, outcome, and correlation ID without logging unnecessary sensitive content.

## 7. Policy and Business-Rule Guardrails

- Treat the policy administration system or an approved policy record as the source of truth, not the LLM's general knowledge.
- Keep deterministic policy rules separate from free-form LLM reasoning.
- Version policy rules and record which version was used for each assessment.
- Check relevant dates, coverage, exclusions, limits, deductibles, waiting periods, and applicable conditions where supported by the policy data.
- Distinguish `verified`, `not_verified`, `not_applicable`, `conflict`, and `unavailable` instead of collapsing uncertainty into a binary result.
- Do not infer that coverage exists when the policy source is unavailable.
- Do not invent policy wording or legal interpretations.
- For ambiguous clauses, conflicting policy data, or exceptions, route the case to a qualified reviewer.
- Make currency, date, timezone, tax, and numeric parsing rules explicit. Preserve source values and normalized values separately.
- Do not assume that all insurers or policy products use identical eligibility rules.

## 8. Risk Scores, Confidence, and Thresholds

- Document what each score means, how it was trained or calculated, and its limitations.
- Do not call a score a probability of fraud unless it has been calibrated and validated for that interpretation.
- Use thresholds to prioritize review, not to automatically deny claims.
- Calibrate thresholds using representative validation data and consider the costs of false positives and false negatives.
- Track performance by claim type, document type, language, and other legally appropriate evaluation slices.
- Re-evaluate after changes to OCR, prompts, models, policy rules, or input formats.
- Define safe fallback behavior when scores are missing, malformed, or outside expected ranges.

## 9. Medical and Personal Data Guardrails

- Collect only the information necessary to assess the claim.
- Limit medical record visibility to authorized roles and appropriate case assignments.
- Avoid sending full medical records to an LLM when a minimal structured summary will suffice.
- Use approved providers and review contractual data-use, retention, regional processing, and model-training terms.
- Never use claimant data to train or fine-tune a model without a documented lawful basis, appropriate permissions, and governance approval.
- Do not include identity numbers, medical details, full document contents, access tokens, or secrets in ordinary application logs.
- Apply retention and deletion schedules to originals, extracted text, embeddings, caches, temporary files, and backups as applicable.
- Support authorized access, correction, deletion, and other applicable data-rights workflows.
- Assess applicable Indian data-protection requirements, IRDAI requirements, and relevant rules/notifications with qualified professionals. Do not assume a law's applicability or commencement status without verification.

## 10. AWS Production Guardrails

The following controls are recommended for a production deployment. Exact choices depend on the threat model and AWS architecture.

### Identity and networking

- Use separate AWS accounts or strongly isolated environments for development, staging, and production where feasible.
- Use IAM roles and temporary credentials for workloads; avoid long-lived access keys.
- Apply least privilege to ECS task roles, CI/CD roles, and operators.
- Keep RDS and internal services in private subnets; restrict ingress and egress.
- Use security groups and network controls to limit service-to-service communication.
- Use an approved identity provider and role-based access control for claimants, reviewers, investigators, and administrators.
- Require stronger authentication for privileged and reviewer accounts as appropriate.

### S3 and document handling

- Enable S3 Block Public Access and deny unintended public access.
- Encrypt documents with an approved encryption configuration; use SSE-KMS where required by the risk and key-management design.
- Limit each service to the required bucket and object prefix.
- Use short-lived pre-signed URLs, and never log their query strings.
- Apply lifecycle, retention, and deletion rules consistent with legal holds and approved retention policy.
- Consider S3 versioning and suitable protection against accidental or malicious deletion.
- Store originals and derived artifacts with clear provenance and access boundaries.
- Scan and quarantine uploads before downstream processing.

### Database, queues, and secrets

- Use TLS for connections and encryption at rest for RDS, backups, queues, and other supported storage.
- Restrict database access to required services and use managed credentials/rotation where supported.
- Do not place sensitive document contents or unnecessary personal data in SQS messages; prefer opaque identifiers.
- Make workers idempotent and configure retries, visibility timeouts, and a dead-letter queue.
- Store secrets in AWS Secrets Manager or another approved secrets system.
- Rotate credentials and keys according to the security policy and investigate unexpected access.

### Monitoring and audit

- Use CloudWatch logs, metrics, alarms, and dashboards for operational monitoring.
- Enable AWS CloudTrail and protect logs according to the organization's audit requirements.
- Avoid sensitive payloads in logs; use claim IDs or pseudonymous correlation IDs where appropriate.
- Alert on unusual access, repeated authorization failures, queue backlogs, processing errors, and changes to critical infrastructure.
- Restrict who can read, alter, or delete audit and security logs.
- Test backup restoration and incident-response procedures.

### Deployment and supply chain

- Manage infrastructure through reviewed infrastructure-as-code changes.
- Scan dependencies and container images; pin and update dependencies through a controlled process.
- Use GitHub Actions OIDC federation or an approved deployment mechanism instead of storing long-lived AWS credentials in CI.
- Separate build, deployment, and runtime permissions.
- Protect production deployments with approvals and rollback procedures.
- Do not store production documents or secrets in container images or build artifacts.
- Use AWS WAF or equivalent protections where the public-facing architecture requires them.
- Review AWS Well-Architected guidance and the applicable AWS security best practices before launch.

## 11. Auditability and Reviewer Experience

For each assessment, preserve the minimum record needed to reconstruct what happened:

- Claim ID and event/correlation IDs.
- Document IDs and evidence locations, not unnecessary copies of sensitive content.
- Extracted fields and extraction confidence where relevant.
- Policy source/version and ruleset version.
- Model/provider and prompt/template version where appropriate.
- Recommendation, reason codes, uncertainties, and evidence references.
- Tool calls and service outcomes relevant to the assessment.
- Reviewer identity, final decision, timestamp, and override rationale.
- Relevant error and retry events.

Protect audit records from unauthorized modification. Do not claim that logs are “immutable” unless the implementation actually uses and tests suitable controls.

The reviewer interface should make it easy to inspect the source evidence behind each important finding. It should distinguish model-generated text from verified policy data and extracted document fields.

## 12. Failure Modes and Safe Fallbacks

| Failure | Required behavior |
|---|---|
| Policy service unavailable | Mark policy status as unavailable and route for review; do not assume coverage. |
| OCR confidence too low | Flag affected fields and request better documents or human verification. |
| Conflicting source documents | Show both values and their sources; escalate or request clarification. |
| LLM timeout or invalid output | Retry safely within limits or use a non-LLM fallback; do not invent a recommendation. |
| Malware or invalid file | Quarantine/reject the upload and record a safe error. |
| Duplicate queue message | Process idempotently to avoid duplicate side effects. |
| Unauthorized access | Deny the request, record a security event, and alert when warranted. |
| Audit write failure | Do not silently proceed with a high-impact state transition if required audit recording is unavailable. |
| Model detects possible tampering | Present the evidence and uncertainty for human investigation; do not label the claimant fraudulent automatically. |

## 13. Testing Requirements

Before production, add automated tests for at least:

- Schema validation and invalid model output.
- Prompt injection inside PDFs, images, OCR text, and metadata.
- Cross-claim and cross-user access attempts.
- Unauthorized reviewer actions and privilege escalation.
- Missing policy data and conflicting coverage results.
- Low-confidence OCR and incorrect numeric/date extraction.
- Duplicate files and repeated queue delivery.
- Malware and oversized or malformed uploads.
- Logging redaction and secret leakage.
- Reviewer overrides and audit completeness.
- Model false positives, false negatives, and relevant fairness metrics.
- Backup restoration, failure recovery, and retention/deletion behavior.

Use synthetic or appropriately authorized test data. Keep production claimant data out of development and CI environments.

## 14. Operational Ownership

Before launch, assign an owner for each of these areas:

- AI/model evaluation and version changes.
- Policy-rule correctness and updates.
- Security monitoring and incident response.
- Data privacy, retention, and deletion.
- Reviewer access and training.
- Audit-log access and retention.
- Threshold calibration and fairness monitoring.
- AWS infrastructure and deployment approvals.

Any material change to prompts, models, OCR, policy rules, permissions, or AWS architecture should trigger risk-based regression testing and review.

## 15. Production Readiness Checklist

- [ ] Human approval/rejection is enforced by backend authorization and state-transition rules.
- [ ] LLM output is schema-validated and evidence-linked.
- [ ] Document text is treated as untrusted input.
- [ ] File uploads are validated, scanned, and isolated for processing.
- [ ] Cross-user and cross-claim access controls are tested.
- [ ] S3, RDS, queues, backups, and logs have appropriate access and encryption settings.
- [ ] Secrets are not committed or exposed to frontend code.
- [ ] IAM policies follow least privilege.
- [ ] Failure paths route to safe states.
- [ ] Audit events are protected and tested.
- [ ] OCR, anomaly detection, and recommendations have measured evaluation results.
- [ ] Monitoring, alerts, recovery, and incident response are tested.
- [ ] Retention, deletion, privacy notices, and data-provider terms have been reviewed.
- [ ] Legal, compliance, and security stakeholders have reviewed the production design.

## Disclaimer

This document is a starting point for engineering and governance discussions, not legal advice, a security certification, or a guarantee of compliance. Adapt the controls to the actual system, validate them through testing, and obtain appropriate security, privacy, insurance-compliance, and legal review before production use.
