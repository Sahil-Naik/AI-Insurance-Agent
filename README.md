# 🛡️ AI Insurance Claim Approval Agent

**An AI-assisted claim assessment workflow for vehicle and medical insurance, with evidence-backed recommendations and Human-in-the-Loop (HITL) review.**

![Python](https://img.shields.io/badge/Python-3.11+-blue?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi&logoColor=white)
![AWS](https://img.shields.io/badge/Cloud-AWS-orange?logo=amazonaws&logoColor=white)
![HITL](https://img.shields.io/badge/Decision-Human--in--the--Loop-purple)
![Status](https://img.shields.io/badge/Status-In%20Development-yellow)

> **Project status:** This repository describes a proposed architecture and development plan. A listed technology or capability should not be considered implemented until the relevant code, tests, and deployment configuration are present.

## 📌 Overview

Insurance claim assessment often requires staff to inspect policy terms, invoices, hospital bills, repair estimates, receipts, and other supporting documents. This can be repetitive and time-consuming, and inconsistent or manipulated documents can complicate review.

The **AI Insurance Claim Approval Agent** aims to assist this workflow by combining document intake, OCR and extraction, policy eligibility checks, document anomaly analysis, evidence-grounded summarization, and human review.

The system produces a structured assessment and a recommendation for an authorized reviewer. **The AI does not make the final claim approval or rejection decision.**

### Goals

- Reduce repetitive manual verification work.
- Extract useful fields from claim documents.
- Check policy conditions against authorized policy data.
- Flag potential tampering, duplicates, missing information, and inconsistencies.
- Generate explainable recommendations linked to supporting evidence.
- Preserve reviewer authority, traceability, and auditability.
- Deploy securely on AWS for production workloads.

## 🚨 Problem Statement

Insurance claim workflows can face:

- **Document manipulation:** Altered amounts, forged invoices, duplicate receipts, or inconsistent supporting records.
- **Manual review overhead:** Staff repeatedly inspect documents and compare information.
- **Inconsistent assessments:** Similar cases may be assessed differently.
- **Slow turnaround:** Missing documents and verification bottlenecks delay resolution.
- **Limited traceability:** Decisions can be difficult to reconstruct when evidence and reasoning are not captured systematically.

## 💡 Proposed Capabilities

| Capability | Description |
|---|---|
| Claim intake | Captures claim type, incident details, and claimant-provided information. |
| Document collection | Accepts documents, validates file types, and tracks completeness. |
| Policy verification | Checks policy status, coverage, dates, exclusions, and applicable limits using authorized sources. |
| OCR and extraction | Extracts text and structured fields from submitted documents. |
| Authenticity analysis | Flags potential tampering, duplicates, and cross-document inconsistencies. |
| Risk assessment | Combines verification results into explainable risk indicators. |
| Recommendation engine | Produces a recommendation with evidence and unresolved questions. |
| HITL dashboard | Allows authorized staff to inspect evidence and record the final decision. |
| Audit trail | Records processing events, model/ruleset versions, and reviewer actions. |

## 🏗️ System Architecture

```mermaid
flowchart TD
    A[Claimant] --> B[Web Portal / Claim Intake]
    B --> C[API Gateway or Application Load Balancer]
    C --> D[Backend API on ECS Fargate]
    D --> E[Claim Metadata in Amazon RDS PostgreSQL]
    D --> F[Private S3 Document Bucket]
    D --> G[Queue: Amazon SQS]
    G --> H[Worker Tasks: OCR and Document Analysis]
    H --> I[Policy Verification Service]
    H --> J[Authenticity and Consistency Checks]
    I --> K[Evidence Aggregation and Recommendation]
    J --> K
    K --> L[Reviewer Dashboard]
    L --> M{Authorized Human Decision}
    M -->|Approve| N[Approved Workflow]
    M -->|Reject| O[Rejected Workflow]
    M -->|More Information| P[Request Documents]
    M -->|Escalate| Q[Investigation Queue]
    D --> R[CloudWatch Logs and Metrics]
    D --> S[Audit Events]
    F --> T[AWS KMS Encryption]
    E --> T
```

This is a logical reference architecture, not a deployed infrastructure diagram. Exact AWS services may change based on workload, threat model, cost, and operational requirements.

## 🔄 Claim Workflow

1. **Claim submission:** The user selects Vehicle or Medical and submits claim details.
2. **Document validation:** The system checks file type, size, readability, and required-document completeness.
3. **Policy verification:** Authorized policy data is checked against the incident or treatment dates, coverage, exclusions, limits, and other relevant terms.
4. **Document extraction:** OCR and document-understanding components extract relevant fields.
5. **Anomaly analysis:** The system flags potential alterations, duplicate documents, and conflicting information.
6. **Evidence aggregation:** The pipeline collects source references, extracted fields, validation results, confidence indicators, and unresolved issues.
7. **Recommendation:** The system produces one of the following review recommendations:
   - `APPROVE` — evidence appears consistent, subject to reviewer verification.
   - `REJECT` — a material eligibility or coverage concern requires authorized consideration.
   - `ESCALATE` — conflicting evidence, uncertainty, or potential fraud warrants further investigation.
   - `REQUEST_INFORMATION` — required information or documents are missing.
8. **Human review:** An authorized reviewer makes the final decision, can request more information, and can override the recommendation with a recorded reason.
9. **Audit:** Relevant inputs, evidence references, model/ruleset versions, recommendation, and reviewer action are recorded.

Recommendations are advisory. A tampering indicator or risk score is not, by itself, proof of fraud.

## 🚗 Supported Claim Categories

### Vehicle Insurance

Potential documents include policy documents, vehicle registration certificate (RC), driving licence where applicable, FIR where applicable, repair estimates, garage invoices, damage photographs, surveyor reports, and claim forms.

Potential checks include policy validity, vehicle/policy consistency, coverage and exclusions, repair-cost consistency, duplicate invoices, and discrepancies between incident details and supporting records.

### Medical Insurance

Potential documents include health policy documents, hospital admission/discharge summaries, itemized medical bills, diagnostic reports, prescriptions, pharmacy receipts, pre-authorization documents where applicable, and claim forms.

Potential checks include policy validity, waiting periods and exclusions, hospitalization dates, consistency of billed amounts, duplicate receipts, and required-document completeness.

Medical information must be handled with strict confidentiality and access controls.

## 🧩 Core Modules

| Module | Responsibility |
|---|---|
| Claim Intake Service | Captures claim category, incident details, and metadata. |
| Document Collection Service | Handles uploads, file validation, and completeness tracking. |
| Policy Verification Service | Checks policy status and applicable coverage conditions. |
| OCR & Extraction Service | Converts documents into searchable text and structured fields. |
| Authenticity Analysis Service | Flags potential tampering, duplication, and inconsistencies. |
| Risk Assessment Service | Produces explainable risk indicators from defined signals. |
| Recommendation Engine | Creates an evidence-backed recommendation and identifies uncertainty. |
| Summarization Service | Produces a concise, evidence-grounded reviewer summary. |
| HITL Dashboard | Displays evidence and records authorized final decisions. |
| Audit Service | Maintains traceable processing and decision events. |
| Notification Service | Sends claim-status updates and requests for information. |

## 🛠️ Proposed Technology Stack

| Layer | Proposed Technologies |
|---|---|
| Frontend | React, Next.js, TypeScript |
| Backend API | Python, FastAPI |
| AI / ML | PyTorch, Hugging Face Transformers |
| OCR | PaddleOCR, Tesseract, or a validated managed OCR service |
| Computer Vision | OpenCV and evaluated image-forensics models |
| LLM Summarization | OpenAI API, Azure OpenAI, or an approved open-source model |
| Database | PostgreSQL on Amazon RDS; evaluate Amazon Aurora PostgreSQL if appropriate |
| Document Storage | Amazon S3 with Block Public Access and encryption |
| Async Processing | Amazon SQS with worker services on ECS Fargate |
| Compute | Amazon ECS with AWS Fargate; EKS only if Kubernetes capabilities are needed |
| API / Traffic | Amazon API Gateway or Application Load Balancer, based on API design |
| Identity | Amazon Cognito or an organization-approved OIDC identity provider |
| Secrets | AWS Secrets Manager or Systems Manager Parameter Store for appropriate configuration |
| Encryption Keys | AWS KMS |
| Monitoring | Amazon CloudWatch; AWS CloudTrail for account/API activity |
| Threat Protection | AWS WAF where applicable, plus security groups and network controls |
| Infrastructure as Code | AWS CDK, Terraform, or AWS CloudFormation |
| CI/CD | GitHub Actions with AWS OIDC federation or an approved AWS-native pipeline |
| Testing | Pytest, API integration tests, frontend tests, security tests |

Choose services based on requirements rather than adopting every service by default. Keep workloads in private subnets where appropriate, restrict egress, and avoid exposing databases or document buckets publicly.

## ☁️ AWS Production Architecture & Security

A reasonable starting point for a production deployment is:

- **Ingress:** Amazon CloudFront and AWS WAF for a public web frontend where appropriate; API Gateway or an Application Load Balancer for API traffic.
- **Application:** Amazon ECS on AWS Fargate for the API and asynchronous workers, deployed across multiple Availability Zones where availability requirements justify it.
- **Networking:** Amazon VPC, private subnets for application/data services, tightly scoped security groups, and controlled outbound access.
- **Documents:** Private Amazon S3 buckets, Block Public Access, server-side encryption with SSE-KMS where required, short-lived pre-signed URLs, and lifecycle/retention rules.
- **Database:** Amazon RDS for PostgreSQL in private subnets, encryption at rest, TLS in transit, automated backups, and tested restoration procedures.
- **Queueing:** Amazon SQS to decouple document processing from the API; configure retries, idempotent workers, and a dead-letter queue.
- **Identity and access:** IAM roles for workloads with least-privilege permissions; Amazon Cognito or an approved identity provider for application users; role-based authorization for reviewers.
- **Secrets:** AWS Secrets Manager for API keys and credentials, with rotation where supported.
- **Encryption:** AWS KMS key policies and permissions designed around the data-access model.
- **Observability:** Amazon CloudWatch logs, metrics, dashboards, and alarms; AWS CloudTrail for AWS API activity.
- **Infrastructure management:** Provision repeatable infrastructure with CDK, Terraform, or CloudFormation and review changes before deployment.
- **Deployment security:** Separate AWS accounts or environments for development, staging, and production where feasible; use CI/CD federation rather than long-lived AWS access keys.

### AWS Security Checklist

- [ ] S3 Block Public Access enabled; bucket policies deny unintended public access.
- [ ] Encryption in transit and at rest configured for stored documents, database data, backups, and logs as appropriate.
- [ ] IAM permissions limited to required resources and actions.
- [ ] No permanent AWS credentials committed to source control or stored in frontend code.
- [ ] Database and workers are not directly exposed to the public internet unless there is a documented need.
- [ ] File uploads are validated, size-limited, malware-scanned, and processed in a constrained environment.
- [ ] Pre-signed URLs are short-lived and limited to the intended object and operation.
- [ ] CloudWatch alarms cover processing failures, queue backlog, error rates, and relevant security signals.
- [ ] CloudTrail and appropriate audit logs are enabled, protected, and retained according to policy.
- [ ] Backups and recovery procedures are tested.
- [ ] Data retention and deletion behavior is documented and tested.
- [ ] AWS Well-Architected and security reviews are completed before production launch.

AWS services do not automatically make an application compliant or secure. Configuration, access policies, application design, monitoring, and operational processes remain essential.

## 🔐 Security, Privacy & Compliance

Insurance claims can include personal identifiers, financial data, and medical records.

- Enforce authentication, role-based access control, and least privilege.
- Minimize the personal data collected and shared with AI services.
- Encrypt sensitive data in transit and at rest.
- Avoid putting medical details, identity numbers, full documents, or secrets in application logs.
- Keep development/test data separate from production data.
- Establish documented retention, deletion, access, and incident-response procedures.
- Review the data handling, retention, and training terms of any external LLM or OCR provider.
- Treat uploaded documents and OCR text as untrusted input.
- Maintain audit trails with controlled access and tamper-evident storage where appropriate.
- Validate applicable IRDAI requirements and Indian data-protection obligations, including the DPDP Act, 2023 and relevant commencement notifications/rules, with qualified legal and compliance professionals.

This project is a technical prototype and does not itself establish regulatory compliance.

## 🧠 AI Design Principles

1. **Evidence-grounded output:** Every material finding should refer to extracted data, a policy source, or a document location where possible.
2. **Structured outputs:** Validate model responses against a schema; reject malformed or unsupported responses.
3. **Uncertainty-aware routing:** Low OCR confidence, missing policy data, conflicting evidence, and service failures should trigger review or a request for information.
4. **Human authority:** The model must not directly approve, reject, deny payment, or communicate a final adverse decision.
5. **No fraud-by-score:** A risk score is a triage signal, not proof of wrongdoing.
6. **Fairness evaluation:** Test for different error rates across relevant claim categories, document formats, and languages.
7. **Reproducibility:** Record model/ruleset versions, relevant configuration, evidence references, and reviewer overrides.
8. **Prompt-injection resistance:** Instructions found inside uploaded documents must never override system policy or authorize tools.
9. **Tool restrictions:** AI components should have only the narrowly scoped tools needed for their task.
10. **Guardrails:** See [`guardrails.md`](documents/guardrails.md) for the proposed safety and operational requirements.

## 📊 Evaluation Metrics

| Area | Suggested Metrics |
|---|---|
| Processing efficiency | Median and 95th-percentile processing time |
| OCR | Character/word error rate and field extraction accuracy |
| Authenticity analysis | Precision, recall, F1-score for labeled anomaly categories |
| Risk assessment | False-positive and false-negative rates; precision-recall performance |
| Policy verification | Accuracy of extracted policy fields and rule outcomes |
| Summary quality | Evidence coverage, unsupported-claim rate, and reviewer usefulness |
| Human review | Review time, override rate, escalation rate |
| Business outcomes | Turnaround time and manual effort per claim |
| Reliability | Error rate, queue backlog, retries, and service availability |
| Fairness | Error-rate comparisons across relevant document and claim groups |

Use labeled validation and test datasets. Measure production outcomes separately from offline model performance.

## 📂 Suggested Repository Structure

```text
AI-Insurance-Agent/
├── frontend/
│   ├── user-portal/
│   └── reviewer-dashboard/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── workflows/
│   │   ├── audit/
│   │   └── workers/
│   ├── tests/
│   └── requirements.txt
├── ml/
│   ├── ocr/
│   ├── document_classification/
│   ├── tampering_detection/
│   └── evaluation/
├── infra/
│   ├── terraform/             # or cdk/ or cloudformation/
│   └── README.md
├── docs/
│   ├── architecture.md
│   ├── api.md
│   └── security-and-privacy.md
├── sample_data/
│   └── README.md
├── scripts/
├── guardrails.md
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── LICENSE
└── README.md
```

This is a suggested structure; create only the directories required by the current implementation.

## 🚀 Getting Started

### Prerequisites

- Python 3.11 or a compatible supported version.
- Git.
- Node.js/npm if developing the frontend.
- Docker/Docker Compose if using local containers.
- PostgreSQL locally or an appropriately configured database.
- AWS account and configured AWS CLI only for AWS integration/deployment work.

### 1. Clone the repository

```bash
git clone https://github.com/<your-username>/AI-Insurance-Agent.git
cd AI-Insurance-Agent
```

Replace `<your-username>` with your GitHub username.

### 2. Create a Python environment

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux/macOS:

```bash
source .venv/bin/activate
```

### 3. Install backend dependencies

After `backend/requirements.txt` has been created:

```bash
pip install -r backend/requirements.txt
```

### 4. Configure local environment variables

Create `.env` from `.env.example`. Example keys:

```dotenv
APP_ENV=development
DATABASE_URL=postgresql://user:password@localhost:5432/insurance_agent
AWS_REGION=ap-south-1
S3_DOCUMENT_BUCKET=
SQS_DOCUMENT_QUEUE_URL=
LLM_PROVIDER=
LLM_API_KEY=
```

Use fake local values for development where possible. Do not commit `.env`, real credentials, personal data, or production secrets. In AWS production, prefer workload IAM roles and Secrets Manager rather than static AWS keys.

### 5. Run the API

Once the FastAPI application exists, run from the directory that contains the `app` package:

```bash
uvicorn app.main:app --reload
```

FastAPI's interactive documentation is typically available at `http://127.0.0.1:8000/docs`.

**Note:** These commands describe the intended setup. They will work only after the corresponding application code and dependencies have been implemented.

## 🧪 Testing Strategy

Test normal and edge cases, including:

- Complete claim with consistent documents.
- Expired or non-applicable policy.
- Missing, unreadable, or unsupported documents.
- Duplicate receipts or invoices.
- Altered amounts or inconsistent dates.
- Conflicting claimant, vehicle, or policy details.
- Low-confidence OCR.
- Unavailable policy service or LLM provider.
- Prompt injection embedded in a document.
- Unauthorized document access.
- Reviewer override with a recorded reason.
- Duplicate queue delivery and worker retries.

Use synthetic or appropriately authorized and de-identified data. Never commit real policyholder information, medical records, or confidential documents.

## 🗺️ Development Roadmap

### Phase 1 — Core Workflow
- [ ] Define claim, document, policy, and review data models.
- [ ] Implement claim intake and document upload.
- [ ] Set up database and secure object storage.
- [ ] Add claim status tracking.

### Phase 2 — Document Intelligence
- [ ] Integrate OCR and structured extraction.
- [ ] Add document completeness checks.
- [ ] Implement cross-document consistency validation.
- [ ] Evaluate multilingual OCR.

### Phase 3 — Policy and Risk Analysis
- [ ] Implement configurable policy rules.
- [ ] Add duplicate detection and image-anomaly checks.
- [ ] Create explainable risk indicators.
- [ ] Validate results against labeled cases.

### Phase 4 — Recommendations and HITL
- [ ] Implement schema-validated recommendations.
- [ ] Add evidence-grounded summarization.
- [ ] Build the reviewer dashboard and documented overrides.
- [ ] Add audit events and notifications.

### Phase 5 — AWS Production Readiness
- [ ] Provision infrastructure as code.
- [ ] Configure VPC, IAM, private data services, encryption, and secrets.
- [ ] Add SQS workers and a dead-letter queue.
- [ ] Add CloudWatch dashboards/alarms and CloudTrail.
- [ ] Test backups, restoration, incident response, and data deletion.
- [ ] Complete security, privacy, performance, and model evaluations.

## 🔮 Future Enhancements

- Authorized integration with insurer policy/claims systems.
- Multilingual OCR for additional Indian languages.
- Better document image-forensics models.
- Graph-based analysis of duplicate or related claims.
- Secure reviewer feedback and model monitoring.
- Evidence visualization with page and image-region references.
- Carefully evaluated agentic orchestration for verification tasks.

## 🤝 Contributing

Contributions and feedback are welcome.

1. Fork the repository.
2. Create a feature branch.
3. Implement the change and add tests.
4. Open a pull request describing the change and validation performed.

Do not include claimant data, secrets, or confidential insurance documents in issues, commits, or pull requests.

## ⚠️ Disclaimer

This project is intended for research, learning, and prototype development. AI recommendations are advisory. An anomaly score does not independently establish fraud, and policy verification depends on authorized, accurate source data. Production deployment requires appropriate legal and compliance review, security testing, model validation, privacy controls, and operational governance.

## 📄 License

Add a license file before distributing the project. Select a license that matches the reuse rights you intend to grant.

## 👨‍💻 Project

**Domain:** Artificial Intelligence · InsurTech · Document Intelligence · Human-in-the-Loop Systems · AWS
