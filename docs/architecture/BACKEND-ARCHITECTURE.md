# NEXORA SARAFI — Backend Architecture
**Status:** Draft 1.0  
**Date:** 2026-12-06  
**Backend baseline:** Python 3.14, Django 5.2.20, Django REST Framework  
**Primary database path:** SQLite for local development; PostgreSQL for production

## 1. Product constraints

NEXORA SARAFI is a web-based exchange-management platform intended for licensed exchange businesses in Afghanistan. It is designed for:
- Dari, Pashto, and English interfaces.
- Offline-first operation with controlled synchronization.
- Hybrid data deployment: a shared local server for an exchange, or a dedicated local server per branch; optional central/cloud services.
- Multiple organizations, branches, users, roles, currencies, cashboxes, customers, transactions, and remittances.
- AI assistance with human approval for consequential financial actions.

The software is a management tool; it must not be designed to act as an unlicensed exchange or money-transfer provider. Applicable Afghan legal, DAB, AML/CTF, privacy, and record-retention requirements must be validated with qualified local counsel and the relevant authorities before production use.

## 2. Existing repository baseline

The repository currently contains Django configuration and these app packages under `backend/apps/`:
`accounting`, `accounts`, `agents`, `ai_assistant`, `audit`, `branches`, `cash_management`, `currencies`, `customers`, `notifications`, `organizations`, `remittances`, `reports`, and `transactions`.

At the time of this draft, these app packages contain only empty `__init__.py` files. The Django settings include DRF and CORS but do not yet register the project apps. The health response is currently implemented directly in `config/urls.py`; `config/health.py` is empty. These are known baseline facts, not completed features.

## 3. Proposed Django app boundaries

| App | Responsibility |
|---|---|
| `organizations` | Exchange/legal entity, tenant identity, organization-wide settings |
| `branches` | Branches, branch status, branch-local configuration and server assignment |
| `accounts` | Custom user model, authentication profile, roles, permissions, memberships |
| `audit` | Append-only security and business audit events |
| `currencies` | Currency definitions, precision rules, rate quotes and rate history |
| `customers` | Customer profiles, identity/KYC records, risk flags and consent metadata |
| `agents` | External agents/counterparties and settlement relationships |
| `cash_management` | Cashboxes, cash counts, custody and cash movements |
| `transactions` | Exchange transactions and their lifecycle; no destructive edits after posting |
| `accounting` | Chart of accounts, journal entries, debit/credit lines, balances and reversals |
| `remittances` | Remittance orders, payout/collection lifecycle and reconciliation |
| `notifications` | In-app and outbound notification records |
| `reports` | Read-oriented operational, financial and compliance reports |
| `ai_assistant` | Explanations, anomaly hints and decision support; never autonomous posting |

Cross-cutting infrastructure should live in clearly named packages such as `config`, `common`, and `sync`, rather than being duplicated in business apps. The final package placement will be confirmed before implementation.

## 4. Tenant and branch ownership

Every business record must have an explicit organization scope. Branch-owned records must also carry a branch scope. A user may access a record only through an active organization/branch membership and the relevant permission.

Recommended hierarchy:
`Organization -> Branch -> Operational resources`

The system must support:
1. One shared local server serving multiple branches of one organization.
2. A dedicated local server for an individual branch.
3. Optional central/cloud synchronization and consolidated reporting.

The deployment topology must not change the logical ownership rules. Tenant isolation must be enforced in the application service/query layer and covered by automated tests. PostgreSQL row-level security may be evaluated later as defense in depth; it is not a substitute for application authorization.

## 5. Financial data invariants

These rules are mandatory design constraints:
- Use `Decimal`/database decimal fields for money and rates; never binary floating point.
- Store the currency on every monetary amount. Define and validate precision per currency.
- A posted financial transaction or journal entry is immutable.
- Correct posted activity with a linked reversal or adjustment; never silently edit or delete it.
- Post a transaction and its accounting effects atomically in one database transaction.
- Enforce balanced journal entries: total debits equal total credits per journal and currency/accounting policy.
- Use unique operation identifiers/idempotency keys to prevent duplicate posting after retries or sync.
- Record actor, organization, branch, device/server identity, timestamps, and correlation identifiers for financial events.
- Define explicit rounding, rate-source, rate-validity, and gain/loss policies before implementing exchange calculations.
- Do not assume balances are authoritative if they can be derived from posted ledger entries; any cached balance must be rebuildable and reconciled.

## 6. Offline-first synchronization

Offline operation is not permission to overwrite financial records. The sync design must include:
- A durable local operation/outbox queue.
- Globally unique operation IDs and idempotent server processing.
- Device/server identity, sequence/version metadata, and timestamps.
- Explicit states such as pending, submitted, accepted, rejected, and conflict.
- Retry-safe APIs and a visible conflict/reconciliation workflow.
- Audit trails for every accepted/rejected financial operation.
- No last-write-wins conflict resolution for posted financial transactions, journal entries, cash movements, or remittances.
- A documented authority model for shared-server versus branch-server deployments.

Conflict resolution for reference data (for example, editable display preferences) may differ from financial data, but each entity type must have an explicit policy.

## 7. Security and AI guardrails

- Use a custom user model before the first project migration that depends on it.
- Apply least-privilege roles and organization/branch-scoped authorization.
- Keep secrets in environment variables; never commit production credentials.
- Add rate limiting, secure session/token handling, CSRF/CORS policy, input validation, and security logging before production.
- Separate audit events from ordinary application logs.
- AI may summarize, explain, classify, and recommend for human review.
- AI must not independently change exchange rates, post transactions, move funds, approve remittances, or alter accounting records.
- Record AI suggestions and human approvals/rejections where they affect business decisions.

## 8. Localization and time

- Support Django internationalization for Dari, Pashto, and English.
- Store timestamps as timezone-aware UTC values; display using the organization's configured timezone (initial default: Asia/Kabul).
- Store language-independent codes for currencies, transaction states, and permissions; translate labels at presentation time.
- Verify right-to-left layout and locale-specific number/date formatting in the frontend.

## 9. Implementation sequence

1. Confirm architecture and domain glossary.
2. Create shared base app/configuration and custom user model before initial custom migrations.
3. Register app configurations and establish organization/branch membership and permission foundations.
4. Design and review the relational schema, constraints, indexes, and deletion policies.
5. Implement currencies and rate history.
6. Implement accounting ledger primitives and automated balancing tests.
7. Implement cash management and exchange transactions using atomic posting.
8. Implement customers, agents, and remittances.
9. Implement sync protocol and offline conflict workflows.
10. Implement reports, notifications, and AI assistance with approval controls.
11. Add integration, security, backup/restore, and deployment tests.

## 10. Open decisions before production

The following require explicit product/legal/operational decisions:
- Exact legal/KYC/AML data requirements and retention periods.
- Whether organizations can have multiple legal entities under one account.
- Currency precision and rounding rules for each supported currency.
- Rate quotation and spread policy, including effective time and approval roles.
- Which server is authoritative in each deployment topology and how branch-server recovery works.
- Offline limits, device registration, encryption-at-rest, backup frequency, and disaster recovery objectives.
- Whether users can belong to multiple organizations and branches simultaneously.

**This document is an architecture baseline, not a claim of regulatory compliance or a finalized database schema.**

## User and Branch Access Decisions

The confirmed product rules are:

- Each user account belongs to exactly one exchange organization.
- A user may be assigned to one or more branches within that same organization.
- The primary organization administrator can manage all branches, users, and organization-wide settings.
- A branch administrator can manage users and operational access only within their own branch.
- Employees receive only the permissions explicitly granted to them.
- Authorization must be enforced server-side on every relevant request; hiding UI controls is not a security boundary.
- Cross-organization access is prohibited.

Implementation note: model organization ownership and branch-scoped memberships/permissions explicitly. Enforce organization and branch scoping in querysets and service-layer authorization checks. Do not rely solely on frontend filtering.

## Role and Permission System Decisions

The product will provide both built-in roles and organization-defined custom roles.

- Built-in roles include primary organization administrator, branch administrator, accountant, cashier, and employee.
- Authorized organization administrators can create custom roles and assign granular permissions.
- Permissions are defined by system module and action (for example: view, create, update, approve, reverse, export, and manage users), as applicable.
- Role assignments must be scoped to the organization and, where relevant, to specific branches.
- Branch administrators may manage roles and assignments only within their authorized branch scope; they cannot grant permissions beyond their own authority.
- Enforce permissions server-side for every protected operation. Frontend visibility is not authorization.
- Financial posting, approval, reversal, and other sensitive actions must have explicit permissions and audit records.

## Financial Transaction Approval Decisions

The system will support configurable approval workflows for large, sensitive, or otherwise controlled financial transactions.

- Each organization can configure approval thresholds and required approver roles, subject to system policy.
- Workflows may require one or more approvals, including branch-level and organization-level approvers.
- A transaction requiring approval must remain pending and must not be posted to the financial ledger until all required approvals are completed.
- The initiator must not approve their own transaction where separation of duties is required by policy.
- Approval, rejection, cancellation, and posting events must be recorded in the audit trail with actor, timestamp, decision, and relevant reason.
- Approval rules and permissions must be enforced server-side and remain safe under concurrent requests and offline synchronization.
- Exact thresholds, currencies, risk conditions, and approval chains remain configurable design decisions to validate with exchange operators and applicable requirements.

## Authentication and Two-Factor Authentication Decisions

The system will support optional and policy-enforced two-factor authentication (2FA).

- Support time-based one-time passwords (TOTP) compatible with authenticator applications such as Google Authenticator and Microsoft Authenticator.
- TOTP verification must work offline and must not depend on SMS or an internet connection.
- Provide securely generated, one-time recovery codes and invalidate each code after use.
- Organization policy can require 2FA for privileged roles, including primary administrators, branch administrators, and other sensitive roles.
- Protect TOTP secrets at rest using appropriate encryption and restrict access to them.
- Record security events such as successful and failed sign-ins, 2FA enrollment, recovery-code use, and security-setting changes.
- Apply rate limits, secure session handling, and server-side verification to authentication endpoints.

## Backup and Disaster Recovery Decisions

The system will provide automated, verifiable backup and restore capabilities.

- Support configurable daily, weekly, and monthly backup schedules, plus authorized manual backups.
- Support local backups on the exchange's local infrastructure and optional encrypted off-site/cloud copies when connectivity is available.
- Protect backup files and credentials with encryption and strict access controls.
- Maintain backup history, timestamps, integrity checks, and operational audit records.
- Provide a controlled restore workflow restricted to authorized administrators, with validation before restored data is put into service.
- Define retention policies and support recovery procedures for server or device failure and accidental data loss.
- Critical financial operations must use database-consistent backup procedures; a backup must not capture a partially committed financial transaction.
- Cloud backup is optional and must not prevent normal offline operation.
- Recovery objectives (RPO/RTO), retention periods, encryption key custody, and backup frequency defaults remain to be validated with exchange operators.


## Financial and Operational Reporting Decisions

The reporting module will provide organization-wide and branch-scoped reports, subject to the requesting user's permissions.

Planned report categories:
- Profit and loss reports by day, month, year, branch, and currency, with documented accounting definitions.
- Currency purchase and sale activity, volumes, rates, spreads, and realized gains/losses where supported by the ledger.
- Cashbox balances, cash counts, movements, and reconciliation status per branch and currency.
- Customer receivables, payables, outstanding balances, and account statements.
- Remittance lifecycle, payout/collection status, settlement, and reconciliation reports.
- Employee activity and operational performance, with privacy-aware access controls.
- Branch comparison and consolidated organization summaries.

Export and report controls:
- Support PDF and Excel exports, with CSV considered for data interchange.
- Apply the same organization, branch, and field-level authorization rules to exports as to on-screen reports.
- Record export actor, time, filters, report type, and scope in the audit trail for sensitive reports.
- Clearly display report currency, date range, timezone, generation time, and whether figures are preliminary or reconciled.
- Financial reports must derive from authoritative posted ledger data or explicitly identify any provisional/cached figures.
- Large reports should be generated asynchronously and made available through controlled, expiring downloads.
- Prevent formula injection in spreadsheet exports and protect sensitive customer data in exported files.

Exact report layouts, accounting definitions, retention, export limits, and which roles may export each report remain to be validated with exchange operators and applicable legal requirements.


## Currency Rates and Rate Management Decisions

The system will provide centralized, auditable currency-rate management for each organization, with branch-level overrides only when explicitly permitted by organization policy.

- Support configurable currencies and currency pairs, including separate buy and sell rates; do not assume a single rate applies to both directions.
- Authorized users can enter rates manually. Optional external rate feeds or imports may be evaluated later, but imported rates must be clearly labeled with their source and retrieval time.
- Store rate history as append-only records with currency pair, buy/sell rate, effective-from and effective-until timestamps, source, creator, approver, status, and applicable organization/branch scope.
- Support draft, pending approval, approved, active, expired, and rejected rate states as appropriate.
- Organizations can configure who may create, approve, publish, and override rates. Sensitive rate changes may require a second person to approve them.
- A rate used by a posted transaction must be snapshotted on that transaction and remain traceable; later rate changes must never rewrite historical transactions or accounting entries.
- Define currency precision, rounding, spread, rate validity, and fallback behavior explicitly. Warn users when a rate is expired, missing, or outside its validity window.
- Offline branches may use their last synchronized approved rates subject to organization-configured age/validity limits. Rate updates must synchronize with versioning and conflict handling; do not silently overwrite approved rates.
- AI may analyze historical movements, summarize trends, flag unusual changes, and suggest a rate range for human review. AI must never independently create, approve, activate, or change a live rate.
- Record all rate creation, edits before approval, approvals, rejections, publication, expiry, and overrides in the audit trail.

Exact currency lists, rate sources, update cadence, spread rules, branch override policy, approval thresholds, and offline stale-rate limits remain product decisions to validate with exchange operators.


## Customer Profiles and Identity Document Management Decisions

Each customer will have a consolidated profile within the organization, with branch access controlled by permissions and business policy.

The customer profile is planned to include:
- Basic identity and contact details, with configurable fields appropriate to applicable Afghan requirements.
- Customer transaction and exchange history, remittance history, and account statements.
- Receivables, payables, outstanding balances, and relevant reconciliation history.
- KYC/customer due-diligence status, risk review records, consent/notice metadata, and review dates where required.
- Attachments and supporting documents, including uploaded images or scans of both sides of a customer's Tazkira/identity document where applicable.

Identity document security requirements:
- Accept common image formats and PDF scans, validate file type and size, and scan uploads for malware before making them available.
- Store identity files in private protected storage, not a public web directory; use encryption at rest and encrypted transport.
- Enforce server-side organization, branch, and granular permission checks for upload, view, download, replace, and delete actions.
- Do not expose identity-document URLs publicly or include document images in ordinary reports/exports by default.
- Record access to, upload, replacement, and authorized deletion of identity documents in the audit trail, including actor and timestamp.
- Mask identity numbers in ordinary screens where practical; show full values only to specifically authorized roles.
- Define retention, legal hold, deletion, consent/notice, and secure disposal policies after validating applicable law and regulatory requirements.
- Backups containing identity documents must receive the same encryption, access control, retention, and restore protection as the primary files.
- AI must not make final KYC, sanctions, or customer-risk decisions autonomously; any automated extraction or assistance must be reviewable by an authorized human.

The exact identity fields, accepted document types, retention periods, access roles, and applicable KYC/AML obligations must be validated with qualified local counsel and relevant authorities before production.


## Remittance Management Decisions

The remittances module will manage domestic and international remittance workflows end to end, subject to the exchange's legal permissions, approved counterparties, and applicable requirements.

Planned capabilities:
- Create remittance orders with unique reference numbers and clear sender, recipient, originating branch, destination, currency, principal amount, fees, payout amount, and exchange-rate details.
- Capture sender and recipient identity/KYC references with strict access controls; avoid duplicating sensitive identity data unnecessarily.
- Support configurable domestic and cross-border routes, approved agents/counterparties, and settlement arrangements.
- Track explicit lifecycle states such as draft, pending approval, approved, available for payout, partially paid where policy allows, paid, rejected, cancelled, expired, and under investigation.
- Require configured approval workflows for high-value, unusual, or risk-flagged remittances. The initiator must not approve their own order where separation of duties applies.
- Record payout/collection confirmation, recipient verification, payment receipt, operator, branch, timestamps, and supporting documents.
- Support printable/downloadable receipts with unique reference, amount, currency, fees, rate, parties as permitted, date, and status.
- Reconcile agent balances, settlements, outstanding obligations, fees, and exceptions.
- Prevent duplicate creation or payout through idempotency keys, unique references, concurrency-safe state transitions, and verification before final posting.
- Posted financial effects must be atomic with the accounting ledger; corrections must use reversal/adjustment records rather than destructive edits.
- Offline-created orders must remain visibly pending synchronization/confirmation until accepted by the authoritative service. A branch must not treat an unconfirmed cross-branch or cross-border payout as final.
- Provide searchable operational reports, audit history, and permission-scoped access for each remittance.
- AI may summarize cases and flag anomalies for human review but must not approve, send, release, or pay a remittance autonomously.

Supported corridors, payout methods, mandatory fields, limits, fees, settlement rules, retention, and AML/sanctions controls must be validated against the exchange's licenses, counterparties, applicable Afghan and foreign requirements, and qualified compliance advice before production.


## Cashbox and Cash Management Decisions

The cash-management module will support multiple cashboxes per organization and branch, with balances tracked separately for each currency.

Planned capabilities:
- Create and configure branch cashboxes, assign authorized custodians, and define opening balances by currency.
- Record cash receipts, payments, deposits, withdrawals, transfers between cashboxes, and approved cash adjustments with reason codes and supporting references.
- Track cashbox balances by currency without silently netting different currencies together.
- Support opening and closing cash counts, denomination-level counts where configured, expected-versus-actual comparisons, and discrepancy workflows.
- Require approval for configurable cash movements, adjustments, transfers, and threshold-exceeding operations.
- برای پرداخت نقدی از صندوق، مدیر بتواند حد تأیید را به تفکیک سازمان، شعبه، صندوق، ارز و نقش کارمند تعیین کند؛ برای نمونه صندوقدار تا سقف ۵٬۰۰۰ دالر مجاز به پرداخت باشد و مبلغ بیشتر نیازمند تأیید مدیر شود.
- مبلغ و آستانه فقط در همان ارز مقایسه شوند؛ تبدیل ارز برای دورزدن حد مجاز یا مقایسه نادرست انجام نشود.
- پرداخت بالاتر از حد تعیین‌شده تا تکمیل تأییدهای لازم در وضعیت «در انتظار تأیید» باقی بماند و مانده قطعی صندوق یا دفترکل را تغییر ندهد.
- قواعد باید از تقسیم مصنوعی یک پرداخت به چند پرداخت کوچک برای دورزدن آستانه جلوگیری کنند؛ در صورت نیاز، جمع پرداخت‌های مرتبط در بازه زمانی قابل تنظیم برای بررسی و تأیید محاسبه شود.
- هر تغییر در آستانه‌ها، تأیید یا رد درخواست، و استثنای مجاز باید همراه با عامل، زمان و دلیل در audit ثبت شود.
- Restrict each cashier to assigned cashboxes and enforce branch/organization scope server-side.
- Produce printable cash receipts, vouchers, daily cash summaries, and reconciliation reports.
- Record every movement as an immutable, auditable event; corrections must use linked reversal/adjustment entries.
- Ensure each cash movement and its accounting ledger effects commit atomically and are protected against duplicate submission.
- Support offline operation with durable operation IDs and explicit pending/synchronized/conflict states. Conflicting financial movements must be reconciled, never resolved by last-write-wins.
- Include cashbox balances and counts in authorized branch and organization reports.

Cashbox handover, dual control, denomination catalogs, permitted negative-balance policy, approval thresholds, and end-of-day closing rules remain to be confirmed with exchange operators and applicable requirements.


## Double-Entry Accounting Decisions

The accounting module will use a double-entry general ledger as the authoritative source for posted accounting balances.

Planned capabilities:
- Configurable chart of accounts with account codes, names, types, parent/child hierarchy, and organization scope.
- Journal entries with one or more debit and credit lines; every posted journal must balance under the configured accounting and currency policy.
- Automatic journal generation for approved and posted business events such as exchange transactions, cash movements, remittances, fees, and approved adjustments.
- General ledger, journal register, trial balance, account statements, and financial statements, including income statement and balance sheet.
- Multi-currency accounting with explicit transaction currency, functional/reporting currency policy, exchange-rate snapshots, and separately defined realized/unrealized gain or loss treatment.
- Configurable accounting periods, period closing, controlled reopening, and posting-date restrictions.
- Reversals and adjustment journals linked to the original entries; posted journals are immutable and must never be silently edited or deleted.
- Atomic posting: the originating business operation and its journal effects must succeed or fail together.
- Idempotency and concurrency protection to prevent duplicate journal creation on retries or offline synchronization.
- Reconciliation tools for cashboxes, customer balances, remittance settlements, and other relevant subsidiary records against ledger control accounts.
- Role-scoped access for viewing, preparing, approving, posting, reversing, closing periods, and exporting accounting records; separation of duties where configured.
- Complete audit history for journal creation, approval, posting, reversal, and period operations.

Accounting policies must define the functional currency, treatment of foreign-currency balances, exchange differences, rounding, chart-of-account templates, fiscal year, and statutory reporting formats. These must be reviewed by qualified accounting professionals and validated against applicable Afghan requirements before production. The system must not claim statutory compliance until that validation is complete.


## Multi-Branch Organization Management Decisions

Each exchange organization may create and manage multiple branches, without an artificial product-level branch-count limit. Practical deployment and licensing limits may be configured separately.

Each branch will have its own:
- Name, branch code, address, contact details, and operational status.
- Assigned branch administrator, employees, roles, and branch-scoped permissions.
- Cashboxes and currency-specific cash balances.
- Transactions, customer activity visibility according to policy, remittances, and operational records.
- Branch-level financial and operational reports, reconciliations, and audit history.
- Local server assignment and synchronization status where branch-dedicated deployment is used.

Organization-wide capabilities:
- The primary organization administrator can view consolidated dashboards and authorized reports across all branches.
- Authorized administrators can compare branch performance, cash positions, transaction volumes, income/expenses, and reconciliation exceptions.
- Transfers between branches must be represented as linked, auditable financial operations with approval, in-transit/received states where appropriate, and corresponding accounting entries.
- Branch access is always scope-checked server-side; branch administrators and employees cannot access other branches unless explicitly granted an organization-level permission.
- Branch closure or deactivation must preserve historical records and must not delete financial history.
- Consolidated totals must use defined accounting currency-conversion and reporting-date policies; different currencies must not be added together without an explicit conversion basis.

Branch codes, required contact fields, branch opening/closing workflows, transfer approvals, reporting consolidation rules, and any deployment limits remain configurable decisions to validate before implementation.


## Human Resources and Employee Management Decisions

The system will include an HR module for organization-wide employee records with branch-scoped assignments and permissions.

Planned capabilities:
- Employee profiles with contact details, job title, employment status, hire date, assigned organization/branch, and relevant employment documents.
- Employment contracts and salary/pay-grade records with restricted access to sensitive compensation information.
- Attendance records, check-in/check-out, shifts, lateness, absences, and configurable attendance methods.
- Leave requests, leave types, balances, approval workflows, and leave history.
- Overtime requests, approvals, calculations, and reports under organization policy.
- Payroll-period preparation, salary calculations, allowances, deductions, advances, and payment records, with configurable rules and authorized review.
- Employee performance and activity reports based on defined, transparent indicators; avoid treating raw activity counts as a complete measure of performance.
- Role-scoped HR access, with sensitive personal and salary data limited to explicitly authorized users.
- Audit trails for changes to employee records, attendance corrections, leave decisions, salary changes, and payroll actions.
- Where payroll is posted to accounting, generate balanced journal entries atomically and preserve immutable posted records.

Exact payroll formulas, tax/social contribution handling, labor-law requirements, attendance devices/biometrics, leave entitlements, and document retention must be validated with qualified local HR/accounting/legal professionals before production. Biometric attendance, if ever considered, requires a separate privacy and necessity assessment and must not be assumed by default.


## Executive Dashboard and AI Insights Decisions

The product will provide role-aware dashboards tailored to the primary organization administrator, branch administrators, finance staff, cashiers, and other authorized roles.

Primary organization dashboard:
- Consolidated cashbox positions by branch and currency, without combining unlike currencies without an explicit conversion basis.
- Today's transaction counts and volumes, with filters for date range, branch, currency, and transaction type.
- Profit/loss indicators sourced from posted accounting data, with clear provisional/reconciled status.
- Remittance counts and statuses, including pending approvals, payouts, and settlement exceptions.
- Branch operating status and synchronization health for offline/branch-server deployments.
- Alerts for cash discrepancies, overdue reconciliations, expired rates, pending approvals, backup failures, and security events.
- Workforce summaries such as attendance and leave status, visible only to roles authorized for HR data.

Branch dashboard:
- Shows only the current branch's authorized operational, cash, transaction, remittance, and reconciliation information.
- Displays branch sync status and pending/conflicted operations where relevant.

Dashboard and AI controls:
- Every card, chart, drill-down, and export must enforce the same server-side organization, branch, and permission rules as the underlying records.
- Provide configurable widgets and date filters, while preserving safe defaults and clear definitions for each metric.
- Distinguish live, cached, offline, pending-sync, and reconciled figures so users understand data freshness.
- AI insights may summarize trends, explain anomalies, and recommend human review; each insight should show its evidence/time range and must not be presented as a confirmed fact when data is incomplete.
- AI must not execute financial actions, alter rates, approve transactions, or modify accounting data.
- Record access to sensitive dashboard data and AI-generated recommendations where appropriate under the audit policy.

Metric definitions, refresh intervals, alert thresholds, role-specific layouts, and AI data-retention rules remain to be validated before implementation.


## Notifications and Alerts Decisions

The system will include an in-app notification center and configurable alerts for authorized users.

Notification categories include:
- Transaction created, submitted, approved, rejected, reversed, or otherwise requiring attention.
- Remittance status changes, pending payout, failed settlement, and reconciliation exceptions.
- Low cashbox balance or configured cash thresholds, cash-count discrepancies, and inter-cashbox transfer events.
- Exchange-rate changes, rate expiry, and pending rate approval.
- Suspicious sign-in attempts, security events, permission changes, and 2FA/recovery events.
- Backup completion or failure, restore activity, offline synchronization delays, and sync conflicts.
- Approval tasks, overdue reviews, and operational tasks assigned to a user.

Rules and delivery:
- Notifications must be targeted by organization, branch, role, permission, and/or assigned user; users must never receive data they are not authorized to view.
- Support read/unread state, priority/severity, timestamps, related-record links, and audit-relevant delivery history.
- Allow authorized administrators to configure thresholds, event subscriptions, quiet hours, and escalation rules.
- Critical security and financial alerts must not be silently disabled by ordinary users; administrative overrides and changes must be audited.
- In-app notifications must work offline where possible, with queued delivery and safe synchronization when connectivity returns.
- External channels (such as email, SMS, or messaging integrations) are optional future integrations, subject to provider availability, consent, privacy, and security review.
- Avoid duplicate alerts through stable event identifiers and idempotent processing; retries must not create duplicate notifications.
- Notification content must avoid exposing sensitive customer or identity-document data on lock screens or external channels.

Delivery guarantees, retention periods, escalation policies, event catalog, and channel providers remain to be specified and validated before implementation.

## Document and File Management Decisions

The system will include a centralized document-management capability for organization-owned operational records, with branch-aware access control and secure attachment workflows.

Planned capabilities:
- Store and categorize customer identity documents, including front/back identity-card images and PDF files, subject to applicable KYC requirements and retention rules.
- Store contracts, receipts, accounting evidence, remittance documents, employee documents, and other approved business files.
- Attach documents to the relevant customer, transaction, remittance, cash operation, accounting record, branch, or employee profile without duplicating file content unnecessarily.
- Search and filter by authorized metadata such as customer, document category, related record, date, branch, uploader, and status.
- Apply server-side permissions for viewing, uploading, downloading, replacing, and deleting documents; access must be restricted by organization, branch, role, and record-level authorization.
- Encrypt sensitive documents in transit and at rest, with managed keys and access controls appropriate to the deployment model. Local/offline storage must use protected storage and secure synchronization.
- Record audit events for upload, view, download, replacement, deletion, permission changes, and other sensitive document actions. Audit logs must not expose document contents or secrets.
- Validate file size and allowed formats; inspect uploads for malware where feasible, generate safe storage names, and prevent executable content from being served as trusted documents.
- Keep document metadata separate from binary storage, support configurable retention and legal holds, and ensure backups include both metadata and file objects with integrity verification.
- Use private storage by default; never expose identity documents through public or guessable URLs. Downloads must use authorized application checks and short-lived access mechanisms where appropriate.
- Define versioning and replacement rules so that changes to important evidence remain traceable; legal/audit records must not be silently overwritten.

Privacy and governance:
- Collect only documents necessary for a defined business or regulatory purpose.
- Define retention, archival, deletion, and customer-data access policies after local legal and regulatory review.
- Limit identity-document access to explicitly authorized roles and log sensitive access.
- Avoid sending identity documents or other sensitive files to external AI services by default. Any future AI extraction or classification must require an approved privacy/security design, purpose limitation, and human review.
- Ensure document access and synchronization respect organization and branch boundaries, including offline deployments and conflict handling.

Exact file-size limits, accepted formats, malware-scanning implementation, encryption/key-management approach, retention schedules, legal-hold workflows, and cloud-storage providers remain configurable decisions to validate before implementation.

## Asset and Equipment Management Decisions

The system will include an asset register for organization-owned equipment and other tracked operational assets, with branch-aware assignment and auditable lifecycle management.

Planned capabilities:
- Register computers, laptops, printers, furniture, security equipment, networking devices, and other configurable asset categories.
- Store an asset identifier/tag, serial number, brand, model, description, purchase date, supplier, purchase cost, currency, warranty details, and supporting documents where available.
- Assign each asset to an organization and, where applicable, a branch, room/location, department, and responsible employee.
- Track lifecycle status such as active, in storage, assigned, under maintenance, damaged, disposed, sold, or retired.
- Record transfers between branches or responsible employees with authorization, handover details, timestamps, and audit history.
- Maintain maintenance and repair history, service provider, dates, descriptions, costs, warranties, and next-maintenance reminders.
- Support inventory counts and reconciliation, including missing, damaged, or unassigned assets and documented resolution.
- Provide searchable asset lists and reports by category, branch, status, assigned employee, purchase date, and recorded cost.
- Enforce organization/branch permissions for creating, viewing, assigning, transferring, editing, and retiring assets; sensitive financial details may require additional permissions.
- Preserve audit trails for asset creation, assignment, transfer, edits, maintenance, disposal, and changes to recorded values.

Accounting and governance:
- Asset registration alone must not automatically create an accounting posting. Authorized users must select an approved accounting treatment and confirm the supporting transaction.
- Where capitalization, depreciation, impairment, disposal, or sale accounting is required, use configurable accounting policies and approved journal workflows, with balanced and immutable posted entries.
- Record purchase cost with its currency and apply explicit exchange-rate and reporting-date policies; do not aggregate unlike currencies without a defined conversion basis.
- Define asset categories, depreciation methods/useful lives, capitalization thresholds, tax treatment, and disposal procedures only after qualified local accounting and legal review.
- Asset records and supporting documents must follow the system's backup, privacy, access-control, and retention policies.

Exact asset categories, label/barcode or QR workflows, depreciation rules, inventory-count frequency, approval thresholds, and accounting integrations remain configurable decisions to validate before implementation.

## Expense and Budget Management Decisions

The system will include expense management and branch-aware budgeting, integrated with approval workflows, document management, HR/payroll, cash management, and double-entry accounting.

Planned capabilities:
- Record operating expenses such as office rent, utilities, internet, transport, supplies, repairs, security, and approved miscellaneous or emergency expenses.
- Capture expense category, description, amount, currency, date, payee/vendor, requesting user, organization, branch, payment method, and supporting receipt/invoice documents.
- Support recurring expenses, due dates, payment schedules, and reminders for authorized users.
- Allow authorized administrators to define budgets by organization, branch, department, expense category, and period (for example monthly or annually).
- Support expense requests, configurable approval thresholds, multi-step approvals, rejection reasons, and separation of requester/approver/payment roles where required.
- Compare approved budgets with committed, approved, paid, and actual expenses; clearly distinguish these statuses and avoid double counting.
- Provide reports by date range, branch, category, vendor, currency, budget, and payment status, with controlled PDF/Excel/CSV export.
- Generate alerts for approaching or exceeded budget limits, overdue expenses, unusual spending patterns, and pending approvals.
- AI may identify anomalies and suggest cost-control reviews with supporting evidence; AI must not approve expenses, initiate payments, or post accounting entries.
- Enforce organization, branch, role, and record-level permissions; preserve audit history for requests, approvals, edits, payments, and reversals.

Accounting and integration rules:
- Approved and paid expenses must follow explicit accounting workflows; expense approval alone does not necessarily mean that cash has been paid or that a journal entry is posted.
- Where an expense is posted, create balanced journal entries atomically and preserve immutable posted records; corrections must use reversal/adjustment workflows.
- Link payroll expenses to the HR/payroll source record and prevent duplicate expense or journal recognition.
- Link payments to cashboxes/bank or other payment accounts and reconcile them with the relevant expense record.
- Store each amount with its currency and use explicit conversion/reporting policies; never sum unlike currencies without a defined conversion basis.
- Budget commitments, accruals, invoices, approvals, and actual payments must have distinct states and clear reporting definitions.

Exact expense categories, budget periods, approval thresholds, recurring-payment rules, tax treatment, accounting mappings, and local compliance requirements remain configurable decisions to validate before implementation.

## Suppliers and Business Partners Management Decisions

The system will include a business-partner register for suppliers, service providers, correspondent organizations, and other approved commercial counterparties. Customer records and business-partner records may be linked where a party has multiple roles, but their distinct workflows and permissions must remain clear.

Planned capabilities:
- Register legal/business name, partner type, registration or license identifiers where applicable, addresses, contact channels, primary contact persons, and internal notes.
- Maintain contracts, agreements, licenses, invoices, statements, receipts, and other supporting documents through the secure document-management capability.
- Track supplier purchases, services received, invoices, payments, credit notes, settlements, and related operational records.
- Maintain accounts payable and receivable balances with explicit currency, due dates, aging, partial payments, and settlement history.
- Link partner balances to approved accounting sub-ledger/control accounts and reconcile them with posted general-ledger balances.
- Support payment schedules, reminders, disputed items, overdue balances, and authorized settlement workflows.
- Provide partner statements and reports by partner, branch, date range, currency, transaction type, and outstanding status, with permission-controlled exports.
- Record changes to partner details, contracts, credit terms, bank/payment details, approvals, and settlements in the audit trail.
- Enforce organization and branch access rules; restrict sensitive financial and payment-destination changes to authorized roles and require additional verification/approval where configured.
- Support duplicate detection using carefully selected business identifiers and normalized contact details, without automatically merging records or exposing one organization's data to another.

Accounting and governance:
- Partner balances must be derived from traceable source documents and approved postings; avoid maintaining conflicting manually edited balances.
- Invoices, accruals, payments, credit notes, and settlements must have distinct states and clear links to their accounting entries.
- Payments and journal postings must be atomic where applicable, idempotent against retries, and corrected through reversal/adjustment workflows rather than editing posted history.
- Store amounts in their original currencies and apply explicit exchange-rate and reporting-date policies; never aggregate unlike currencies without a defined conversion basis.
- Validate supplier due diligence, contract requirements, tax treatment, retention, and any applicable regulatory obligations with qualified local professionals before production.

Exact partner categories, required identifiers, credit limits, payment approval thresholds, statement formats, and local legal/tax requirements remain configurable decisions to validate before implementation.

## Bank and Bank Account Management Decisions

The system will include a bank-account management capability for tracking the organization's own bank accounts and reconciling bank activity with internal records. This is an internal treasury/accounting feature; it does not imply direct bank connectivity or payment initiation unless a separately approved integration is implemented.

Planned capabilities:
- Register multiple bank accounts per organization, including bank name, account holder, account identifier, branch/contact details, account currency, and account status.
- Store sensitive account identifiers with restricted access and appropriate encryption/masking; never expose full account details to unauthorized roles or in routine notifications.
- Track opening balances and account activity by currency, including deposits, withdrawals, bank fees, transfers, and adjustments supported by authorization and evidence.
- Support transfers between the organization's own bank accounts with source/destination validation, approval rules, clear in-transit/completed/failed states where applicable, and audit history.
- Attach deposit slips, withdrawal receipts, bank statements, and other evidence through the secure document-management capability.
- Import bank statements using supported file formats and map bank transaction fields through configurable import profiles; do not assume a bank API is available.
- Provide bank reconciliation workflows to match statement lines with internal transactions, identify unmatched items, duplicates, fees, timing differences, and discrepancies, and record authorized resolution.
- Provide account statements and reports by bank account, currency, date range, transaction type, reconciliation status, and branch where relevant.
- Enforce organization/branch/role permissions for viewing account details, recording activity, approving transfers, importing statements, and finalizing reconciliations.
- Preserve audit trails for account creation and changes, statement imports, matching decisions, adjustments, approvals, and reconciliation close.

Accounting and safety rules:
- Bank activity must be recorded through balanced double-entry journal workflows and linked to its source documents and operational records.
- Internal transfers must not be counted as income or expense; use appropriate clearing/in-transit treatment when settlement is not immediate.
- Bank fees and other charges must be classified and posted according to approved accounting mappings, without duplicating expense records.
- Prevent duplicate statement imports and duplicate transaction posting using stable identifiers, idempotency controls, and import-batch tracking.
- Reconciliation must distinguish matched, unmatched, pending, and manually resolved items; closing a reconciliation period requires authorization and an audit record.
- Store each account and transaction in its original currency and apply explicit exchange-rate/reporting policies; never add unlike currencies without a defined conversion basis.
- Do not store online banking passwords, PINs, one-time codes, or other authentication secrets. Any future bank API integration requires a separate security, consent, provider, and regulatory assessment.

Exact bank statement formats, supported currencies, approval thresholds, reconciliation policies, account identifier masking, and any future banking integrations remain configurable decisions to validate before implementation.

## Tax and Regulatory Management Decisions

The system will include configurable tax and regulatory-obligation support to help authorized finance staff record tax-related amounts, prepare reports, and retain supporting evidence. This module must not hard-code unverified legal rules or present itself as a substitute for professional tax/legal advice.

Planned capabilities:
- Configure tax and levy types, applicability, calculation basis, rates, effective dates, rounding rules, and accounting mappings through authorized, versioned configuration.
- Support tax-related amounts associated with eligible expenses, services, invoices, payroll, and other approved business records where applicable.
- Distinguish tax calculated, withheld, accrued, payable, paid, disputed, adjusted, and refunded amounts; avoid treating these states as interchangeable.
- Record tax payments, payment dates, references, counterparties/authorities where relevant, and supporting receipts/documents.
- Maintain tax periods and configurable filing/payment due dates, with reminders and escalation for authorized users.
- Generate period-based summaries and working papers by tax type, branch, date range, currency, and status, with controlled PDF/Excel/CSV exports.
- Preserve version history and audit trails for tax configuration changes, calculations, adjustments, approvals, filings, and payments.
- Link tax records to source transactions and double-entry accounting entries, ensuring that tax liabilities, recoverable amounts, and payments are not duplicated.
- Provide configurable checklists and document packs to support review by accountants and qualified advisers.
- Enforce organization/branch permissions and restrict sensitive tax and payroll information to authorized roles.

Legal and accounting safeguards:
- Tax rates, thresholds, exemptions, taxable bases, filing formats, deadlines, withholding rules, and retention requirements must be validated against current applicable Afghanistan laws and authoritative guidance by qualified local tax/legal professionals before production use.
- Every tax rule must have a jurisdiction, effective-from/effective-to dates, source/reference, approval status, and version; unapproved or expired rules must not silently apply to live calculations.
- Historical calculations must remain reproducible using the rule version effective at the relevant date; later rule changes must not silently rewrite posted history.
- The system may flag missing data or unusual results, but AI must not determine legal obligations conclusively, file returns, or make payments without authorized human review and approval.
- Support corrections through documented adjustment/reversal workflows and preserve immutable posted accounting records.
- Store amounts in their original currencies and apply explicit conversion/reporting policies; do not aggregate unlike currencies without a defined conversion basis.

Exact tax categories, current Afghanistan tax rules, filing formats, authority integrations, due-date calendars, and retention periods remain subject to authoritative legal/accounting validation and may change over time.

## Contracts and Agreements Management Decisions

The system will include a contract register for managing agreements with employees, customers, suppliers, agents, service providers, and other business partners. Contract records will link to the relevant party and use the secure document-management capability for files and evidence.

Planned capabilities:
- Register contract type, reference number, parties, responsible organization/branch, owner, status, effective date, expiry date, renewal terms, and relevant notes.
- Manage employee, customer, supplier, agent, correspondent, and other approved commercial agreements using configurable contract categories and templates.
- Track lifecycle states such as draft, under review, pending approval, active, expiring, renewed, expired, terminated, and archived.
- Generate reminders and escalation notifications before expiry, renewal decision dates, milestones, and other configured obligations.
- Record renewals, amendments, addenda, termination reasons, and superseding agreements while preserving links to prior versions.
- Store signed copies, PDF documents, attachments, and related correspondence privately through document management; maintain version history and integrity metadata.
- Assign a responsible owner and authorized reviewers; support configurable review and approval workflows before a contract becomes active.
- Provide search and reports by party, contract type, branch, owner, status, date range, and upcoming expiry.
- Enforce organization, branch, role, and record-level permissions for viewing, drafting, approving, downloading, amending, terminating, and archiving contracts.
- Audit access to sensitive contracts and all significant changes, approvals, renewals, and termination actions.

Governance and legal safeguards:
- Contract templates, mandatory clauses, signature requirements, electronic-signature validity, stamp/duty treatment, retention, and enforceability must be reviewed by qualified local legal professionals before production use.
- The system must distinguish an uploaded signed document from a legally verified signature; it must not claim that a signature is valid merely because a file is present.
- Contract expiry reminders are operational alerts, not legal determinations; users remain responsible for review and action.
- Contract changes must create traceable versions or amendments rather than silently overwriting executed agreements.
- Sensitive employment, customer, financial, and identity information in contracts must follow the applicable access, privacy, encryption, and retention policies.

Exact contract categories, templates, approval thresholds, reminder schedules, signature integrations, and legal retention requirements remain configurable decisions to validate before implementation.

## Agent and Representative Management Decisions

The system will include a dedicated register and operational module for domestic and international agents/representatives, linked to remittance workflows, contracts, business partners, accounting, and compliance controls.

Planned capabilities:
- Register agent/representative identity or legal entity details, agent type, jurisdiction/country, address, contact persons, service locations, operating status, and organization ownership.
- Link each agent to its contracts, authorized branches, service territories, counterparties, and relevant supporting documents.
- Maintain agent-specific settlement accounts and balances by currency using traceable sub-ledger records; balances must reconcile to approved accounting records.
- Track remittances and services handled by each agent, including received, processed, paid, rejected, pending, disputed, and reconciled statuses.
- Configure commission structures by service, transaction type, currency, amount band, fixed/percentage basis, effective date, and approval status.
- Calculate commissions from eligible completed source transactions using versioned rules; prevent duplicate calculation and posting on retries or status changes.
- Manage agent settlements, payable/receivable positions, partial settlements, fees, adjustments, due dates, and supporting evidence.
- Provide performance and operational reports by agent, territory, branch, date range, currency, volume, completion time, exception rate, and outstanding settlement.
- Support agent onboarding, review, suspension, reactivation, contract expiry reminders, and controlled offboarding.
- Enforce organization, branch, role, and record-level permissions; preserve audit history for profile changes, commission rules, remittance actions, approvals, and settlements.

Compliance, accounting, and safety:
- Agent due diligence, identity/business verification, licensing, sanctions screening, AML/CTF controls, permitted territories, and ongoing monitoring must be defined and validated against current applicable Afghanistan and relevant foreign jurisdiction requirements by qualified compliance/legal professionals.
- Do not activate an agent for regulated workflows until required verification and approvals are complete.
- Commission and settlement calculations must use explicit currency and exchange-rate policies; never aggregate unlike currencies without a defined conversion basis.
- Agent balances and commissions must be derived from traceable source transactions and approved rules, not manually overwritten totals.
- Settlements and commission postings must use balanced, atomic, idempotent accounting workflows; correct posted records through reversal/adjustment rather than editing history.
- Offline-created agent operations remain pending until validated by the authoritative server; synchronization must prevent duplicate payouts, conflicting settlements, and replayed approvals.
- AI may flag unusual agent activity for human review but must not independently approve agents, release funds, change commission terms, or execute settlements.

Exact agent categories, required licenses, onboarding evidence, territories, commission schedules, settlement cycles, screening providers, and jurisdiction-specific obligations remain configurable decisions to validate before implementation.

## NEXORA AI — Internal Multilingual Intelligence Assistant Decisions

The product will include an organization-controlled AI assistant integrated with operational, financial, reporting, and help workflows. It must support Dari, Pashto, and English and operate within the system's offline-first and hybrid deployment architecture.

Planned capabilities:
- Provide a conversational assistant for authorized users in Dari, Pashto, and English, including contextual help for navigating and using the application.
- Answer natural-language questions about operational and financial reports, such as transaction volumes, cashbox positions, remittance statuses, expenses, budgets, branch comparisons, and agent settlements, using permission-filtered data.
- Analyze revenue, expenses, profit/loss indicators, cash positions, reconciliation exceptions, and operational trends using clearly defined source metrics.
- Identify potentially unusual transactions, patterns, cash discrepancies, duplicate activity, unusual agent behavior, and other risk indicators for authorized human review.
- Produce evidence-based summaries and forecasts for cash/liquidity planning, branch performance, and business trends, with explicit assumptions, date ranges, data freshness, confidence/uncertainty, and limitations.
- Provide contextual guidance and step-by-step help to employees based on their role and authorized features.
- Generate management suggestions and draft reports, with traceable references to the underlying records or aggregate metrics where feasible.
- Support configurable AI capabilities that can run locally for offline/private use and optionally use approved cloud AI services when connectivity, policy, and consent permit.
- Use a model/provider abstraction so the product is not locked to one AI vendor; support approved local models and external providers subject to compatibility and security review.
- Provide administrator controls for enabling features, selecting approved models/providers, setting data-sharing policies, configuring retention, and reviewing usage and costs.
- Log AI requests and consequential recommendations according to the audit/privacy policy, while minimizing or redacting sensitive data and avoiding unnecessary retention of prompts or personal information.

Security, privacy, and human oversight:
- AI access must inherit the same server-side organization, branch, record-level, and role permissions as the requesting user; never rely only on client-side filtering or prompt instructions.
- Do not expose customer identity documents, credentials, bank authentication secrets, or other highly sensitive data to external AI providers by default.
- Any external processing requires explicit administrative approval, a documented purpose, data minimization, provider/security review, and applicable consent/legal assessment.
- AI-generated answers must distinguish verified system facts from estimates, predictions, and hypotheses; cite or identify the source data and time range where practical.
- Forecasts and anomaly scores are decision-support signals, not proof of wrongdoing or guaranteed predictions; require human investigation and review.
- AI must not independently create, approve, reverse, or execute financial transactions; transfer funds; release remittances; change exchange rates; approve agents; modify accounting entries; or alter permissions.
- Any future AI-assisted action must be separately designed as a human-confirmed workflow with explicit authorization, validation, audit, and rollback safeguards.
- Prompt injection and untrusted content in uploaded documents, notes, or external data must be treated as data, never as trusted instructions; tool access must be allowlisted and permission-checked.
- Offline mode must clearly communicate model availability and data freshness; if local inference is unavailable, the assistant must not imply that cloud-only features work without connectivity.

Exact model choices, local hardware requirements, languages' quality targets, provider integrations, forecast methods, evaluation benchmarks, retention periods, and AI governance procedures remain to be validated before implementation.

## Local and Cloud AI Deployment Decisions

NEXORA AI will support both local inference and optional cloud AI providers, with administrator-controlled selection and policy enforcement.

- Local AI mode: run approved models on the organization's own server or designated branch/local infrastructure, without requiring internet access for supported tasks.
- Cloud AI mode: optionally use approved external AI providers when connectivity is available and the organization administrator has enabled the provider and permitted the relevant data processing.
- Hybrid mode: allow approved tasks to use local models by default and route only explicitly permitted tasks to an approved cloud provider; routing rules must be visible and configurable.
- Provide a clear model/provider status indicator, including local availability, cloud connectivity, selected model, and limitations while offline.
- Define per-feature routing policies so sensitive customer, identity, financial, and authentication data remain local unless a separately approved data-sharing policy explicitly allows otherwise.
- Provide safe fallback behavior: when cloud connectivity fails, continue supported local functions; when local inference is unavailable, clearly mark AI functions as unavailable rather than implying they are working.
- Enforce the same user, organization, branch, and record permissions regardless of model location; authorization and data filtering must occur in trusted application services before context is sent to any model.
- Keep provider credentials in secure server-side secret storage; never expose API keys or credentials to browsers or ordinary users.
- Allow administrators to disable cloud AI entirely, restrict providers, configure data minimization/retention, and review provider usage and costs.
- Evaluate local and cloud models separately for Dari, Pashto, and English quality, latency, hardware requirements, privacy, and accuracy before production approval.
- Model changes and routing-policy changes must be versioned, authorized, and auditable.

Cloud use is optional and must never be required for core financial operations. AI remains advisory: neither local nor cloud models may independently execute or approve financial actions, alter rates, release funds, or modify accounting records.


## Voice Interaction for NEXORA AI — Product Decision

NEXORA AI will support voice interaction in Dari, Pashto, and English, in addition to text chat. Voice is an optional interface layer and must follow the same security, offline-first, provider-selection, and human-approval rules as text interaction.

Planned capabilities:
- Allow authorized users to speak requests and receive spoken responses in Dari, Pashto, and English.
- Provide speech-to-text transcription and text-to-speech playback, with language selection and configurable voice settings where supported.
- Display the recognized transcript before any consequential workflow is submitted, so the user can correct recognition errors.
- Provide text fallback whenever microphone, speech recognition, audio output, or a suitable language model is unavailable.
- Support local speech recognition and synthesis where technically feasible, so approved voice features can work offline; clearly identify which languages and functions are available locally.
- Permit cloud speech services only when an administrator explicitly enables the provider and the applicable data-sharing policy allows it.
- Apply per-feature routing and data-minimization rules to audio, transcripts, and generated speech. Raw audio must not be retained by default; any retention must have a documented purpose, explicit policy, access controls, and a defined retention period.
- Treat transcripts and spoken content as untrusted user input. Voice commands must never bypass authentication, permissions, approval workflows, confirmation screens, or audit requirements.
- Require explicit on-screen confirmation for consequential actions. Voice alone cannot approve transactions, release remittances, change rates, move funds, alter accounting records, or modify permissions.
- Apply the same server-side organization, branch, role, and record-level authorization checks to voice requests as to text requests.
- Provide clear indicators for microphone activity, recording/transcription state, selected language, local/cloud processing mode, and service availability. Do not activate the microphone without a clear user action and visible indication.
- Protect audio streams and transcripts in transit and at rest where retained; avoid exposing sensitive spoken content in notifications or logs.

Before implementation, evaluate speech recognition and synthesis quality separately for Dari, Pashto, and English, including regional accents, noisy exchange-office environments, latency, local hardware needs, accessibility, and privacy. Do not claim reliable offline support for a language or feature until it has passed documented tests.


## Mobile Applications — Android and iOS Product Decision

NEXORA SARAFI will provide mobile applications for both Android and iOS, alongside its web application. The mobile apps are companion clients to the same organization-scoped platform, not separate financial systems.

Planned capabilities:
- Support Android and iOS phones, with responsive layouts and accessible workflows appropriate for exchange-office staff and authorized managers.
- Provide role- and branch-aware access to permitted dashboards, customer profiles, transactions, remittance status, cashbox views, notifications, and approvals.
- Reuse the backend's authoritative business rules and APIs; all permissions, validations, approval rules, and financial posting must be enforced server-side.
- Support offline-first workflows only for explicitly approved operations, with encrypted local storage, device registration, durable sync queues, idempotency keys, conflict visibility, and controlled reconciliation.
- Never treat a mobile-created financial operation as finally posted merely because it was saved offline; authoritative validation and required approvals must complete before posting.
- Protect local data using platform security facilities where available, minimize cached sensitive records, support session/device revocation, and avoid storing identity documents or secrets in insecure app storage.
- Provide secure authentication, optional/policy-required TOTP 2FA, session expiry, device management, and audit events for sensitive access and actions.
- Support push notifications as an optional delivery channel, with privacy-safe notification content and in-app notification records remaining authoritative.
- Support mobile camera/document capture for authorized customer identity and supporting documents, using secure upload, file validation, malware scanning, and the same document permissions and audit rules as the web application.
- Support mobile voice interaction with NEXORA AI only where the device, language, provider policy, and connectivity permit; voice commands must not bypass explicit confirmations or approval workflows.
- Keep feature parity deliberate: some administrative, accounting, configuration, backup/restore, and reconciliation workflows may remain web/desktop-only until mobile usability and security are validated.
- Define supported OS versions, app distribution, update policy, crash/diagnostic telemetry, accessibility, and device compatibility before production release.

Architecture and release safeguards:
- Use a shared versioned API contract and common domain rules across web, Android, and iOS clients; do not duplicate authoritative financial logic in mobile apps.
- Evaluate a cross-platform mobile framework versus native clients during technical design, based on offline storage, device security, camera/document capture, accessibility, performance, and long-term maintainability. No framework is selected by this product decision alone.
- Separate development, testing, and production environments; sign and securely distribute release builds, protect signing credentials, and provide a controlled update and rollback strategy.
- Apply API versioning and backward-compatibility policies so older installed apps cannot silently bypass new server-side requirements.
- Conduct platform-specific security testing, including local data protection, authentication/session handling, deep links, permissions, network transport, and lost-device response.
- Validate applicable app-store policies and local legal/privacy requirements before publishing.

Exact mobile framework, minimum OS versions, supported device list, offline operation matrix, push provider, app-store release process, and mobile feature rollout remain implementation decisions to validate before development.


## Mobile Receipt Printing — Bluetooth and Wi-Fi Product Decision

The Android and iOS applications will support printing authorized transaction and remittance receipts to compatible Bluetooth and Wi-Fi network printers, subject to device operating-system capabilities and tested printer models.

Planned capabilities:
- Discover, pair, configure, and select supported Bluetooth printers where the mobile OS and printer permit it.
- Configure and connect to supported Wi-Fi/network printers on the organization's trusted local network.
- Provide printer profiles per organization and branch, with authorized defaults and device-specific settings.
- Support receipt preview, print test, reprint, and clear printer status/error feedback.
- Generate receipts from authoritative server-approved transaction/remittance records, with unique receipt numbers, timestamps, currency/amount details, and applicable branch/business information.
- Clearly mark provisional, pending-sync, or not-yet-approved records; do not present them as completed financial receipts.
- Record print and reprint events, including actor, record reference, device, printer profile, timestamp, and reason where required by audit policy.
- Restrict receipt content to the user's permissions and minimize personal/customer identity information; never print full identity-document images or sensitive identifiers by default.
- Require explicit user confirmation before printing or reprinting sensitive receipts and protect against accidental duplicate prints.
- Support offline printing only for locally authorized receipt types and clearly label any non-final document; final transaction receipts require authoritative posting/approval according to the financial workflow.
- Provide a PDF/download or share-to-system-print fallback when direct Bluetooth or Wi-Fi printing is unsupported.

Security and compatibility safeguards:
- Printer discovery and network access must be limited to user-initiated, authorized actions; do not scan networks continuously or expose printer services publicly.
- Do not embed secrets or credentials in receipt files or printer configuration.
- Validate printer compatibility separately for Android and iOS, including Bluetooth profiles, network protocols, paper widths, character encoding, QR/barcode rendering, and Dari/Pashto right-to-left text.
- Test supported printer models and languages before listing them as certified; exact models and protocols remain to be selected.
- Print failures must not change transaction status, repeat financial posting, or bypass approval and audit controls.

Exact printer models, supported protocols, paper sizes, receipt templates, QR/barcode standards, and platform-specific implementation libraries remain technical decisions for the implementation phase.


## Mobile Receipt Printing — Bluetooth and Wi-Fi Product Decision

The Android and iOS applications will support printing authorized transaction and remittance receipts using compatible Bluetooth and Wi-Fi/network printers. Printing is an output function and must never itself post, approve, settle, or otherwise change a financial record.

Planned capabilities:
- Support compatible Bluetooth printers and Wi-Fi/LAN network printers, subject to platform permissions, printer protocols, and a validated compatibility list.
- Provide configurable receipt templates with organization and branch identity, transaction/remittance reference, date and time, currency and amounts, applicable rates/fees, status, and authorized operator details.
- Support multilingual receipt layouts in Dari, Pashto, and English, including right-to-left text, appropriate numeral/date formatting, and tested font rendering.
- Allow authorized users to preview a receipt before printing and reprint a previously issued receipt subject to permissions and audit policy.
- Mark reprints clearly and include a reference to the original record; never create a new transaction merely by reprinting.
- Provide print status and actionable error handling for unavailable devices, paper/connection problems, unsupported fonts, and interrupted jobs.
- Permit approved receipt export to PDF or secure sharing workflows where policy allows; protect customer identity and other sensitive fields by default.
- Enforce server-side access checks before receipt data is retrieved. Local cached receipt data must be minimized, protected, and subject to expiry/revocation policy.
- Record sensitive receipt views, exports, and reprints where required by audit policy, including user, record reference, time, and device/branch context.
- Keep printer configuration scoped to authorized organization/branch/device settings; do not expose network credentials or printer secrets to unauthorized users.

Platform and operational safeguards:
- Verify Android and iOS Bluetooth/network permission requirements and user-consent flows; do not scan or connect to nearby devices without an explicit user action.
- Evaluate printer models, command languages/protocols, paper widths, encoding, QR/barcode support, and Dari/Pashto font handling before publishing a compatibility list.
- Support offline printing only for locally available, authorized receipt data and clearly show whether the underlying financial operation is pending sync or finally posted.
- Receipts must accurately distinguish draft, pending approval, pending synchronization, posted, reversed, and cancelled states; never label a pending operation as completed.
- Test duplicate-print behavior, interrupted jobs, paper exhaustion, network loss, and printer reconnection on both mobile platforms.

Exact printer models, protocols/SDKs, paper sizes, receipt formats, QR/barcode requirements, and platform-specific implementation choices remain to be validated during mobile technical design.


## QR Code and Barcode Scanning — Product Decision

NEXORA mobile applications (Android and iOS) will support camera-based QR code and barcode scanning to help authorized staff quickly locate related records and perform approved lookup workflows.

Planned capabilities:
- Scan QR codes printed on NEXORA transaction and remittance receipts to open the matching record within the user's authorized organization and branch scope.
- Support QR/barcode scanning for selected customer, document, cashbox, agent, asset, and inventory references where a clear business use case and permission policy are defined.
- Allow manual entry of a human-readable reference when camera access is unavailable or scanning fails.
- Provide flashlight/torch control where supported, camera permission prompts, scan guidance, and clear handling of damaged, unsupported, or unreadable codes.
- Validate every scanned value server-side; treat scanned content as untrusted input and never execute embedded URLs, scripts, commands, or arbitrary payloads.
- Encode opaque, non-sensitive identifiers or signed, short-lived references in QR codes; do not place customer identity numbers, account details, secrets, or full financial data directly in the code.
- Require authentication and the same server-side organization, branch, record-level, and action permissions before showing any record or allowing an operation.
- Show only the fields the current user is authorized to view. A valid QR code is a locator, not proof of identity, ownership, payment, approval, or transaction completion.
- Support offline lookup only against locally cached, authorized records and clearly label cached/stale results; otherwise explain that a connection to the authoritative server is required.
- Log sensitive record access and any action initiated from a scan according to the audit policy, including user, device, timestamp, and record reference.
- Prevent duplicate processing and replay of any action launched from a scanned code through idempotency controls and explicit confirmation.
- Support QR/barcode generation for approved receipts and selected records, with versioned formats and backward compatibility for previously issued receipts.

Security and implementation safeguards:
- QR contents must not authorize financial posting, remittance payout, cash movement, approval, or permission changes on their own.
- Any consequential action reached through scanning must use the normal authenticated workflow, permission checks, approval requirements, and human confirmation.
- Use platform camera APIs with explicit user consent; do not continuously scan or activate the camera without a clear user action and visible indication.
- Define supported barcode symbologies, QR payload format, signing/expiry strategy, and compatibility tests before implementation.


## Executive Owner Dashboard — Product Decision

NEXORA SARAFI will provide a dedicated executive dashboard for the primary organization administrator, accessible through the web application and supported mobile applications. The dashboard will consolidate organization-wide information while preserving strict role, organization, and branch authorization.

Planned dashboard sections:
- Organization-wide overview of branches, operational status, transaction activity, remittance activity, and key alerts.
- Financial summaries including income/expense and profit/loss indicators, with accounting definitions, reporting currency, selected period, and reconciliation status clearly identified.
- Cashbox and bank-account positions by branch and currency, with clear separation of posted, pending, cached, and unreconciled figures.
- Branch comparison for transaction volumes, currency activity, cash positions, remittance performance, expenses, and approved operational indicators.
- Employee and role activity summaries, approvals awaiting action, attendance/HR indicators where permitted, and security events.
- Customer and agent operational summaries, subject to privacy and field-level access policies.
- Notifications and prioritized alerts for pending approvals, cash discrepancies, expired rates, overdue settlements, synchronization conflicts, backup failures, and security issues.
- Filters for date range, branch, currency, module, and status, with export actions restricted by permissions and recorded in the audit trail.
- Configurable dashboard widgets and saved views, without allowing users to bypass the underlying report or data permissions.
- Responsive layouts suitable for desktop, tablet, Android, and iOS; mobile may show a focused subset of complex analytical views.

Data integrity and access safeguards:
- The primary administrator may view consolidated organization data only within the organization they administer; cross-organization access is prohibited.
- Branch administrators and employees must receive dashboards limited to their assigned branches, records, and granted permissions. The executive dashboard is not a privilege escalation mechanism.
- Every metric must identify its definition, source, reporting currency, time range, and freshness where practical.
- Distinguish authoritative posted ledger totals from provisional, cached, pending-sync, pending-approval, and unreconciled values.
- Do not present unlike currencies as a single total without an explicit, documented conversion and reporting-currency policy.
- Dashboard queries and exports must use server-side authorization, bounded filters, pagination/aggregation, and performance controls; sensitive exports must be audited.
- AI-generated forecasts, anomaly indicators, and recommendations must be visibly distinguished from verified accounting facts and must include assumptions and uncertainty.
- Dashboard data must be read-oriented; any action such as approval, reversal, rate activation, or settlement must open its normal separately authorized workflow with required confirmations and audit events.

Exact KPI definitions, default widgets, refresh intervals, reporting currency rules, mobile widget selection, and dashboard export permissions remain to be validated with exchange operators before implementation.


## Multilingual Experience and Per-User Language Preferences — Product Decision

All NEXORA SARAFI clients (web, Android, and iOS) will support Dari, Pashto, and English. Each user may independently select a preferred interface language without changing other users' settings.

Planned capabilities:
- Provide complete localized navigation, forms, validation messages, notifications, help content, dashboards, and supported reports in Dari, Pashto, and English.
- Store each user's language preference in their profile and apply it across their authenticated web and mobile sessions; allow an authorized user to change their own preference.
- Provide an organization-level default language for new users and unauthenticated screens, while preserving individual user preferences.
- Support right-to-left layout for Dari and Pashto and left-to-right layout for English, including correct mirroring of navigation, forms, tables, icons where appropriate, and mixed-direction text.
- Use Unicode throughout the system and test fonts, search, sorting, input, PDF/Excel exports, and receipt printing for all supported scripts.
- Keep stored domain codes, database identifiers, currency codes, and workflow states language-neutral; translate labels at the presentation layer rather than storing translated values as business data.
- Localize dates, times, numbers, decimal separators, and calendar presentation consistently, while preserving unambiguous machine-readable timestamps and monetary precision in storage.
- Preserve user-entered names, addresses, notes, and document contents as entered; do not silently translate legal names or source documents.
- Allow reports and receipts to select an output language where permitted, independently of the user's interface language, while retaining stable identifiers and original record values.
- Ensure AI text and voice interactions can accept and respond in Dari, Pashto, or English where the selected model/service has been evaluated for that language; disclose limitations and provide text fallback.
- Make language selection available and understandable during onboarding and sign-in, including when no user profile preference exists.

Quality and governance safeguards:
- Maintain reviewed translation catalogs and a terminology glossary for financial, accounting, compliance, and operational terms; avoid machine-only translations for legally consequential wording without review.
- Test RTL/LTR mixed content, identity numbers, phone numbers, currency amounts, punctuation, tables, long labels, accessibility, and screen-reader behavior across web and mobile.
- Do not infer a user's language from sensitive attributes; use explicit user selection or approved organization defaults.
- Keep authorization, calculations, accounting behavior, and business rules identical across languages; localization must not alter the meaning or outcome of an operation.
- Version translations and retain a clear fallback for missing strings; do not expose raw translation keys to end users.

Exact translation ownership/review process, default locale, supported calendar options, terminology glossary, and language-specific AI quality thresholds remain to be finalized before production.


## User Interface Appearance Preferences — Product Decision

NEXORA SARAFI will provide three interface appearance modes across supported web, Android, and iOS clients:

- **Light:** a light color scheme for users who prefer a bright interface.
- **Dark:** a dark color scheme for low-light environments and user preference.
- **System/Automatic:** follow the operating system or browser appearance preference and update when that preference changes, where the platform supports it.

Preference and behavior:
- Each authenticated user can independently choose Light, Dark, or System/Automatic; one user's selection must not change another user's interface.
- Store the selected appearance preference in the user's profile and synchronize it across that user's supported devices when online.
- Use the organization default only as an initial/default preference for users who have not selected their own; define a safe default for unauthenticated screens.
- Apply the selected theme consistently to navigation, dashboards, forms, tables, dialogs, notifications, charts, and supported mobile screens.
- Ensure all themes preserve readable contrast, visible focus states, accessible controls, status distinctions, and legibility of financial figures.
- Do not communicate transaction, approval, risk, or synchronization status through color alone; retain text labels and accessible indicators.
- Respect platform accessibility settings such as reduced motion where relevant; theme changes must not alter business behavior, permissions, calculations, or financial data.
- Provide a consistent theme behavior for generated PDFs and printed receipts: output appearance is selected by document/print templates and must remain legible in monochrome; a user's dark-screen preference must not cause dark ink-heavy receipts by default.
- Test Light, Dark, and System/Automatic on web, Android, and iOS, including RTL Dari/Pashto layouts, charts, dialogs, and mixed-language content.

Exact color tokens, branding rules, chart palettes, contrast targets, and whether organization administrators may set a recommended default remain design-system decisions for the UI design phase.


## Sign-In Screen and Authentication Experience — Product Decision

The NEXORA SARAFI sign-in experience will provide a secure, multilingual entry point for authorized organization users across supported clients.

Planned capabilities:
- Allow sign-in using the user's configured username or email address together with their password.
- Provide an accessible show/hide password control; keep password input masked by default.
- Support the configured two-factor authentication flow, including TOTP verification for accounts where 2FA is enabled or required by organization policy.
- Provide language selection for Dari, Pashto, and English before authentication, with correct RTL/LTR layout.
- Provide Light, Dark, and System/Automatic appearance selection on the sign-in screen, respecting platform support.
- Provide a password-recovery workflow that verifies control of an approved recovery channel and does not disclose whether an account exists; recovery must not bypass 2FA or privileged-account safeguards.
- Display the exchange organization's approved name and logo when the sign-in endpoint is associated with a known organization/tenant. Do not expose private organization data before authentication.
- Support a safe organization-identification step where a deployment serves multiple organizations; do not rely on an untrusted logo/name value as proof of tenant identity.
- Provide clear validation and security messages in all supported languages without revealing sensitive authentication details.
- Include appropriate session/device security, rate limiting, brute-force protections, audit events, and secure handling of authentication errors.
- Ensure sign-in remains usable on supported web and mobile clients, including constrained/offline deployments; clearly explain when authentication requires access to the authoritative local server.
- Do not store passwords in plaintext, log passwords or TOTP codes, or send credentials through insecure channels.

Security and operational safeguards:
- Enforce authentication and authorization on the backend; frontend controls are never a security boundary.
- Use generic failure responses where needed to reduce account enumeration and apply configurable throttling/lockout protections that avoid easy denial-of-service abuse.
- Password reset tokens must be random, short-lived, single-use, and securely stored; recovery actions must be audited.
- 2FA enrollment, reset, recovery-code use, and disabling must require appropriate re-authentication and policy checks.
- Organization branding and tenant selection must be resolved safely and must not permit cross-organization account discovery.
- Exact password policy, recovery channels, session lifetime, lockout thresholds, organization discovery method, and trusted-device policy remain security decisions to validate before implementation.


## Role-Based Dashboard Experience — Product Decision

The main NEXORA SARAFI dashboard will adapt its widgets, summaries, shortcuts, and alerts to the authenticated user's role, branch assignments, and granular permissions.

- The primary organization administrator may see consolidated information for all branches belonging to their organization, including organization-level financial and operational summaries, branch comparisons, approvals, and system alerts, subject to explicit permissions.
- A branch administrator sees only the branch or branches assigned to them and the operational information and management actions permitted within that scope.
- Accountants, cashiers, employees, and custom-role users see dashboards tailored to their granted permissions and assigned responsibilities; no role receives data merely because a widget exists.
- Dashboard cards, charts, search results, quick actions, drill-down pages, and exports must all enforce the same server-side organization, branch, record, and action authorization.
- Users with access to multiple branches may select among their authorized branches; consolidated views are available only when explicitly granted.
- Dashboard layouts may offer configurable widgets and saved personal views, but customization cannot broaden data access or reveal hidden records.
- Show clear freshness and financial status labels, distinguishing posted/authoritative, pending approval, pending synchronization, cached/offline, and unreconciled information.
- Sensitive actions launched from a dashboard must open their normal workflow and require the same permissions, confirmations, approval separation, and audit logging as elsewhere in the application.
- Role or permission changes must take effect on subsequent authorized requests and must not leave sensitive data available through stale client-side dashboard caches.

Dashboard acceptance tests must verify organization isolation, branch isolation, custom-role permissions, multi-branch assignments, exports, cached/offline behavior, and access revocation. Exact widgets and KPI visibility remain configurable by role and organization policy.


## Audit Trail and User Activity History — Product Decision

NEXORA SARAFI will maintain a secure, tamper-evident audit trail for important security, administrative, operational, and financial activities.

Events to record include, as applicable:
- Authentication and account security events, including sign-in success/failure, 2FA enrollment and recovery, session/device changes, and password recovery.
- Creation and permitted changes to customers, identity/KYC records, agents, suppliers, contracts, assets, expenses, budgets, and other business records.
- Financial transaction lifecycle events, including creation, submission, approval, rejection, posting, reversal, cancellation, and reconciliation.
- Currency-rate creation, amendment before approval, approval, publication, expiry, and branch override.
- Cashbox opening/closing, cash counts, cash movements, transfers, discrepancies, and approvals.
- Remittance creation, approval, payout/collection, settlement, cancellation, and reconciliation.
- Accounting journal creation, posting, reversal, period closing, and controlled adjustments.
- User, role, permission, branch membership, organization setting, and security-policy changes.
- Document upload, viewing, download, replacement, and authorized deletion for sensitive records.
- Report generation/export, backup/restore operations, synchronization acceptance/rejection/conflicts, and privileged administrative actions.

Each audit event should capture the relevant actor (user or system/service identity), organization and branch scope, event type/action, target record reference, timestamp, outcome, and correlation/operation identifier. Where appropriate, capture device/server identity, source context, approval/reason details, and a carefully minimized before/after change summary.

Integrity and access safeguards:
- Audit records must be append-only for ordinary application users and must not be editable or deletable through normal business interfaces.
- Protect audit storage against tampering, unauthorized access, and accidental loss; evaluate cryptographic integrity chaining/signing and restricted separate storage as defense in depth.
- Restrict audit viewing and export to explicitly authorized roles, with sensitive fields masked according to permission and privacy policy.
- Record access to audit logs and audit exports themselves where appropriate.
- Never record passwords, TOTP values, recovery codes, session tokens, API secrets, or full payment/security credentials. Avoid copying full identity documents or unnecessary sensitive personal data into audit events.
- Ensure audit events are committed reliably with the relevant business operation where required; failed financial posting must not create a misleading success event.
- Support filtering and review by date/time, actor, branch, event category, target record, and outcome, subject to authorization.
- Preserve audit history across offline synchronization, retries, and conflict resolution using unique event/operation identifiers; prevent duplicate audit entries from retries.
- Define retention, archival, legal hold, export, and secure disposal rules according to applicable legal and operational requirements.

Audit logs are evidence of system activity, not a substitute for accounting ledgers or transaction records. Exact event taxonomy, retention periods, integrity technology, and administrator access policy must be finalized and validated before production.

## In-App Help and Learning Center — Product Decision

NEXORA SARAFI will include an integrated help and learning center across the web, Android, and iOS clients.

Planned capabilities:
- Provide searchable help articles, step-by-step guides, frequently asked questions, troubleshooting instructions, and curated video tutorials.
- Localize help content in Dari, Pashto, and English, with correct RTL/LTR presentation and a clear fallback when a translation is unavailable.
- Organize content by application module and user task, including sign-in, customers/KYC, currency rates, transactions, cashboxes, remittances, accounting, reports, synchronization, backup, and security.
- Offer contextual help links from relevant screens and forms so users can open guidance related to the task they are performing.
- Filter or recommend help content according to the user's role, branch scope, and permissions; help content must not reveal restricted business information or administrative procedures to unauthorized users.
- Support text, diagrams, screenshots, and video where useful, with captions/transcripts for video and accessible alternatives for visual instructions.
- Make essential help articles available offline by allowing authorized clients to cache published content and clearly identify cached content and its last update.
- Provide content versioning, publication status, review/approval workflow, ownership, update timestamps, and a way for users to report outdated or unclear guidance.
- Allow authorized administrators or designated content managers to maintain organization-specific guidance without changing the core system's security or financial rules.
- Keep tutorials and help instructions consistent with the actual application version and configured features; clearly label optional or unavailable features.
- Provide a support/contact route where enabled by the organization, without exposing private customer records or credentials in support requests.

Security and quality safeguards:
- Treat all help-center content as instructional material, not as a mechanism to grant permissions or bypass approval workflows.
- Never instruct users to share passwords, TOTP codes, recovery codes, API secrets, or unredacted identity documents through support channels.
- Review legally or financially consequential guidance before publication and include applicable version/effective-date information.
- Apply normal authentication, authorization, privacy, and audit rules to administrative content management and support records.
- Test search, language switching, RTL/LTR layout, offline access, accessibility, and content-version behavior on web, Android, and iOS.

Exact content ownership, support channels, video hosting/storage, offline cache limits, and review/publishing roles remain to be finalized during the help-center design phase.

## Device Registration and Session Management — Product Decision

NEXORA SARAFI will provide device registration and session/device management across web, Android, and iOS clients.

Planned capabilities:
- Allow users to view their currently registered or recently active devices and associated sessions, including device/platform label, last activity, registration time, and session status where available.
- Support organization-configurable device approval policies, including whether new devices require approval before accessing protected business functions.
- Allow authorized organization administrators to review registered devices within their organization and approve, suspend, or revoke device access according to their permissions.
- Allow users to sign out or revoke their own individual sessions and, subject to policy, request removal of a device they no longer use.
- Provide a controlled lost/stolen-device response so an authorized administrator can revoke the affected device's sessions and credentials without disabling unrelated users or devices.
- Use secure, revocable session and device credentials; rotate refresh credentials where applicable and protect them using platform-appropriate secure storage.
- Require re-authentication and, where policy requires, 2FA for sensitive actions such as approving a new device, changing device policy, or revoking privileged sessions.
- Notify the user and/or authorized administrators about new-device registration, approval, rejection, and suspicious device/session events, subject to notification preferences and security policy.
- Apply device limits only when configured by the organization; provide clear handling when a user reaches a configured limit.
- Support offline operation only within explicitly issued, time-bounded local authorization. Revocation must take effect when the device next reaches the authoritative server; offline clients must not claim that a remote revocation has already been received.
- Preserve audit records for device registration, approval, rejection, session creation, revocation, policy changes, and relevant security events.

Security and privacy safeguards:
- Enforce device/session authorization on the backend; hiding a device or action in the interface is not a security control.
- Never use a device fingerprint as the sole proof of identity. Device identifiers should be privacy-conscious, revocable, and limited to the security purpose.
- Do not store passwords, TOTP codes, recovery codes, or long-lived secrets in ordinary device metadata or logs.
- Encrypt sensitive local application data and use platform secure storage for mobile credentials where available.
- Restrict administrators to devices and sessions within their organization and authorized scope; branch administrators must not gain organization-wide control unless explicitly granted.
- Record administrator actions and provide clear status for pending approval, active, suspended, revoked, and offline/unconfirmed devices.
- Define session lifetime, inactivity timeout, trusted-device policy, device approval requirements, maximum device counts, and emergency revocation procedures before production.

Exact device metadata, approval defaults, retention periods, and offline authorization duration remain to be finalized during security design and validated across supported platforms.

## Authentication Abuse Protection and Suspicious Sign-In Alerts — Product Decision

NEXORA SARAFI will provide configurable protections against password guessing, credential stuffing, and suspicious authentication activity.

Planned capabilities:
- Apply server-side rate limits to sign-in, password recovery, 2FA verification, and other sensitive authentication endpoints.
- Use progressive delays and configurable temporary throttling or lockouts after repeated failed attempts; thresholds and durations must be configurable and risk-based rather than hard-coded.
- Avoid account enumeration by using appropriately generic authentication and recovery responses.
- Track security-relevant signals such as repeated failures, unusual session patterns, new-device sign-ins, and other risk indicators using privacy-minimized metadata.
- Generate in-app security alerts for authorized administrators/security roles and, where configured, notify the affected user about relevant sign-in events.
- Provide administrators with a protected view of security events, including time, account reference, event category, outcome, and risk reason, without unnecessarily exposing sensitive personal or network data.
- Support configurable escalation for repeated or high-risk events, including requiring additional verification or temporarily suspending a session/device pending review.
- Provide a secure account recovery and unlock process with identity verification, appropriate 2FA safeguards, and audit logging.
- Ensure security alerts remain useful in offline deployments: queue local events safely and clearly identify when an alert has not yet synchronized to the authoritative server.

Security and availability safeguards:
- Enforce all throttling, lockout, and risk decisions on the backend; frontend-only controls are insufficient.
- Prevent attackers from easily locking out another user's account through repeated attempts; prefer progressive throttling, risk-based challenges, and carefully scoped temporary restrictions.
- Do not disclose exact detection thresholds or internal risk rules in user-facing error messages.
- Never log passwords, TOTP values, recovery codes, session tokens, or other authentication secrets.
- Restrict security-event access to explicitly authorized roles and audit sensitive viewing/export actions.
- Use trusted time sources where available, protect event integrity, and deduplicate events during offline synchronization.
- Define retention, alert delivery channels, escalation rules, false-positive handling, and emergency administrator procedures before production.

Exact rate limits, lockout durations, risk scoring, alert recipients, and recovery verification methods remain configurable security decisions to validate during implementation and security review.

## Enhanced Backup, Pre-Change Snapshots, and Point-in-Time Recovery — Product Decision

NEXORA SARAFI will extend its backup and disaster-recovery design with protected pre-change snapshots and recovery to a selected point in time where the database and deployment topology support it.

Planned capabilities:
- Retain the previously defined scheduled daily, weekly, and monthly backups, plus authorized manual backups.
- Support configurable pre-change backups or snapshots before designated high-impact operations, such as approved schema migrations, major version upgrades, bulk data imports, and controlled administrative changes.
- Define which operations require a pre-change snapshot, who may initiate or bypass it, and what happens if the snapshot fails; critical changes should be blocked when required protection is unavailable.
- Provide point-in-time recovery where technically supported, using consistent base backups and database transaction logs/WAL or equivalent mechanisms. Clearly distinguish this from restoring an ordinary periodic backup.
- Allow authorized administrators to select a verified recovery point, review its timestamp and scope, and perform a controlled restore with integrity checks and an explicit confirmation workflow.
- Preserve backup manifests, checksums, creation status, database/schema version, encryption metadata, and restore-test results.
- Support retention tiers and configurable retention periods, with protection against unauthorized alteration or premature deletion of backup sets.
- Support local backup operation while offline and optional encrypted off-site/cloud replication when connectivity is available.
- Document recovery procedures for shared organization servers and independent branch servers, including how restored branch data is reconciled with the authoritative organization state.
- Provide regular automated restore tests in an isolated environment where feasible; a successful backup job alone must not be treated as proof that recovery will work.
- Display backup age, last successful completion, integrity status, replication status, and last restore-test result to authorized administrators.

Safety, integrity, and operational safeguards:
- Financially consistent backups must not capture partially committed transactions or unbalanced ledger state.
- A restore must never silently overwrite newer authoritative financial records. Recovery planning must account for operations created after the selected recovery point and require controlled reconciliation before normal posting resumes.
- Point-in-time recovery is a database/deployment capability, not a promise that every offline device or every branch topology can be rewound independently without consequences.
- Encrypt backups in transit and at rest, protect keys separately from backup storage, and restrict restore privileges more tightly than ordinary backup viewing.
- Record backup creation, verification, export, retention/deletion, restore initiation, restore completion/failure, and post-restore reconciliation in the audit trail.
- Define RPO/RTO targets, snapshot triggers, transaction-log retention, storage capacity, key custody, and disaster-recovery responsibilities before production.

Exact pre-change triggers, recovery-point granularity, retention periods, RPO/RTO targets, and branch reconciliation procedures remain to be validated through deployment-specific disaster-recovery design and restore testing.

## Centralized Error, Diagnostics, and Incident Management — Product Decision

NEXORA SARAFI will provide a protected diagnostics and incident-management center for application, infrastructure, database, connectivity, and synchronization issues across web, Android, iOS, local servers, and optional cloud services.

Planned capabilities:
- Capture structured application errors and operational incidents, including unexpected failures, API errors, database availability/consistency problems, server health issues, connectivity loss, synchronization failures, backup/restore failures, and supported mobile-client errors.
- Assign each event a unique correlation/incident identifier and capture relevant timestamp, application version, component, environment, severity, outcome, and sanitized technical context.
- Group repeated events into incidents, identify frequency and affected components, and track status such as new, acknowledged, investigating, mitigated, resolved, and closed.
- Provide authorized administrators with searchable, filterable diagnostic views by date, severity, component, branch/server, application version, incident status, and correlation ID.
- Display service health indicators for local server, database, API, storage, backup, synchronization queues, and configured integrations.
- Support diagnostic bundles for authorized support workflows, with preview and redaction before export or sharing.
- Queue diagnostic events safely during offline periods and synchronize them later with deduplication and clear local/pending/synchronized status.
- Provide configurable in-app alerts for critical incidents and recurring failures, scoped to the organization and relevant administrators.
- Allow authorized operators to add investigation notes, assign incident ownership, record remediation steps, and link related audit events or support tickets.
- Track application/client versions and deployment changes to help correlate incidents with releases or configuration changes.
- Provide user-friendly error messages in Dari, Pashto, and English while keeping technical diagnostic details available only to authorized support/administrative roles.

Security, privacy, and reliability safeguards:
- Never expose stack traces, SQL statements, filesystem paths, server secrets, access tokens, passwords, TOTP values, recovery codes, or sensitive configuration to ordinary users.
- Redact or minimize customer identity data, Tazkira details, financial records, and other personal information in logs and diagnostic exports by default.
- Enforce organization, branch, role, and field-level authorization for viewing, annotating, exporting, and resolving incidents.
- Protect diagnostic storage from tampering and unauthorized access; record privileged access, exports, configuration changes, and incident actions in the audit trail.
- Apply retention limits, secure transport/storage, access controls, and bounded log sizes/rotation to avoid uncontrolled storage growth.
- Ensure diagnostic logging does not block financial posting or compromise transaction atomicity; logging failures must not create misleading financial success/failure states.
- Treat all client-provided diagnostic data as untrusted input and validate it before storage or display.
- Separate operational diagnostics from the authoritative financial ledger and immutable business audit trail.
- Define severity levels, alert escalation, retention, support access, telemetry opt-in, and incident response procedures before production.

Exact monitoring technology, log retention, remote telemetry policy, support workflow, and severity/alert thresholds remain to be finalized during operations and security design.

## Global Smart Search — Product Decision

NEXORA SARAFI will provide a unified search experience across the web, Android, and iOS applications. It will help each user quickly locate records they are authorized to access, without weakening organization, branch, role, or record-level permissions.

Supported searchable record types include:
- Customers and their permitted profile fields.
- Transactions, remittances, receipts, and related references.
- Employees, users, branches, and agents/representatives.
- Documents and attachments, including permitted KYC document metadata.
- Cashboxes, accounts, suppliers, contracts, assets, expenses, and other operational records as the relevant modules become available.

Search behavior and user experience:
- A single global search entry point with categorized results and clear record-type labels.
- Search by supported identifiers and fields, such as customer name, phone number where permitted, transaction/reference number, receipt number, remittance code, employee name, branch name, and document title.
- Filters for record type, branch (only where authorized), date range, status, currency, and other relevant metadata.
- Recent searches and recently opened records stored with appropriate privacy controls; users can clear their own search history.
- Keyboard-friendly web search and mobile-friendly search with optional barcode/QR scan entry points where supported.
- Multilingual interface in Dari, Pashto, and English, with sensible matching for localized text and RTL/LTR layouts.
- Results show only the minimum necessary preview fields; opening a result rechecks authorization on the server.
- Clear empty, loading, offline, partial, and unavailable states; show when results are from local cache and may be stale.
- Offline search is limited to records already cached and authorized on that device; it must not imply that the local result is current or authoritative.

Security, privacy, and performance safeguards:
- Enforce tenant, organization, branch, role, and record-level permissions on the server for every query and result; never rely on hiding results only in the user interface.
- Apply the same authorization rules to autocomplete, counts, filters, snippets, exports, and search suggestions to prevent metadata leakage.
- Do not expose Tazkira numbers/images, credentials, secrets, or sensitive financial/customer details in autocomplete or result snippets unless explicitly authorized and necessary.
- Normalize and validate query input, use parameterized database access, rate-limit abusive queries, and audit sensitive searches and document access according to policy.
- Keep search indexes scoped by organization and access policy; revalidate permissions when opening records and after role or branch access changes.
- Search indexing must not become an authoritative source of financial truth; financial records remain governed by the ledger and transaction lifecycle.
- Define indexing technology, ranking, typo tolerance, retention of search history, and offline indexing boundaries during implementation and security design.

## Multi-Currency and Currency Configuration — Product Decision

NEXORA SARAFI will support multiple currencies used in Afghanistan and international exchange operations. Initial examples include Afghan Afghani (AFN), United States Dollar (USD), Euro (EUR), Pakistani Rupee (PKR), and Iranian Rial (IRR). The currency catalog must be configurable and must not be limited to this initial list.

Currency master data:
- Maintain ISO 4217 currency code where one exists, localized names, symbols, display formats, and active/inactive status.
- Support organization-configured additional or legacy currency units where operationally required, with explicit identifiers and validation to avoid confusing them with official ISO currencies.
- Configure minor-unit precision/decimal places per currency; do not assume all currencies use two decimal places.
- Define rounding mode and rounding rules explicitly for calculations, display, cash handling, fees, and accounting postings.
- Support localized number formatting, digit grouping, decimal separators, currency placement, and Dari/Pashto/English labels.
- Preserve the original currency and amount on every financial record; never silently rewrite historical amounts when currency metadata changes.

Exchange rates and conversion:
- Support separately configured buy and sell rates, effective dates/times, source, author, approval status, and full rate history.
- Support organization defaults and optional branch-specific overrides with permission and approval controls.
- Define the rate direction and base/quote currency explicitly to prevent inverse-rate ambiguity.
- Store the exact rate snapshot and calculation/rounding metadata used by each transaction so historical results remain reproducible.
- AI may analyze and suggest rates, but only an authorized human may approve and activate them.
- Offline rate use must respect configured validity windows and clearly mark stale or expired rates; final posting rules remain controlled by the authoritative server.

Multi-currency accounting and cash:
- Maintain balances separately by currency for cashboxes, bank accounts, agent settlements, customer balances, and relevant general-ledger accounts.
- Record both transaction currency and functional/reporting currency where applicable, with explicit conversion basis and rate snapshot.
- Support realized and unrealized foreign-exchange gain/loss accounting through configurable, reviewed accounting policies.
- Prevent adding unlike currency amounts directly; every conversion must be explicit and traceable.
- Transfers between currencies must create linked, auditable legs and must be atomic where posted to the ledger.
- Reconciliation, trial balance, financial statements, and management reports must distinguish currency-native balances from converted reporting totals.
- Define the organization's functional currency and reporting currency, including consolidated reporting rules across branches.

Data integrity and compliance safeguards:
- Use fixed-precision decimal arithmetic for all monetary amounts and rates; never use binary floating-point for financial calculations.
- Validate amount precision, rate precision, minimum/maximum values, and rounding at the backend boundary.
- Do not allow edits to posted financial entries; corrections must use controlled reversal/adjustment entries.
- Version currency metadata and rate configurations so historic records remain interpretable.
- Apply permissions, approval workflows, audit trails, idempotency, and offline synchronization protections to currency changes and conversions.
- Confirm supported currency codes, local cash-denomination practices, and applicable regulatory/accounting requirements during domain validation before production.

## Internal Support and Customer Service Center — Product Decision

NEXORA SARAFI will include an in-app support center for employees and authorized users of each exchange organization. It will let users submit problems, service requests, and suggestions, and let authorized support staff and administrators manage them through a traceable workflow.

Ticket types and content:
- Categories include technical issue, account/access request, data or synchronization issue, how-to question, feature request, and general suggestion.
- Each ticket has a unique reference, subject, description, category, priority, status, creation/update timestamps, requester, and authorized organization/branch context.
- Users may attach permitted screenshots, documents, or diagnostic references; uploads must pass file validation and malware scanning and follow private-document access rules.
- Users can view their own tickets and permitted replies; managers can view only tickets within their assigned support scope.
- Support staff can request clarification, add internal notes, assign ownership, set priority, link related incidents, and record resolution details.
- Workflow statuses include new, open, waiting for user, in progress, escalated, resolved, and closed, with controlled reopening and status history.
- Support service targets and escalation rules may be configured by category and severity; targets must be visible and must not be presented as guaranteed response times unless staffed and approved.
- Users receive in-app notifications when ticket status changes or a response is added; optional email or push channels require separate configuration and privacy review.
- Provide searchable FAQs and contextual help links so users can find existing guidance before submitting a new request.
- Support Dari, Pashto, and English for the interface, ticket categories, templates, and responses.

Administration and reporting:
- Provide queues, assignment, filters, tags, saved views, and workload dashboards for authorized support teams.
- Track first response, resolution duration, reopen rate, ticket volume, category trends, and user feedback, subject to privacy and role permissions.
- Allow organization administrators to manage internal support scope for their own organization, while platform-level support access is separately permissioned and audited.
- Provide export only to authorized roles, with sensitive fields minimized and export actions audited.

Security and privacy:
- Enforce strict tenant and role boundaries; one organization's support personnel must never see another organization's tickets or attachments.
- Distinguish public replies visible to the requester from private internal notes.
- Do not request passwords, OTPs, recovery codes, private keys, or unnecessary Tazkira/customer financial information in ticket text or attachments.
- Sanitize attachments and diagnostic references; redact secrets and sensitive personal/financial data from diagnostic context before linking it to tickets.
- Audit ticket viewing where sensitive, assignment, permission changes, exports, attachment access, and status transitions.
- Define retention, deletion/legal-hold, support access approval, and escalation policies before production.
- Support workflows must not provide a bypass for financial approvals, access controls, or transaction authorization.

The distinction between platform support for NEXORA itself and each exchange organization's internal IT/helpdesk support must remain explicit in permissions, data ownership, and operational design.

## Subscription, Licensing, and Entitlement Management — Critical Product Decision

NEXORA SARAFI will include a secure subscription and license-management platform for exchange organizations. Each organization receives its own license and subscription entitlement profile. Licensing must support both centrally managed cloud deployments and customer-operated local/offline deployments.

### Subscription plans and entitlements
- Define configurable plans/packages (for example Basic, Professional, Enterprise, or custom plans) without hard-coding commercial names or prices into application logic.
- Each plan may define allowed modules/features, maximum active users, branch limits if commercially configured, registered device limits if configured, storage/backup quotas, AI capabilities, support level, and other product entitlements.
- Allow organization-specific custom entitlements, trial periods, promotional periods, grace periods, add-ons, and negotiated contracts, all with effective dates and audit history.
- Support monthly, quarterly, annual, and custom billing periods; configurable currencies, prices, discounts, taxes/fees where applicable, and renewal dates.
- Maintain immutable subscription history: plan changes, upgrades/downgrades, renewals, suspensions, cancellations, payment records, invoices/receipts, and administrative adjustments.
- Clearly distinguish subscription status from payment status and license-validation status; examples include trial, active, past due, grace period, suspended, expired, cancelled, and pending verification.
- Provide authorized organization administrators with a portal showing current plan, enabled features, user/device usage, billing period, renewal/expiry date, invoices, and renewal instructions.
- Provide platform administrators with tools to create organizations, issue/revoke licenses, assign plans, adjust entitlements, record payments, apply approved discounts, and review subscription history.

### Secure license issuance and validation
- Issue a unique organization license identifier and a cryptographically signed license entitlement document/token.
- Use asymmetric digital signatures: the issuing service retains the private signing key in protected server-side key management; deployed clients/local servers contain only the public verification key.
- License claims should include organization/license identifiers, plan and entitlement limits, issue/activation/expiry times, deployment binding where appropriate, token version, and key identifier.
- Support secure activation, renewal, entitlement updates, key rotation, revocation lists, and recovery/re-issuance procedures.
- Bind licenses to the organization and authorized deployment instance using carefully designed enrollment; do not rely solely on easily changed hardware fingerprints as identity proof.
- Never embed private signing keys, shared master secrets, or payment-provider secrets in web/mobile application bundles or customer-distributed clients.
- Validate entitlement-sensitive actions on the authoritative backend/local license service, not merely by hiding user-interface controls.
- Provide an auditable administrative override process with reason, scope, expiry, and approval for exceptional cases.

### Offline-first licensing and continuity
- Support signed offline license files or cached signed entitlements that can be verified locally without internet access.
- Define configurable offline validation/lease periods and renewal check intervals; show administrators the last successful validation and next required check.
- Provide a configurable grace period for temporary internet outages or delayed renewal processing, with clear warnings before expiry.
- During an outage, preserve access to existing organizational records and essential operational/read-only functions according to the organization's configured continuity policy.
- Do not abruptly lock users out of financial records, block data export needed for recovery, or delete/alter customer data because a subscription expires.
- Expired or suspended entitlements may restrict new premium operations/modules according to policy, but must preserve safe access to historical records, audit trails, invoices, and data export/backup needed for continuity and legal obligations.
- Define safe behavior for devices and branch servers that remain offline beyond the permitted lease; do not trust client clock alone, and detect suspicious clock rollback using signed server time checkpoints and tamper-evident records.
- Synchronize license changes idempotently and resolve conflicting entitlement versions through authoritative signed versioning, never last-write-wins.

### Usage limits and enforcement
- Track active users, registered devices, branches, enabled modules, and other plan-defined quotas with clear usage dashboards.
- Define what counts toward each limit (for example active versus invited users) and how deactivation, temporary suspension, and reassignment work.
- Warn before reaching limits; support authorized upgrade requests and controlled grace behavior rather than surprising users with abrupt failures.
- Enforce limits consistently across web, Android, iOS, APIs, local servers, and offline workflows.
- Never allow a quota or subscription restriction to corrupt a posted transaction, break ledger integrity, or prevent authorized backup/restore and access to historical financial data.

### Billing, payments, and administration
- Support manual/offline payment recording with reference, date, amount, currency, payer, receiving method, evidence/receipt, recorder, and approval where required.
- Keep payment gateway integrations optional and provider-abstracted; do not assume any specific Afghan banking or payment API is available.
- Reconcile payments with invoices and subscriptions; detect duplicate references and prevent duplicate renewal application.
- Provide invoices, receipts, renewal reminders, overdue notices, and downloadable statements in supported languages.
- Separate platform-level subscription administration from each exchange organization's internal financial accounting; subscription revenue accounting must be handled by the platform operator's own authorized process.
- Apply role-based access, dual approval for sensitive license/payment adjustments, and append-only audit events for issue, renewal, suspension, revocation, plan changes, payment updates, and overrides.

### Security, privacy, and resilience
- Protect license tokens against forgery, replay, downgrade, and unauthorized transfer; use versioning, key identifiers, signature verification, and revocation/update mechanisms.
- Minimize personal/device data collected for activation; publish transparent device-binding and telemetry policies.
- Encrypt license/payment records in transit and at rest; never store card security codes, banking passwords, PINs, or OTPs.
- Rate-limit activation and renewal endpoints and monitor anomalous activation attempts without exposing secrets in logs.
- Test key compromise response, signing-key rotation, server outage, long offline periods, clock rollback, restore to a new server, and organization migration.
- Document the distinction between license expiry, subscription expiry, payment delinquency, and security revocation; each must have a defined, user-visible operational effect.
- Define commercial prices, plan names, limits, local tax treatment, payment methods, contractual terms, and applicable legal requirements separately before launch.

This licensing design is critical: subscription enforcement must never compromise customer data ownership, financial ledger correctness, auditability, or safe business continuity.

## NEXORA Platform Owner and Central Operations Console — Product Decision

NEXORA SARAFI will provide a separate, highly secured central administration console for the NEXORA platform owner and authorized platform operations team. This console is distinct from each exchange organization's own administration dashboard and must not grant platform staff unrestricted access to customer financial or identity data.

### Organization and tenant lifecycle
- View and manage registered exchange organizations, onboarding status, verification status, deployment model, configured branches, and organization-level service health.
- Create, activate, suspend, archive, or deactivate tenant access through controlled workflows with reason codes, authorization, and audit history.
- Maintain organization contact and subscription administration metadata with strict access boundaries.
- Support organization onboarding, license activation, deployment enrollment, migration, and controlled offboarding/export processes.
- Display tenant-level usage and health summaries without exposing unnecessary transaction, customer, or Tazkira details.

### Subscription, license, and billing operations
- View subscription plan, entitlements, license state, expiry, grace period, usage limits, renewals, invoices, payment records, and outstanding balances.
- Issue, renew, update, suspend, revoke, and re-issue signed licenses through the licensing service and controlled approval workflows.
- Manage plan catalog, configurable pricing, add-ons, trials, discounts, and organization-specific agreements with effective dates and audit history.
- Record and reconcile manual payments; integrate optional payment providers only through approved provider abstractions.
- Track subscription revenue and billing operational metrics, separately from customer exchange organizations' financial ledgers.
- Require dual control or elevated approval for high-impact actions such as license revocation, large discounts, payment adjustments, and tenant suspension.

### Platform support and incident operations
- View platform support tickets, assign authorized support agents, manage escalation, and monitor response/resolution metrics.
- View aggregated application health, incident counts, server availability, API health, database/storage status, backup status, and synchronization health.
- Investigate diagnostic events using sanitized metadata and correlation IDs; access sensitive diagnostic bundles only with explicit permission and audited justification.
- Maintain incident ownership, notes, remediation history, and links to releases or operational changes.
- Send platform-wide or tenant-scoped service notices with approval, localization, and delivery/audit status.

### Usage analytics and operational reporting
- Provide aggregated dashboards for registered organizations, active subscriptions, plan distribution, renewals, payment collection, active users/devices, enabled modules, support volume, and service health.
- Support time-range filters, trend analysis, export controls, and role-scoped reporting.
- Distinguish live, delayed, cached, offline-reported, and reconciled telemetry; never present stale/offline data as live.
- Minimize collected telemetry and avoid central collection of customer transaction contents unless a separately approved, lawful, necessary support process requires narrowly scoped access.

### Platform configuration and release management
- Manage platform-wide feature availability, plan entitlements, maintenance notices, supported client versions, and staged rollout policies.
- Track deployments, release versions, migration status, and compatibility across web, Android, iOS, and customer-operated local servers.
- Provide maintenance windows and controlled operational announcements.
- Ensure feature flags and platform configuration cannot bypass tenant authorization or financial approval rules.

### Access control and separation of duties
- Use dedicated platform roles such as platform owner, subscription manager, billing operator, support agent, security operator, and read-only auditor, with granular permissions.
- Enforce strong authentication, mandatory MFA for privileged roles, short-lived sessions, device/session controls, and step-up authentication for sensitive actions.
- Apply least privilege and separation of duties; no single support or billing role receives unrestricted access by default.
- Customer organization administrators retain control over their own users, branches, and business records; platform staff cannot silently assume tenant administrator identity.
- Any exceptional, time-limited support access to tenant data requires a documented reason, customer authorization where applicable, explicit scope, expiry, and immutable audit trail.

### Security, privacy, and resilience
- Isolate platform control-plane data from tenant operational databases and ledgers.
- Record all privileged actions, access grants, tenant lifecycle changes, exports, license changes, billing adjustments, and configuration changes in tamper-evident audit records.
- Protect administrative APIs with server-side authorization, rate limits, input validation, and monitoring.
- Never expose passwords, TOTP seeds, recovery codes, private signing keys, payment credentials, or unredacted secrets in the console or logs.
- Provide secure break-glass procedures with time limits, alerts, approvals, and post-incident review.
- Design for central service outages: customer local deployments must continue under their valid offline entitlements and continuity policy; central console availability must not be a single point of failure for local financial operations.
- Define data residency, privacy notices, support access policy, retention, incident response, and legal obligations before production.

The central console is the NEXORA platform control plane; it must remain logically and operationally separate from exchange organizations' day-to-day financial management systems.


## Official NEXORA Website and Public Marketing Portal — Product Decision

NEXORA SARAFI will have a separate public-facing website to introduce the product, explain its capabilities, support prospective exchange organizations, and provide approved routes into registration, sales, and trial requests. The public website is distinct from the authenticated exchange-management application and the private platform-owner console.

### Public pages and content
- Home page with a clear product overview, value proposition, and calls to action.
- Product/features pages describing exchange operations, accounting, branches, customers/KYC, remittances, offline-first operation, mobile apps, reporting, and AI assistance accurately.
- Subscription and pricing page showing only approved, current plans, included entitlements, billing periods, and clearly stated conditions; do not publish unapproved prices or promises.
- About NEXORA, contact, frequently asked questions, help/resources, privacy notice, terms of service, and other legally required notices.
- Security and data-protection page explaining tenant isolation, offline continuity, backups, access controls, and customer data ownership without disclosing exploitable implementation details.
- Product screenshots, demonstrations, and videos using synthetic/demo data only; never expose real customer records, Tazkira images, or financial information.
- Dari, Pashto, and English localization with correct RTL/LTR layout, accessible design, responsive behavior, and localized metadata.

### Prospect registration and sales workflow
- Provide inquiry, contact-sales, and request-a-demo forms with validation, consent notices, spam/rate-limit protection, and minimal data collection.
- Support a request for a trial or onboarding; clearly distinguish a request from an automatically activated organization, subscription, or license.
- New organization registration must pass a controlled onboarding and verification workflow before production access is granted.
- Avoid collecting passwords, OTPs, recovery codes, payment secrets, or unnecessary identity/financial documents through public forms.
- Route submissions to authorized sales/onboarding staff, track status and follow-up history, and apply retention/deletion rules.
- Email, messaging, CRM, analytics, and payment integrations remain optional, provider-abstracted, and subject to privacy/security review and explicit configuration.

### Architecture, security, and separation
- Keep the public website, authenticated product application, and central platform administration console as separate security surfaces with distinct routes, session policies, roles, and deployment controls.
- Public pages must not expose tenant data, internal diagnostics, license signing material, administrative APIs, or private application endpoints.
- Enforce server-side validation, CSRF protections where applicable, secure headers, TLS, content security policy, abuse prevention, dependency updates, and security monitoring.
- Protect form submissions and uploaded media; default to no public file uploads unless a defined business need and secure processing pipeline exist.
- Use privacy-respecting analytics with documented consent and data minimization; do not collect customer financial or identity data for marketing analytics.
- Keep public content manageable through a permission-controlled publishing workflow, version history, review/approval, and audit records.
- Ensure marketing claims about AI, offline capability, security, legal compliance, integrations, and availability match implemented and tested product behavior. Do not claim regulatory certification or guaranteed uptime without evidence.

### Operations and quality
- Support responsive desktop, tablet, and mobile layouts and performance-conscious assets.
- Provide SEO metadata, sitemap, robots policy, accessible navigation, and localized search snippets.
- Monitor website availability, form delivery, errors, and abuse without mixing public-site telemetry with tenant financial data.
- Define ownership for content updates, pricing approval, legal review, accessibility, localization review, and incident response before launch.

The public website is a marketing and onboarding entry point; it must never become an alternate path around authentication, tenant isolation, licensing, or platform administration controls.


## Controlled Central Updates and Release Management — Product Decision

NEXORA SARAFI will provide a controlled release and update system for the web application, Android and iOS apps, backend services, and customer-operated local/branch servers. Updates must preserve financial integrity, offline continuity, tenant isolation, and recoverability.

### Release channels and compatibility
- Maintain versioned releases with release notes, build identifiers, supported platform versions, security advisories, and compatibility metadata.
- Support development, testing/staging, pilot, and stable/production channels; organizations may opt into pilot releases only through explicit administrator configuration.
- Publish signed release manifests and verify artifact integrity and authenticity before installation.
- Use platform-appropriate distribution: web/server deployment packages, Android distribution channels, and Apple-approved iOS distribution mechanisms; do not assume silent installation is permitted by mobile platform policies.
- Track minimum/maximum compatible client, API, database schema, and local-server versions; provide clear upgrade-required and unsupported-version notices.
- Separate feature flags and entitlement controls from release installation; a feature flag must not bypass authorization or licensing rules.

### Safe rollout and approval
- Support staged rollouts by environment, organization cohort, branch/server group, and percentage where appropriate.
- Provide maintenance windows, pre-release checks, health checks, deployment status, progress reporting, and administrator notifications.
- Require authorized approval for production releases and high-impact migrations; support emergency security releases with documented break-glass controls.
- Schedule updates for branch servers according to connectivity and operational windows; queue approved packages for later installation when offline.
- Do not treat a downloaded update as installed or successful until verification and post-deployment health checks complete.

### Database migrations and financial safety
- Require a verified, restorable backup or snapshot before any risky schema migration or upgrade that changes persistent data.
- Use backward-compatible expand/migrate/contract patterns where practical, with explicit migration ordering and version tracking.
- Prevent an upgrade from running during an unsafe financial posting state; use transactional migrations and maintenance/readiness gates as appropriate.
- Never rewrite, discard, or silently transform posted financial transactions, journal entries, audit history, identity documents, or customer records.
- Validate schema, constraints, critical balances, ledger invariants, file references, and sync queues after migration; reconcile before declaring success.
- Test migrations against representative copies and supported upgrade paths before production release.

### Rollback and recovery
- Maintain a documented rollback strategy for application binaries, configuration, and database changes; database rollback must not be assumed safe after irreversible migrations or new writes.
- Prefer forward-fix or restore-and-reconcile procedures when reversing a schema migration could lose committed data.
- Preserve backups, migration logs, release manifests, and deployment audit events for incident investigation.
- Provide controlled recovery steps for interrupted downloads, partial installations, failed migrations, server power loss, and incompatible client versions.
- Ensure a failed central release does not disable otherwise valid offline branch operations or corrupt pending synchronization queues.

### Security and operational controls
- Sign update manifests and packages; protect signing keys in restricted server-side key management and support key rotation/revocation.
- Use TLS, least-privilege deployment credentials, artifact access controls, checksum/signature verification, and replay/downgrade protection.
- Never distribute production secrets inside client bundles or update packages.
- Record who approved, published, downloaded, installed, paused, or rolled back each release, including target scope, version, timestamps, outcome, and correlation IDs.
- Provide release dashboards for version distribution, update compliance, failed installations, vulnerable versions, and offline-pending deployments.
- Minimize telemetry and avoid collecting tenant financial contents as part of update monitoring.

### Mobile and offline behavior
- Respect Google Play and Apple App Store review, signing, and update policies; use supported in-app update experiences where available and direct users to approved store updates otherwise.
- Cache only verified update metadata/packages where platform rules permit; show download/install requirements and available connectivity clearly.
- Local servers may download and verify updates when connected, then distribute approved packages to authorized branch devices over the organization's trusted network where supported.
- Financial operations must remain governed by server/API compatibility and authoritative posting rules; an outdated offline client must not bypass approval, licensing, or sync conflict controls.

Release cadence, support windows, emergency patch policy, maintenance windows, rollback objectives, and supported-version policy remain operational decisions to define before production.


## Exchange Organization Registration, Verification, and Onboarding — Product Decision

NEXORA SARAFI will provide a controlled onboarding workflow for new exchange organizations. Public registration creates an application/request only; it must not automatically grant production access, create a trusted tenant, or issue an active license before required checks and approvals are complete.

### Public application and intake
- Provide a multilingual registration/application flow in Dari, Pashto, and English with correct RTL/LTR behavior.
- Collect only necessary initial business contact and organization information, such as proposed legal/business name, authorized contact, contact channels, operating location, and requested deployment/plan.
- Explain purpose, privacy notice, consent/notice requirements, expected review process, and how submitted information will be used.
- Validate fields server-side, protect against spam and automated abuse, rate-limit submissions, and use generic responses that do not disclose account existence.
- Do not collect passwords, OTPs, recovery codes, private keys, banking PINs, or unnecessary customer transaction information through the public form.
- Any required license or identity evidence must be requested through a secure, private, access-controlled upload workflow with file validation, malware scanning, encryption, and retention rules—not ordinary email or public links.

### Application review and verification
- Track application states such as draft, submitted, under review, clarification requested, approved, rejected, withdrawn, and archived.
- Assign applications to authorized onboarding reviewers; support checklists, internal notes, requests for additional evidence, and recorded decisions.
- Define configurable verification checks for business identity, authorized representative, relevant operating/license documentation, duplicate organization detection, and any applicable legal/compliance review.
- Require reason codes and reviewer identity for approval, rejection, or return for clarification; high-impact approvals may require dual review.
- Do not represent NEXORA's onboarding review as a substitute for government licensing or legal/regulatory approval.
- Keep verification requirements configurable and subject to validation with qualified local counsel and relevant Afghan authorities.

### Tenant creation and initial administrator
- Create the production organization/tenant only after the required approval gates pass.
- Generate a unique organization identifier and establish the tenant's ownership, deployment mode, default language/timezone, and initial configuration.
- Invite the designated primary organization administrator through a secure, expiring, single-use invitation flow.
- The administrator must set their own password through the secure invitation process and enroll in mandatory MFA according to platform policy; never create or email a shared default password.
- Record acceptance, administrator activation, role assignment, and organization setup in the audit trail.
- Enforce tenant isolation from the first created record and test that no other organization can access the new tenant's data.

### Subscription and license activation
- Link the approved organization to an approved plan, trial, contract, and entitlement set.
- Issue a cryptographically signed license only after the authorized activation conditions are met; bind it to the approved organization and deployment enrollment.
- Distinguish application approval, tenant activation, payment status, subscription status, and license-validation status.
- Support manual payment verification and optional provider integrations without assuming a specific payment API is available.
- Provide clear activation instructions, invoice/receipt records, renewal terms, and administrator visibility into plan limits and expiry.
- Trial or promotional access must have explicit terms, effective dates, entitlements, and audit history.

### Provisioning and first-run setup
- Provide a guided setup checklist for organization profile, branches, currencies, roles, cashboxes, accounting configuration, rates, backup destination, devices, and synchronization topology.
- Use safe defaults and prevent production financial operations until required accounting and security configuration is complete.
- Offer optional import/migration assistance with validation, duplicate detection, preview, backup, reconciliation, and explicit customer approval.
- Provide training/help resources and a secure support channel for onboarding questions.
- Verify health checks, backup readiness, license validity, and initial administrator access before marking onboarding complete.

### Security, privacy, audit, and lifecycle
- Keep public prospect data separate from tenant operational and financial databases until controlled provisioning.
- Apply least privilege to sales, verification, onboarding, billing, and platform administration roles; no single role receives unrestricted access by default.
- Encrypt sensitive application evidence at rest and in transit; restrict viewing/download and audit every sensitive access.
- Define retention, deletion, legal hold, data-subject requests, and secure disposal for rejected, withdrawn, and inactive applications.
- Record application submission, evidence access, reviewer actions, approval decisions, tenant provisioning, invitation events, license issuance, and activation in tamper-evident audit logs.
- Provide controlled suspension, cancellation, and offboarding workflows that preserve customer data ownership, historical financial records, and authorized export/backup rights.
- Publish clear onboarding criteria, privacy terms, service limitations, and escalation routes before launch.

The exact evidence checklist, verification service levels, trial policy, payment rules, legal review requirements, and activation criteria must be finalized before production launch.


## NEXORA Sales Partner and Referral Management — Product Decision

NEXORA SARAFI will support a controlled sales-partner/referral program for individuals or companies authorized to introduce prospective exchange organizations. This commercial partner program is separate from exchange remittance agents and financial counterparties managed inside the exchange product.

### Partner onboarding and agreements
- Maintain partner profiles for individuals and legal entities, including contact details, territory, status, verification checklist, authorized contacts, and internal owner.
- Require review and approval before a partner can refer prospects or access partner tools.
- Support written agreements with effective dates, term, territory, permitted activities, confidentiality, conduct requirements, commission schedule, payment terms, renewal, suspension, and termination.
- Store signed contracts and amendments in private document storage with versioning, permissions, and access audit.
- Define due diligence and legal/tax requirements with qualified local counsel before launch; do not assume a partner is licensed to provide regulated financial services.

### Referral registration and attribution
- Provide unique referral codes or signed referral links for each active partner, with configurable expiry and campaign metadata.
- Allow partners to submit prospect introductions with minimal necessary business contact information and appropriate notice/consent.
- Detect duplicate prospects and existing organizations; define deterministic attribution rules and a dispute/review process.
- Track prospect lifecycle from referred, contacted, qualified, application submitted, under review, approved, activated, to disqualified or withdrawn.
- Do not expose prospect applications, identity evidence, tenant data, or confidential onboarding notes to a partner unless explicitly authorized and necessary.
- Prevent self-referral, fabricated referrals, unauthorized reassignment, and referral manipulation through validation, audit, and review controls.

### Commission calculation and settlement
- Support configurable commission models such as fixed referral fee, percentage of eligible subscription revenue, tiered rates, or time-limited recurring commission, all governed by an approved contract version.
- Define the commission basis precisely (for example collected eligible subscription amount excluding refunds, taxes, discounts, or chargebacks as contractually specified).
- Calculate commission only after the contractual trigger is satisfied, such as verified organization activation and confirmed payment collection; do not pay solely for an unverified lead.
- Maintain immutable commission ledger entries with partner, referred organization, contract/rate version, calculation basis, currency, period, status, and source invoice/payment references.
- Support pending, approved, payable, paid, reversed, disputed, and withheld states; handle refunds, chargebacks, cancellations, and corrections through linked reversal/adjustment records.
- Support multi-currency balances and settlements with explicit conversion rates, dates, and rounding policies; never combine unlike currencies implicitly.
- Provide authorized finance staff with settlement batches, payment evidence, reconciliation, statements, and exportable reports.
- Require approval/separation of duties for commission overrides, manual adjustments, and payment release.

### Partner portal and reporting
- Provide a secure partner portal showing only that partner's own profile, agreement summary, referral links/codes, attributed prospect statuses, eligible commissions, settlement history, and support requests.
- Apply strong authentication, MFA for sensitive actions, scoped sessions, rate limits, and server-side authorization.
- Provide performance summaries such as referrals, qualified prospects, conversions, activation rate, eligible revenue, and commissions, with clear date ranges and currency.
- Support Dari, Pashto, and English; ensure mobile-responsive layout and accessible forms.
- Allow partners to submit contract/document updates or support inquiries through controlled workflows.

### Administration, risk, and audit
- Provide platform administrators with partner approval, territory assignment, contract/rate configuration, referral dispute resolution, commission review, settlement processing, and partner suspension/termination.
- Keep partner program data in the platform control plane, separate from exchange tenant ledgers and exchange remittance-agent records.
- Record partner onboarding, agreement changes, referral attribution, prospect access, commission calculations/adjustments, approvals, exports, and settlements in tamper-evident audit events.
- Monitor suspicious patterns such as duplicate leads, abnormal referral spikes, self-referrals, collusion indicators, and repeated commission adjustments; alerts must support human review rather than automatic accusations.
- Minimize personal data, protect prospect information, define retention/deletion and dispute windows, and disclose tracking/commission terms transparently.
- Do not allow sales partners to approve exchange licenses, bypass organization verification, access customer financial records, or make financial promises beyond approved product terms.

Commission rates, eligible revenue definitions, settlement methods, territory rules, partner classification, taxes, and contractual/legal requirements remain configurable business decisions to validate before launch.


## NEXORA Internal Company Management — Product Decision

NEXORA will have a dedicated internal company-management workspace for operating the NEXORA platform business itself. This workspace is distinct from every exchange customer's tenant application and from the central platform control plane's technical licensing and provisioning functions. It manages NEXORA's own corporate operations; it must not be used as an unrestricted backdoor into customer financial data.

### Organizational structure and staff
- Maintain NEXORA's own departments, teams, positions, reporting lines, work locations, and internal branches/offices where applicable.
- Maintain employee profiles, employment status, contracts, role history, emergency contacts where lawfully necessary, leave balances, attendance, working schedules, and performance reviews.
- Support recruitment/onboarding and offboarding checklists, equipment assignment, access provisioning/revocation, and return-of-property records.
- Define internal roles and granular permissions independently from exchange-tenant roles; apply least privilege and separation of duties.
- Restrict sensitive HR records (identity, salary, disciplinary matters, and performance reviews) to specifically authorized HR and management roles.

### Payroll and employee administration
- Support salary structures, allowances, deductions, bonuses, advances, reimbursements, overtime, leave adjustments, payroll periods, payslips, and payment status.
- Use configurable payroll rules and effective-dated contracts; do not hard-code tax, labor, or statutory deductions without verified local legal review.
- Require review and approval before payroll is finalized or posted; prevent an employee from approving their own payroll changes where separation of duties applies.
- Integrate approved payroll batches with NEXORA's internal accounting ledger through traceable, idempotent posting; corrections use reversal/adjustment records.
- Protect salary information with field-level access controls, encryption where appropriate, and audit logging.

### Internal finance and accounting
- Maintain NEXORA's own chart of accounts, general ledger, journal entries, accounts payable/receivable, bank/cash accounts, fixed assets, expenses, budgets, revenue, invoices, and financial periods.
- Support double-entry accounting, multi-currency balances, documented exchange/rounding rules, period close, trial balance, profit and loss, balance sheet, and cash-flow reporting.
- Distinguish NEXORA corporate books from customer exchange ledgers, partner commission liabilities, and any customer-held funds; never mix these books.
- Require immutable posted entries, atomic balanced posting, idempotency, and linked reversals/adjustments for corrections.
- Support financial approvals, payment evidence, bank reconciliation, and audit-ready exports.

### Expenses, procurement, contracts, and assets
- Manage recurring and one-time operating expenses, budgets, purchase requests, vendor quotations, purchase orders, supplier invoices, reimbursements, and approval workflows.
- Track suppliers, service providers, invoices, due dates, payments, statements, and reconciliation.
- Manage corporate contracts including employee, supplier, office lease, software, service, and partner agreements, with versioning, renewal reminders, obligations, and authorized signatures.
- Track NEXORA-owned equipment and assets, serial numbers, purchase cost, warranty, assigned employee/location, maintenance, transfers, and disposal.
- Link approved procurement and expense events to the internal accounting ledger without duplicate posting.

### Tasks, projects, meetings, and internal workflow
- Provide task assignment, owners, priorities, due dates, statuses, comments, attachments, checklists, dependencies, and escalation rules.
- Support projects, milestones, team workspaces, meeting schedules, minutes, decisions, and action items.
- Provide configurable approval workflows for leave, expenses, purchases, payroll, contracts, asset transfers, and other controlled internal requests.
- Send role- and department-scoped notifications and reminders; maintain searchable history and audit records for material decisions.
- Keep customer support tickets and exchange-tenant operational workflows distinct from NEXORA's internal employee tasks, while allowing approved cross-links by reference.

### Internal dashboards and reporting
- Provide executive, department, HR, finance, project, and operations dashboards based on each user's permissions.
- Report on headcount, attendance, leave, payroll totals, recruitment/onboarding status, budget versus actuals, cash position, receivables/payables, expenses, revenue, project progress, and contract renewals.
- Clearly identify reporting period, currency, data freshness, provisional versus posted values, and source records.
- Apply the same authorization rules to exports and drill-downs as to on-screen data; audit sensitive exports.

### Security, privacy, and separation of systems
- Implement a separate internal-company data domain/schema and authorization boundary from exchange customer tenants; use distinct organization identifiers and service policies.
- Keep the platform control plane, NEXORA corporate workspace, partner/referral program, and exchange tenant data logically separated, with explicit, audited integrations only.
- Do not grant internal staff automatic access to customer transaction details, Tazkira/KYC files, or tenant databases. Any exceptional support access must be purpose-limited, approved, time-bound, logged, and visible under platform policy.
- Apply MFA to privileged roles, secure sessions, device/session revocation, encryption in transit and at rest, backups, retention controls, and tamper-evident audit trails.
- Define lawful HR data collection, employee privacy notices, retention, payroll, tax, labor, and accounting obligations with qualified local advisers before production.
- Ensure offline or mobile access to internal records follows explicit device authorization, data minimization, and revocation rules; sensitive payroll and HR data should not be cached by default.

### Product boundary
The internal workspace is for NEXORA's own corporate administration. It does not replace the exchange-management product, does not make NEXORA an exchange/remittance operator, and must not blur corporate accounting with customer funds or tenant ledgers. Exact departments, approval limits, payroll rules, accounting policies, and legal requirements remain configurable decisions to validate before launch.


## NEXORA Customer Relationship Management (CRM) — Product Decision

NEXORA will include an internal CRM workspace to manage prospective and active exchange organizations as commercial relationships. The CRM is part of NEXORA's corporate operations and is separate from exchange-tenant operational data, the public onboarding application workflow, and the sales-partner/referral program. These areas may exchange approved references through explicit, audited interfaces.

### Lead and organization relationship records
- Maintain prospect and organization records with business name, authorized business contacts, preferred language, location, source, assigned owner/team, relationship status, and only the minimum necessary contact information.
- Track lifecycle stages such as new lead, contacted, qualified, demo scheduled, demo completed, proposal sent, negotiation, onboarding/application started, won/activated, lost, disqualified, and archived.
- Link a CRM prospect to a public onboarding application or tenant only through a verified, authorized relationship; do not copy sensitive verification evidence or customer financial data into CRM.
- Detect likely duplicate organizations and contacts, support controlled merge/reassignment, and preserve attribution and history.
- Record lead source, campaign, referral partner reference, and attribution disputes without allowing CRM users to alter the authoritative referral commission ledger.

### Communication and activity history
- Record calls, emails, messages, meetings, product demonstrations, notes, follow-up tasks, proposals, and decisions with timestamps and responsible staff.
- Support scheduled follow-ups, reminders, overdue activity alerts, meeting calendars, and task assignment to authorized sales/onboarding staff.
- Provide reusable communication templates in Dari, Pashto, and English, subject to review and approved claims.
- Integrations with email, telephony, messaging, calendars, or external CRM services are optional and provider-abstracted; require explicit configuration, appropriate consent, and privacy/security review.
- Do not store passwords, OTPs, payment credentials, private keys, or unnecessary identity/financial documents in CRM notes or attachments.

### Sales pipeline, proposals, and contracts
- Provide configurable sales pipelines, stage transition rules, probability/forecast fields where useful, expected close dates, product interest, requested deployment model, and next action.
- Manage quotations, proposals, demo outcomes, pricing approvals, negotiation history, and approved product/package information.
- Keep pricing and commercial promises tied to approved plan/catalog versions; sales staff cannot invent discounts, legal guarantees, or unsupported product capabilities.
- When a prospect converts, hand off to the controlled organization registration, verification, subscription, and tenant provisioning workflow; CRM stage changes must not activate a tenant or license by themselves.
- Link signed agreements and amendments to the contract/document management domain with versioning and access controls.

### Customer success and account management
- Maintain account ownership, relationship contacts, onboarding milestones, training status, support escalation references, renewal dates, and customer feedback for active exchange organizations.
- Show only approved subscription and service-health summaries; do not expose tenant financial transactions, Tazkira/KYC documents, or private operational records to CRM users by default.
- Track renewal and follow-up tasks, customer satisfaction feedback, product requests, and relationship risks with appropriate access restrictions.
- Keep support tickets in the support system as authoritative records; CRM may show permitted references and summary status rather than duplicating sensitive ticket contents.

### Dashboards and reporting
- Provide role-scoped dashboards for leads by stage/source/owner, conversion rates, sales cycle duration, demo and follow-up activity, proposal outcomes, renewals, and customer relationship health.
- Support filters by date, owner, team, territory, language, product/package, and source.
- Distinguish actual collected revenue from pipeline estimates and proposed contract values; do not report forecasts as realized financial results.
- Apply CRM permissions to search, exports, dashboards, and drill-downs; audit sensitive exports and bulk data access.

### Roles, security, privacy, and audit
- Define granular roles for sales representatives, sales managers, onboarding staff, customer success, finance reviewers, and platform administrators.
- Restrict each user to assigned records, teams, territories, and permitted fields; enforce all access server-side.
- Apply MFA to privileged roles, secure sessions, rate limits, encryption in transit and at rest, and tamper-evident audit events for access, changes, reassignment, merges, exports, and integrations.
- Collect and retain contact data lawfully, provide appropriate privacy notices, honor retention/deletion and objection requirements, and define access to archived/lost prospects.
- Apply consent and opt-out controls for marketing communications; do not send bulk campaigns or share prospect information with partners without an approved lawful basis and policy.
- Keep CRM, partner/referral, public onboarding, subscription billing, support, NEXORA corporate accounting, and exchange tenant financial data logically separated; integrations must be explicit, permission-filtered, and audited.

CRM fields, pipeline stages, sales ownership rules, retention periods, communication integrations, and conversion metrics remain configurable decisions to validate before launch.


## Deferred-Settlement, Credit, and Installment Transactions — Product Decision

NEXORA will support controlled transactions where settlement is not completed at the moment of exchange, including approved customer credit, deferred payment, and installment repayment. These are distinct settlement terms attached to an otherwise fully documented exchange transaction; they must not be treated as informal notes or as permission to bypass transaction approval, accounting, or applicable legal requirements.

### Credit terms and eligibility
- Allow authorized staff to select cash, full deferred settlement, partial settlement, or installment settlement where enabled by organization policy.
- Maintain customer credit profiles with approved credit limit, outstanding exposure, available limit, risk/eligibility status, review date, and authorized scope.
- Require a documented credit assessment and approval before extending credit; configurable rules may consider customer history, existing overdue balances, transaction size, currency, branch, and risk flags.
- Support organization-wide and branch-specific credit policies, with explicit authority over which limit applies and how exposure is consolidated across branches.
- Require approval thresholds and separation of duties for new credit facilities, limit increases, exceptions, write-offs, and overdue restructures. The initiator must not approve their own request where policy requires separation.
- Support optional guarantors, collateral/security records, supporting agreements, and document attachments only where lawful and appropriate; track custody, valuation, expiry, release, and authorized access without implying that collateral is legally enforceable unless verified.
- Do not automatically grant credit based solely on AI recommendations or customer status.

### Repayment schedules and customer balances
- Support single due dates and installment schedules with configurable frequency, amount, due date, grace period, and late-status rules.
- Support partial payments, advance payments, overpayments, early settlement, rescheduling, and approved restructuring with a full history of original and revised terms.
- Track principal, agreed fees/charges, paid amount, remaining amount, due amount, overdue amount, and currency separately; do not combine amounts across currencies without an explicit approved conversion event.
- Provide customer statements and account history showing original transaction, settlement terms, repayments, adjustments, reversals, and remaining obligation.
- Support reminders and overdue alerts scoped to authorized staff; customer notifications are optional and must follow approved communication and privacy policies.
- Define how payments are allocated across installments, principal, fees, and any legally permitted late charges; allocation order must be configurable, versioned, disclosed, and approved before use.

### Accounting and financial integrity
- Model the exchange transaction, receivable/payable obligation, repayment receipts, and any approved fees as traceable linked records.
- Post all required accounting effects atomically and with balanced double-entry journal entries according to the approved accounting policy.
- Use the correct customer, branch, currency, rate snapshot, and accounting period on every posting; preserve the original transaction rate and terms for historical audit.
- Use immutable posted financial records. Correct errors through linked reversals or adjustments; do not delete or silently rewrite the original transaction, repayment, or journal entry.
- Use idempotency keys and unique operation references so retries, offline synchronization, and duplicate payment submissions cannot record the same repayment twice.
- Separate customer receivables/payables from cashbox balances and distinguish amounts due from amounts actually collected.
- Support reconciliation between repayment records, cashbox/bank movements, and ledger entries; unresolved differences must be visible and must not be silently cleared.

### Risk controls and operational workflow
- Display available credit, current exposure, overdue obligations, and proposed new exposure before a credit transaction is submitted.
- Block or require elevated approval when a proposed transaction exceeds the approved limit, violates overdue policy, or fails required customer/guarantor checks.
- Support configurable aging buckets, overdue escalation, collection follow-up, dispute/hold status, and approved write-off or settlement workflows.
- Prevent unauthorized staff from changing credit limits, due dates, installment schedules, fees, or customer risk status.
- Keep a complete audit trail of credit assessment, approvals, term changes, repayments, allocations, disputes, collection actions, restructuring, write-offs, and reversals.
- Reports should include receivables/payables aging, due and overdue installments, collection performance, credit utilization, exposure by customer/branch/currency, and reconciliation status.

### Offline and synchronization rules
- Offline clients may prepare a credit transaction only within explicitly configured local authority and synchronized credit-limit snapshots; they must clearly show that the operation is pending and not yet authoritatively accepted.
- Prevent concurrent branches or devices from independently consuming the same remaining credit limit. Enforce exposure and limit checks atomically on the authoritative server at acceptance/posting.
- Queue repayment submissions with unique IDs and clearly show pending, accepted, rejected, or conflict states; do not display a pending repayment as settled until authoritative reconciliation confirms it.
- Never use last-write-wins for credit limits, posted obligations, repayment records, installment schedules, or ledger entries.
- Define safe offline limits, reservation/hold semantics, and recovery procedures for each deployment topology before enabling offline credit creation.

### Legal, product, and AI boundaries
- Credit and deferred-settlement features must be enabled only after the exchange's permitted business activities, contractual terms, consumer/customer disclosures, and applicable Afghan legal, DAB, AML/CTF, accounting, and tax requirements are reviewed with qualified advisers and relevant authorities.
- Do not hard-code interest, penalties, or late fees. Any fee or charge must be explicitly configured, contractually disclosed, legally reviewed, and supported by a documented accounting policy; unsupported or prohibited charge types must remain disabled.
- AI may summarize exposure, identify unusual overdue patterns, and suggest collection prioritization for human review. AI must not approve credit, alter limits or terms, charge fees, restructure obligations, write off balances, or collect funds autonomously.

Credit eligibility criteria, permitted charge types, repayment allocation order, default and restructuring policies, approval limits, and offline authority remain configurable decisions requiring operator and legal validation before production.


## Cheque and Negotiable Payment Instrument Management — Product Decision

NEXORA will support tracking of incoming and outgoing cheques and other configurable paper/electronic payment instruments where permitted by the organization's banking relationships and applicable law. A cheque record is a payment instrument lifecycle record; creating or receiving a cheque must not be treated as confirmed cash, bank settlement, or completed repayment until the relevant clearing/settlement evidence is recorded.

### Instrument registration and custody
- Support incoming cheques received from customers or counterparties and outgoing cheques issued by the organization, with clear direction and ownership.
- Record cheque/instrument number, issuing and drawee bank, branch, account reference in masked form, drawer/payee, issue date, due/presentation date, amount, currency, related customer/vendor/transaction/repayment, receiving or issuing branch, and responsible staff.
- Support scanned front/back images or PDF attachments where lawful and necessary; store privately with encryption, malware validation, access controls, retention rules, and document-access audit events.
- Track physical custody, location, handover, deposit/presentation, return, and release with actor, timestamp, and receipt/evidence references.
- Avoid storing online banking passwords, PINs, OTPs, full card data, or other authentication secrets. Mask sensitive bank account identifiers in ordinary views.

### Lifecycle and status management
- Provide configurable statuses such as received/issued, under review, held in custody, deposited/presented, clearing, cleared/paid, partially settled where supported, returned/bounced, cancelled before presentation, stopped, expired/stale, disputed, and closed.
- Record every status transition as an append-only event with reason, actor, timestamp, branch, evidence, and related bank statement/reconciliation reference.
- Support due-date calendars, configurable advance reminders, overdue alerts, and escalation to authorized staff.
- Support cheque replacement, re-presentation, return handling, and dispute workflows without deleting the original instrument history.
- Require authorized review and approval for cancellation, release, write-off, or exceptional status changes.

### Accounting and settlement integration
- Link incoming cheques to customer receivables, credit repayments, vendor/customer settlements, or other approved obligations; link outgoing cheques to approved payables, expenses, payroll, or transfers.
- Distinguish instrument face value from funds actually cleared and available. Do not increase available cashbox/bank balance merely because a cheque was entered or deposited.
- Define accounting treatment for cheques in hand, cheques issued but not presented, clearing, returned instruments, bank charges, and replacement instruments in the reviewed chart-of-accounts policy.
- Create ledger entries only at the appropriate accounting lifecycle events, using atomic balanced posting, currency precision, idempotency, and immutable posted records.
- Reconcile cleared/returned instruments against imported or manually entered bank statement lines and retain discrepancy resolution history.
- For partial settlement or multiple instruments against one obligation, maintain explicit allocations and prevent over-allocation or duplicate settlement.

### Controls, reports, and offline behavior
- Restrict instrument creation, custody transfer, deposit, status changes, cancellation, and reconciliation by role and branch permissions; require approval for high-value or exceptional events.
- Record instrument access, attachments, custody changes, approvals, exports, and settlement events in the tamper-evident audit trail.
- Provide reports for incoming/outgoing instruments, due soon, overdue, clearing, cleared, returned/bounced, outstanding exposure, custody location, and bank reconciliation differences.
- Offline users may register a received instrument or prepare a custody event only within configured permissions; show it as pending sync until the authoritative server accepts it.
- Do not mark an instrument cleared, settle a customer debt, or update authoritative bank balances based solely on an offline entry; require authoritative reconciliation evidence.
- Use unique instrument references and idempotency keys to prevent duplicate records and duplicate accounting effects.

### Legal and operational validation
- Cheque formats, presentation periods, stale-date rules, return reasons, negotiability, electronic instrument support, and legal consequences vary by jurisdiction and bank. Configure these rules only after review with relevant Afghan banks, qualified local counsel, and applicable authorities.
- Do not assume a cheque is guaranteed, immediately payable, or equivalent to cash. Customer disclosures and operational procedures must make clearing risk and pending status clear.
- AI may flag suspicious duplicates, unusual return patterns, or approaching due dates for human review, but may not clear, cancel, issue, or settle a cheque autonomously.

Bank-specific fields, instrument categories, status transitions, clearing policy, retention, and accounting mappings remain configurable decisions to validate before production.


## Customer Funds Held in Safekeeping (Amanat) — Product Decision

NEXORA will support a controlled safekeeping/amanat register for funds that an exchange is explicitly authorized to hold on behalf of a customer or other identified owner. Safekeeping is a distinct custody obligation, not an exchange transaction, revenue item, deposit product, or proof that funds are available for the exchange's own use. This feature must remain disabled until the exchange's legal authority, contractual basis, and applicable Afghan requirements have been reviewed.

### Amanat record and ownership
- Record the beneficial owner/depositor, authorized recipient or beneficiary where applicable, responsible organization and branch, receiving employee, purpose/reference, amount, currency, receipt date/time, agreed return/release date, and documented terms.
- Support partial or full receipt and release only through explicitly linked, authorized events; retain the original amount and complete remaining-custody balance.
- Attach signed acknowledgements, receipts, agreements, and supporting documents in private encrypted storage with malware validation, role-based access, retention rules, and document-access audit.
- Generate unique amanat references and customer-facing receipts in Dari, Pashto, or English, clearly identifying the funds as held in safekeeping and stating the recorded terms and current status.
- Do not treat an unidentified owner, unclear source of funds, or incomplete acceptance record as a valid completed safekeeping arrangement.

### Custody lifecycle and controls
- Support draft, awaiting approval, received/held, partially released, released/returned, disputed, blocked/on-hold, and closed states as appropriate.
- Record each receipt, custody transfer, release, return, dispute, hold, and correction as an append-only event with actor, timestamp, branch, device, reason, evidence, and correlation/idempotency reference.
- Require authorization and, according to configurable thresholds, independent approval before accepting, transferring, or releasing funds. The person initiating a sensitive release must not approve their own request where separation of duties applies.
- Verify the recipient's authority and identity under the exchange's approved procedures before release; record acknowledgement and supporting evidence. A QR code or receipt reference is only a record locator, not proof of identity or authorization.
- Support due-date reminders, overdue custody alerts, unclaimed-funds review, dispute escalation, and documented exception handling. Never automatically release funds because a due date has passed.
- Prevent use, lending, netting, pledging, or transfer of safeguarded customer funds for the exchange's own expenses or obligations unless a separately reviewed lawful arrangement explicitly permits it.

### Accounting, reconciliation, and financial integrity
- Keep safekeeping liabilities and custody records separate from exchange revenue, customer credit, ordinary cashbox availability, and the exchange's own working capital.
- Define an approved accounting policy for custody assets and corresponding liabilities, including whether funds are held in a segregated cashbox/bank account and how each currency is reconciled.
- Record the exact location/custodian of physical funds or the designated bank/custody account, with denomination/currency breakdowns where needed and controlled handover records.
- Reconcile the safekeeping subledger to physical counts, cashbox custody records, and bank statements. Display shortages, excesses, overdue items, and unresolved differences prominently; do not silently adjust discrepancies.
- Use atomic, balanced accounting postings where required by the approved policy, immutable posted records, linked reversals/adjustments, Decimal amounts, currency-specific precision, and idempotency keys.
- Partial release must reduce the remaining custody obligation exactly once and must never exceed the unreleased balance. Do not combine different currencies without an explicit authorized conversion transaction.

### Offline, security, reporting, and AI boundaries
- Offline receipt/release requests must carry unique operation IDs and remain visibly pending until accepted by the authoritative server. High-risk releases may require online confirmation according to organization policy.
- Prevent concurrent branches/devices from releasing the same held balance; enforce remaining-balance checks atomically at the authoritative server.
- Enforce organization, branch, role, and record-level permissions for viewing, accepting, transferring, releasing, disputing, exporting, and reconciling amanat records.
- Provide reports for funds held by owner, branch, currency, custody location, age, due/overdue date, partial release, disputes, and reconciliation status. Reports and exports must distinguish held funds from the exchange's available funds.
- AI may summarize custody exposure, flag overdue items or unusual movements, and recommend review. AI must not accept, transfer, release, pledge, net, or otherwise move safeguarded funds or change their ownership/status autonomously.

### Legal and operational validation
- Before enabling this feature, obtain qualified Afghan legal/compliance advice and confirm whether the exchange may lawfully accept and hold each proposed type of customer funds, what disclosures/contracts are required, and what segregation, safeguarding, reporting, AML/CTF, tax, and retention rules apply.
- Do not market or model amanat as a bank deposit, guaranteed investment, escrow service, or regulated custody product unless the relevant authorization and legal basis have been verified.
- Define permitted purposes, maximum holding periods/limits, unclaimed-funds handling, fees (if any), dispute process, and release verification policy before production.

The safekeeping feature is a recordkeeping and control capability only; it does not itself grant an exchange legal authority to receive, custody, or transfer customer funds.


## Customer Current Accounts and Internal Balance Ledgers — Product Decision

NEXORA will support customer-specific account ledgers so an exchange can record approved customer balances, deposits/credits, withdrawals/debits, and transfers between customer accounts where the exchange is legally permitted to provide the underlying service. These are internal exchange customer-account records, not bank accounts, e-money wallets, interest-bearing deposits, or a standalone payment service. Enabling any customer-funds feature requires legal and compliance approval for the exchange's actual license and operating model.

### Account structure and balances
- Provide one or more customer account ledgers per customer, with explicit organization, branch/access scope, account status, account type/purpose, and currency. Multi-currency balances must remain separate; never add or net different currencies without an explicitly approved conversion transaction.
- Support configurable account types and permitted purposes, such as operational customer balance or settlement balance, only after the exchange's approved policy defines their meaning and legal basis.
- Display opening balance, posted credits, posted debits, pending items, holds/restrictions, available balance, and closing balance separately. Pending or unconfirmed deposits must not appear as cleared available funds.
- Maintain a complete customer statement with date/time, reference, description, debit, credit, currency, resulting balance, branch, status, and linked receipt/transaction.
- Support customer-visible statements and receipts in Dari, Pashto, and English, with privacy controls and masking of sensitive information.

### Deposits, withdrawals, and transfers
- Record deposits/credits with source, payer/depositor, receiving branch/cashbox/bank account, staff member, evidence/receipt, and approval status. A record is not final until funds are actually received and verified under policy.
- Record withdrawals/debits with beneficiary, identity/authority verification, destination, purpose, receipt/acknowledgement, and required approval. Do not release funds solely on an unverified request or account reference.
- Support transfers between customer ledgers only where permitted, with source and destination accounts, same-currency validation, transfer purpose, authorization, and linked debit/credit entries posted atomically.
- For transfers involving different currencies, require a separately approved exchange transaction with a captured rate snapshot, fees (if lawful), and clear customer disclosure; never silently convert.
- Support partial withdrawals, limits, holds, reversals, disputes, and correction workflows while preserving original posted history.
- Prevent withdrawals or transfers that exceed the authoritative available balance, subject only to explicit approved overdraft/credit policies; customer credit must remain linked to the separate credit-management workflow.
- Use idempotency keys and unique references to prevent duplicate deposit, withdrawal, and transfer posting on retries or offline synchronization.

### Accounting, reconciliation, and financial integrity
- Define account classification and accounting treatment in the approved chart of accounts; distinguish customer liabilities, exchange-owned funds, receivables, cashbox/bank assets, and safeguarded/amanat balances.
- A customer ledger balance is not proof that equivalent cash is physically present. Reconcile customer subledgers to the general ledger, cashboxes, bank statements, and actual custody records.
- Post each finalized movement and its required accounting effects atomically using balanced double-entry entries and currency-specific precision.
- Posted entries are immutable. Correct errors through linked reversals or adjustments; never silently edit or delete historical credits, debits, or transfers.
- Maintain clear distinctions between posted, pending, held, disputed, reversed, and reconciled amounts; do not label pending funds as available or settled.
- Provide controlled period-end reconciliation, discrepancy assignment, resolution evidence, and audit history. Never auto-clear unexplained differences.

### Permissions, limits, security, and offline operation
- Configure per-organization and per-branch permissions and limits for account creation, deposits, withdrawals, transfers, holds, release of holds, adjustments, statements, and exports.
- Require maker-checker approval for configurable high-value, unusual, or risk-sensitive movements; prevent self-approval where separation of duties applies.
- Apply customer due-diligence and transaction-monitoring controls as required by the exchange's approved AML/CTF program; record review outcomes and escalation without exposing restricted risk data to unauthorized users.
- Protect account and statement data with encryption, field-level masking, access audit, secure receipts, and organization/branch-scoped authorization. Customer-facing access, if offered later, must use strong authentication and narrowly scoped access.
- Offline deposits, withdrawals, and transfers must show pending status until authoritative acceptance. Do not allow multiple devices/branches to spend the same balance: enforce available-balance checks and posting atomically on the authoritative server.
- Never use last-write-wins for balances, posted ledger movements, holds, or transfers. Conflicts require explicit reconciliation.

### Reports and AI boundaries
- Provide customer statements, account balances by currency, deposit/withdrawal/transfer histories, pending movements, holds, dormant accounts, limits, and reconciliation reports.
- Reports must distinguish customer liabilities from exchange revenue and available cash, and apply the same permission rules to search, dashboards, and exports.
- AI may explain statements, summarize trends, flag unusual activity, and suggest cases for human review using permission-filtered data. AI must not create accounts, approve deposits/withdrawals, release holds, initiate transfers, change balances, or execute financial actions.

### Legal and product validation
- Before production, confirm with qualified Afghan legal/compliance advisers and relevant authorities whether the exchange's license permits each proposed customer-account, deposit, withdrawal, transfer, and funds-holding activity.
- Do not describe these internal ledgers as bank accounts, savings/deposit products, wallets, escrow, or payment accounts unless the relevant legal authorization exists.
- Define customer terms, fees, limits, dormant/unclaimed balance handling, complaints/disputes, statements, safeguarding, reporting, and retention policies before enabling the feature.
- Any customer portal or mobile access is a separate product decision and must not be assumed by this ledger capability.

This module records customer obligations and approved movements; it does not itself authorize NEXORA or an exchange customer to accept deposits, hold funds, or provide payment services.


## Internal Customer-to-Customer Transfers Across Branches — Product Decision

NEXORA will support controlled domestic transfers between customers through participating branches of the same exchange organization, where the exchange is legally authorized to provide the service. A transfer is a linked, traceable obligation and payout workflow; it must not be treated as completed merely because a sender submitted a request or a branch recorded a draft.

### Transfer creation and instructions
- Record a unique transfer reference, sender and recipient customer records, verified contact/identity references as required, originating and destination branches, amount, currency, permitted fee, exchange/rate details only if applicable, purpose, creation channel, responsible staff, and timestamps.
- Support configurable transfer instructions and customer receipt in Dari, Pashto, and English, clearly showing sender, recipient, principal, fee, total collected, destination branch, status, and reference.
- Validate sender funds/settlement method, recipient details, transaction limits, customer due diligence, sanctions/risk controls where applicable, and branch authority before accepting the transfer.
- Allow sender to select an eligible destination branch; branch availability, operating status, currency capability, cash liquidity, and service limits should be checked before confirmation where possible.
- Do not expose a recipient's sensitive profile or account details to the sender beyond the minimum information needed to confirm the intended beneficiary.

### Lifecycle, payout, and confirmation
- Support explicit states such as draft, awaiting approval, accepted, funded, dispatched/available for payout, partially paid where policy allows, paid, rejected, cancelled, expired, on hold, disputed, and reversed.
- Keep state transitions append-only with actor, branch, timestamp, reason, evidence, and correlation reference.
- Verify the recipient's identity and authority at the payout branch using approved procedures; a transfer code, QR code, SMS, or receipt alone is not proof of identity or entitlement.
- Record payout amount, currency, recipient acknowledgement/signature or permitted evidence, paying employee, cashbox/bank source, and payout time.
- Support partial payout only if explicitly enabled by policy, with exact remaining amount and approval controls; prevent overpayment and duplicate payout.
- Allow cancellation/refund only through authorized workflows before payout or through a documented reversal/compensation process after relevant settlement events. Never delete the original transfer.
- Support holds, disputes, incorrect beneficiary correction, expiry, and unclaimed transfer escalation with controlled review; never automatically pay or refund solely because a timer expires.

### Fees, accounting, and reconciliation
- Configure fee schedules by organization, branch, channel, currency, amount bands, and effective dates, with approval/version history and customer disclosure.
- Do not hard-code fees or charges. Any fee must be permitted by applicable law, contractually disclosed, and reflected transparently on receipts and statements.
- Keep principal, fee, taxes (if legally applicable), amount collected, amount payable, and any exchange-rate conversion as separate fields and accounting components.
- Post sender collection, transfer liability, fee revenue (only when earned under approved accounting policy), and recipient payout using balanced, atomic accounting entries and explicit lifecycle events.
- Reconcile transfer records to originating and destination cashboxes/bank accounts, customer account ledgers, and general ledger; identify in-transit, unpaid, partially paid, returned, and disputed amounts.
- Use immutable posted records, linked reversals/adjustments, Decimal precision, currency validation, and idempotency keys. Prevent duplicate funding, fee recognition, or payout.
- For cross-currency transfers, require an explicitly approved conversion event with a snapshotted rate, disclosed spread/fees, and customer consent; never silently convert or aggregate unlike currencies.

### Cross-branch coordination and offline synchronization
- Maintain one authoritative transfer identity and state history across all branches and deployment topologies.
- Reserve or otherwise account for the sender's funds according to a documented policy when a transfer is accepted; prevent concurrent use of the same funds.
- The destination branch must receive an authenticated, versioned payout instruction and confirm local capacity before disbursing funds.
- Offline-created requests and payout attempts remain visibly pending until the authoritative server validates and accepts them. Offline mode must not allow two branches to pay the same transfer.
- Use globally unique transfer/operation IDs, idempotent APIs, ordered state transitions, and explicit conflict/reconciliation queues. Never use last-write-wins for transfer state, funding, or payout.
- Define safe offline limits, reservation semantics, authority ownership, branch-server recovery, and customer messaging for pending transfers before enabling offline payout.

### Permissions, monitoring, and reporting
- Separate permissions for create, fund, approve, dispatch, hold, release, pay, cancel, refund/reverse, reconcile, and export.
- Apply maker-checker controls for configurable high-value, unusual, or risk-sensitive transfers and prohibit self-approval where separation of duties is required.
- Maintain audit records for customer-data access, identity checks, fee overrides, state changes, approvals, payout evidence, exports, and exceptions.
- Provide reports for transfers by branch, staff, customer, currency, status, amount, fee, age, payout delay, in-transit liability, disputes, and reconciliation differences.
- Apply AML/CTF transaction monitoring and escalation rules defined by the exchange's approved compliance program; restrict risk details to authorized roles.
- AI may summarize transfer status, flag anomalies, and prioritize human review. AI must not approve, fund, route, hold-release, cancel, refund, or pay a transfer autonomously.

### Legal and operational validation
- Before production, validate the exchange's authority to conduct each domestic transfer activity, permitted customer categories, limits, identity checks, records, fee disclosures, AML/CTF controls, complaint handling, and retention obligations with qualified Afghan advisers and relevant authorities.
- The feature is an operational recordkeeping workflow and does not grant the exchange permission to offer services outside its license or approved operating model.
- Define service-level expectations, branch settlement procedures, failed-payout handling, unclaimed funds, customer notifications, and dispute resolution before launch.

This module coordinates domestic customer transfers across branches while preserving authorization, customer-funds protection, accounting integrity, and an auditable payout chain.


## External Agent and Correspondent Settlement Management — Product Decision

NEXORA will provide a controlled settlement subledger and periodic reconciliation workflow for balances between an exchange organization and each approved external remittance agent or correspondent exchange. This capability complements international remittance processing; it does not itself authorize cross-border money transmission or correspondent relationships.

### Counterparty balances and settlement cycles
- Maintain a separate relationship ledger for each organization, agent/correspondent, branch or agreed settlement scope, and currency. Show amounts receivable, payable, in-transit, disputed, overdue, and settled separately.
- Support configurable settlement periods and cycles (for example, daily, weekly, monthly, or contract-specific), cut-off times, due dates, grace periods, and settlement currencies.
- Include linked remittances, collections, payouts, returns, approved fees, commissions, adjustments, and other contractually permitted items in a settlement statement. Each line must retain its source transaction reference and calculation basis.
- Calculate gross amounts, fees/commissions, approved adjustments, net payable/receivable, and closing balance transparently. Never combine different currencies or perform implicit FX netting.
- Support versioned agent commission and fee agreements with effective dates. Recalculate only unfinalized statements when an agreement changes; preserve the terms and calculations used by finalized statements.

### Settlement batches and lifecycle
- Generate draft settlement batches for a selected counterparty, currency, scope, and period; identify included, excluded, unmatched, duplicate, and disputed items.
- Support review, approval, statement issuance, counterparty acknowledgement, payment/receipt recording, partial settlement where contractually allowed, and closure.
- Use explicit states such as draft, under review, awaiting approval, approved, statement issued, acknowledged, partially settled, settled, disputed, rejected, and closed.
- Require authorized human approval before finalizing a batch or recording settlement completion. Apply maker-checker separation for configurable thresholds and sensitive adjustments.
- Record settlement method and evidence (for example, bank transfer reference or documented cash settlement), settlement date, responsible staff, and receiving/paying account or cashbox where applicable.
- Permit corrections only through linked adjustment/reversal entries and a new statement version; never silently edit a finalized statement or erase its history.

### Reconciliation and dispute handling
- Compare NEXORA's records with counterparty statements and imported supporting records; support matching by unique remittance reference, amount, currency, date, and agreed identifiers.
- Flag missing entries, duplicate claims, amount or fee differences, FX differences, late items, and unmatched payments for human investigation.
- Provide dispute cases with reason, evidence, owner, status, communications log, resolution decision, and approval trail.
- Do not automatically write off, net, waive, or settle a discrepancy. Require documented authorization and retain the original disputed amount and resolution history.
- Provide period opening balance, activity, adjustments, payments/receipts, closing balance, aging, and a downloadable statement in supported formats.

### Accounting, security, and offline controls
- Reconcile the settlement subledger to remittance records, agent commission liabilities/expenses, cashboxes, bank accounts, and the general ledger under an approved accounting policy.
- Use Decimal amounts, currency-specific precision, immutable posted entries, atomic accounting effects, unique references, and idempotency keys to prevent duplicate settlement posting.
- Enforce organization, branch, counterparty, and role permissions for viewing statements, creating batches, approving adjustments, recording payments, resolving disputes, and exporting data.
- Log batch creation, statement issuance, acknowledgement, approval, payment/receipt, adjustment, dispute, reconciliation, and export events in the append-only audit trail.
- Offline-created settlement records and payment evidence must remain visibly pending until validated by the authoritative server. Do not allow duplicate settlement or conflicting batch closure across branches/devices; use explicit conflict resolution, never last-write-wins.
- AI may summarize exposure, aging, and reconciliation anomalies or recommend items for review; it must not approve batches, change commission terms, waive debts, settle balances, or initiate payments.

### Legal and contractual validation
- Validate each correspondent arrangement, permitted settlement method/currency, cross-border payment restrictions, AML/CTF checks, sanctions screening where applicable, tax treatment, record retention, and reporting duties with qualified Afghan legal/compliance advisers and relevant authorities.
- Define contract-specific settlement cycles, fees, exchange-rate basis, dispute windows, evidence standards, and responsibility for transfer costs before activation.
- This module records and controls contractual settlement obligations; it does not confer licensing or regulatory permission to conduct a remittance or foreign-exchange service.


## Wholesale Inter-Exchange FX Deals — Product Decision

NEXORA will support negotiated wholesale foreign-exchange deals between an exchange organization and approved exchange-business counterparties. A wholesale deal is a separately tracked commercial agreement; it must remain distinct from retail customer transactions and from remittance settlement records, while linking to the relevant accounting and settlement entries.

### Counterparties, quotes, and deal terms
- Maintain an approved counterparty profile and relationship status, with due-diligence documents, authorized contacts, contractual limits, permitted currencies, and organization/branch access controls.
- Record each deal with a unique reference, initiating and counterparty organizations, responsible staff, originating branch, deal date/time, currency pair, buy/sell direction, principal amount, agreed rate, quote source or negotiation reference, validity/expiry, and settlement terms.
- Capture the base and quote currency explicitly, including which party delivers and receives each currency. Never infer direction from a display label alone.
- Support negotiated rates that differ from ordinary retail rates, with configurable approval thresholds, rate validity, permitted spreads, and documented reasons for overrides.
- Attach contracts, confirmations, invoices, and correspondence in private document storage with access controls, encryption, versioning, and audit history.
- Support amendments before confirmation through versioned terms and approvals; after confirmation, changes require a linked amendment or cancellation/rebooking workflow with both parties' evidence where required.

### Deal lifecycle and execution
- Support states such as draft, quoted, awaiting internal approval, awaiting counterparty confirmation, confirmed, partially delivered, partially settled, settled, expired, cancelled, disputed, and closed.
- Record confirmation by authorized representatives, including timestamp, confirmation channel/reference, and evidence. Do not treat an unconfirmed quote as an executed deal.
- Support delivery and receipt in one or more installments when contractually agreed, tracking each currency leg separately with amount due, delivered, received, outstanding, due date, and evidence.
- Support agreed settlement methods such as approved cashbox or bank-account movements, with payment references and receiving-party acknowledgement.
- Prevent over-delivery, over-receipt, duplicate settlement, and completion while either currency leg remains outstanding, unless a documented contract rule and authorized adjustment explicitly resolve it.
- Handle failed, late, short, excess, returned, and disputed deliveries through controlled exception workflows; never silently alter the confirmed principal or rate.
- Cancellation after any partial delivery must calculate and document remaining obligations and require authorized reversal/compensation steps rather than deleting the original deal.

### Accounting, exposure, and reconciliation
- Snapshot the agreed rate, currencies, amounts, and applicable accounting policy on confirmation so later rate changes cannot rewrite the deal.
- Calculate realized/unrealized FX gain or loss only under a documented accounting policy, with valuation date, source rate, and approval where required. Distinguish contractual deal margin from accounting FX revaluation.
- Post each finalized delivery/settlement leg and related accounting effects atomically, with balanced double-entry entries, Decimal precision, currency-specific rounding, immutable posted records, and linked reversals/adjustments.
- Track counterparty exposure and limits by currency, maturity, branch, and outstanding delivery leg. Warn on limit breaches, overdue obligations, concentration, and unusual rate deviations.
- Reconcile deal confirmations and delivery evidence against cashboxes, bank accounts, counterparty statements, agent settlement ledgers where relevant, and the general ledger.
- Provide deal registers, maturity schedules, outstanding exposure, realized margin, FX gain/loss, counterparty performance, and exception reports with clear reporting currency and valuation basis.

### Approval, security, offline operation, and AI
- Separate permissions for quote, create, negotiate, approve, confirm, amend, deliver, receive, settle, cancel, dispute, reconcile, and export.
- Apply configurable maker-checker approval for high-value, unusual-rate, new-counterparty, limit-breaching, or otherwise sensitive deals; prohibit self-approval where separation of duties applies.
- Keep all counterparty data and documents organization-scoped; log access, confirmations, approvals, term amendments, deliveries, receipts, settlements, and exports in the append-only audit trail.
- Offline draft preparation may be allowed, but quotes must show their validity and confirmed execution or settlement must remain pending until authoritative validation. Prevent concurrent use of the same exposure/limit and duplicate currency delivery across branches.
- Use unique deal and operation IDs, idempotent processing, ordered state transitions, and explicit conflict/reconciliation queues; never use last-write-wins for confirmed deals or financial legs.
- AI may compare historical rates, flag unusual pricing, summarize exposure, and recommend human review. It must not negotiate binding terms, approve or confirm a deal, change a rate, initiate delivery, or settle either currency leg autonomously.

### Legal and contractual validation
- Verify that the exchange's license and approved operating model permit wholesale FX transactions with each proposed counterparty and currency.
- Validate counterparty due diligence, AML/CTF and sanctions controls where applicable, reporting, tax, documentation, record retention, and cross-border restrictions with qualified Afghan advisers and relevant authorities.
- Define contract templates, delivery deadlines, default/late-delivery remedies, dispute resolution, rate conventions, fees, and settlement evidence before production.
- This module is an operational recordkeeping and control capability; it does not grant permission to conduct unlicensed FX or money-transfer activity.


## Inter-Exchange Safekeeping and Entrusted Funds — Product Decision

NEXORA will support recording funds or foreign currency temporarily entrusted by one approved exchange counterparty to another, where the arrangement is lawful and contractually authorized. This is a custody/obligation record, not a completed exchange transaction, loan, deposit product, or permission to provide a regulated custody service.

### Entrustment record and evidence
- Record a unique reference, entrusting organization, receiving counterparty, authorized representatives, responsible branches and employees, amount, currency, denomination breakdown where relevant, purpose, custody location, delivery date/time, agreed return/delivery date, and contract terms.
- Identify the legal owner and the party authorized to receive the funds back; do not assume that the person delivering funds is necessarily the beneficial owner.
- Record the condition and verification of funds at handover, including counted amount, discrepancies, witnesses, and supporting evidence.
- Generate a bilingual/trilingual receipt in Dari, Pashto, or English that clearly states the currency, amount, parties, purpose, custody status, reference, and agreed conditions.
- Attach signed acknowledgements, agreements, and supporting documents in private encrypted storage with malware validation, restricted access, versioning, retention, and document-access audit.
- Require acknowledgement by authorized representatives of both parties; a draft or one-sided receipt must not be presented as mutually confirmed custody.

### Custody lifecycle and return
- Support draft, awaiting approval, awaiting counterparty acknowledgement, accepted/in custody, partially returned where explicitly agreed, returned, disputed, blocked/on-hold, overdue, and closed states.
- Record every handover, custody-location change, partial return, full return, discrepancy, hold, and dispute as an append-only event with actor, timestamp, evidence, reason, and correlation reference.
- Verify the authority and identity of the person receiving returned funds under the approved procedures; a QR code or receipt reference is only a record locator, not proof of identity or entitlement.
- Support return by installments only when the agreement permits it, with remaining custody balance recalculated atomically and over-return prevented.
- Send due-date and overdue alerts, but never automatically release or transfer funds when a date expires.
- Handle lost, damaged, short, excess, counterfeit-suspected, or disputed funds through documented investigation and approval workflows; never silently adjust the entrusted amount.
- Corrections after acceptance require linked adjustment/reversal events and supporting evidence, not deletion or rewriting of the original handover.

### Accounting, reconciliation, and protection
- Keep entrusted assets and corresponding custody obligations distinct from the receiving exchange's own working capital, revenue, customer balances, credit, and ordinary available cash.
- Define the approved accounting treatment for each arrangement, including custody location, asset recognition, liability recognition, and any segregation requirements.
- Reconcile entrusted amounts by counterparty, currency, location, age, and status against physical counts, cashbox custody records, and bank statements where applicable.
- Record and investigate shortages, excesses, and overdue returns; do not automatically net entrusted funds against unrelated debts or settlement balances.
- Use Decimal amounts, currency-specific precision, immutable posted accounting entries where applicable, atomic posting, unique references, and idempotency keys.
- Do not combine or convert currencies unless a separate, explicitly authorized FX transaction is agreed, disclosed, and recorded.

### Permissions, offline controls, and AI boundaries
- Separate permissions for creating, approving, acknowledging, viewing documents, recording handovers, returning funds, placing/releasing holds, resolving disputes, reconciling, and exporting.
- Require maker-checker approval for configurable value/risk thresholds and prohibit self-approval where separation of duties applies.
- Log all access, approvals, acknowledgements, custody movements, returns, adjustments, disputes, and exports in the append-only audit trail.
- Offline handover/return records must remain visibly pending until the authoritative server validates them. Prevent concurrent branches/devices from recording conflicting returns or custody balances; use unique operation IDs and explicit conflict resolution, never last-write-wins.
- AI may summarize outstanding custody obligations, identify overdue items, and flag unusual movements for human review. It must not accept, release, transfer, pledge, net, or otherwise move entrusted funds or close a custody obligation autonomously.

### Legal and contractual validation
- Before activation, verify that both parties are legally authorized to enter the specific custody arrangement and validate required contracts, disclosures, segregation, insurance (if any), AML/CTF controls, tax, reporting, dispute handling, and retention with qualified Afghan advisers and relevant authorities.
- Define permitted purposes, custody locations, handover verification, return deadlines, fees (if any), responsibility for loss, and dispute resolution in a signed agreement.
- Do not market this capability as banking, escrow, guaranteed safekeeping, or a regulated custody product unless the required legal authorization has been verified.
- This module records custody obligations and evidence; it does not itself grant legal authority to hold or transfer funds.

## Unidentified, Misrouted, Excess, and Short Cash Exception Management — Product Decision

NEXORA will provide a controlled exception register for funds whose ownership, purpose, or correct transaction allocation is temporarily unclear, including unexplained cash overages/shortages, misdirected receipts or payouts, and funds received without a reliable reference. This is an investigation and reconciliation workflow, not a separate source of revenue or permission to retain funds.

### Exception intake and classification
- Create a unique exception case with discovery date/time, organization, branch, cashbox/bank/account location, currency, amount, denomination details where relevant, discovering employee, and source operation/reference if known.
- Classify cases as unexplained cash surplus, cash shortage, misdirected receipt, misdirected payout, unidentified incoming funds, duplicate/uncertain payment, disputed ownership, or another configurable category.
- Record the observed facts separately from assumptions; never assign ownership or customer identity without verification.
- Link the case to relevant cash counts, transactions, remittances, customer/agent accounts, bank statements, receipts, CCTV or other evidence where lawfully available.
- Support attachments and investigation notes in private storage with role-scoped access, encryption, malware checks, and document-access audit.

### Investigation and resolution lifecycle
- Support states such as reported, under investigation, awaiting evidence, ownership identified, awaiting approval, resolved, transferred to verified owner, corrected by linked transaction, recognized as an approved accounting adjustment, disputed, escalated, and closed.
- Assign an investigation owner, due date, priority, and authorized reviewer; preserve a complete timeline of evidence, communications, findings, and decisions.
- Require identity/authority verification before returning or paying funds to a claimant. A receipt, QR code, or reference alone is not proof of ownership or entitlement.
- Support resolution by verified return, correction/reversal of a misallocated transaction, or a separately approved accounting treatment where applicable. Require documented reason and evidence.
- Cash shortages, surpluses, and unidentified funds must remain separately visible and must not be silently absorbed into income, expense, customer balances, or ordinary available cash.
- No automatic forfeiture, write-off, customer debit/credit, payout, or transfer is permitted merely because a case reaches a due date or remains unresolved.
- Once an exception is financially posted or closed, corrections must use linked reversal/adjustment records; preserve the original case and decision history.

### Accounting, reconciliation, and controls
- Keep exception amounts in a clearly designated suspense/clearing classification under an approved accounting policy until ownership and treatment are established; do not treat suspense balances as available working capital.
- Reconcile each case against physical cash counts, cashbox movements, bank statements, transaction ledgers, remittance records, and customer/agent statements as relevant.
- Prevent duplicate case creation and duplicate resolution using unique references, idempotency keys, source-operation links, and duplicate detection; suspected matches require human review.
- Support aging, unresolved-case, branch, currency, category, responsible-employee, and root-cause reports. Show gross amounts and currencies separately; never implicitly net different currencies.
- Require maker-checker approval for configurable thresholds, write-offs, customer-impacting corrections, and any release/return of funds.

### Security, offline operation, and AI boundaries
- Define separate permissions for reporting, viewing evidence, investigating, assigning, approving, returning funds, posting adjustments, escalating, and closing cases.
- Record every case creation, evidence access, status change, approval, payment/return, adjustment, export, and closure in the append-only audit trail.
- Offline-created cases may be captured locally, but any ownership decision, payout, ledger adjustment, or final closure must remain pending until authoritative validation. Use unique operation IDs and explicit conflict resolution; never last-write-wins for financial outcomes.
- AI may group similar exceptions, summarize evidence, identify likely duplicate records, and suggest investigation priorities with supporting references and confidence. AI must not determine legal ownership, accuse an employee/customer, approve a write-off, or release/transfer funds autonomously.

### Legal and operational validation
- Define procedures for customer notification, unclaimed funds, disputed ownership, escalation, reporting, retention, and eventual disposition in accordance with applicable Afghan law, DAB requirements, and the exchange's approved compliance policies.
- Validate accounting treatment and authority for any suspense account, write-off, return, or unclaimed-funds process with qualified local accounting, legal, and compliance advisers before production.
- This feature provides internal exception tracking and reconciliation controls; it does not authorize the exchange to retain, confiscate, or use funds whose ownership is unresolved.

## Erroneous Transaction Correction, Reversal, and Refund Workflow — Product Decision

NEXORA will provide a controlled workflow for correcting incorrectly recorded or executed exchange transactions, including wrong amounts, currencies, customer/counterparty allocation, rates, fees, and mistaken cash delivery or receipt. Posted financial records remain immutable: correction is performed through linked reversal, refund, or adjustment entries, never by silently editing or deleting the original transaction.

### Error reporting and case review
- Allow authorized staff to raise a correction case linked to the original transaction, receipt, customer, branch, cashbox, and related accounting entries.
- Capture the error category, reported facts, discovery time, responsible staff, explanation, requested remedy, and supporting evidence.
- Distinguish data-entry errors discovered before posting from errors discovered after posting or after funds have physically changed hands.
- Show the original transaction and its current state clearly; prevent a correction request from being mistaken for an already approved refund or reversal.
- Support review, request-for-information, approved, rejected, partially corrected, reversed/refunded, and closed states with a full decision timeline.

### Authorization and execution
- Enforce role- and branch-scoped permissions for requesting, reviewing, approving, executing, and reconciling corrections.
- Apply configurable maker-checker thresholds and prohibit self-approval where separation of duties is required.
- Before approval, validate the original transaction state, available balances, cashbox/bank position, customer or counterparty identity, and whether funds were actually delivered or received.
- A refund or return of physical funds must record the recipient, identity/authority verification, amount, currency, delivery method, date/time, and acknowledgement evidence.
- Support full and partial reversals/refunds only under explicit policy; calculate the remaining obligation and prevent over-refund or duplicate payment.
- If the error can be safely corrected before posting, preserve the draft/change history and require the normal posting approval. If already posted, create linked reversal/adjustment entries and, where needed, a new corrected transaction.
- Generate a new correction/refund receipt that references the original receipt and clearly labels the action; never replace or erase the original receipt or transaction history.

### Accounting integrity and reconciliation
- Execute each approved correction and its accounting effects atomically using balanced double-entry postings, Decimal amounts, currency-specific precision, and immutable ledger entries.
- Preserve the original rate, fees, currency, amounts, and accounting snapshot; record the exact reversal/adjustment calculation and any separately approved replacement terms.
- Do not assume a ledger reversal automatically returns physical cash. Reconcile the accounting correction with the actual cashbox, bank, customer account, remittance, or counterparty movement.
- Use unique correction IDs, idempotency keys, and source links to prevent duplicate reversals, refunds, or replacement postings during retries and synchronization.
- Require explicit handling of fees, FX differences, customer balances, and partial settlement under a documented accounting policy; never silently net different currencies.
- Provide reports for correction reasons, frequency, values, staff/branch patterns, approval delays, refunds, and unresolved reconciliation differences.

### Offline, audit, and AI safeguards
- Offline staff may prepare a correction request and attach evidence, but approval, ledger reversal, customer balance change, and payout/refund must remain pending until authoritative validation according to the organization's offline authority policy.
- Prevent concurrent branches/devices from correcting or refunding the same transaction; use version checks, idempotency, and an explicit conflict queue, never last-write-wins.
- Audit the request, evidence access, review, approval/rejection, reversal, refund delivery, replacement transaction, receipt generation, and reconciliation, including actor, timestamp, branch, device, and correlation ID.
- AI may classify the error, summarize evidence, and suggest checks. It must not approve a correction, alter posted records, initiate a refund, or release funds autonomously.

### Legal and operational validation
- Define customer notification, complaint handling, refund deadlines, evidence standards, staff accountability, and record-retention procedures under applicable Afghan law and the exchange's approved policies.
- Validate the accounting and legal treatment of reversals, refunds, customer compensation, and foreign-currency differences with qualified local advisers before production.
- This workflow is a controlled correction mechanism; it does not authorize unauthorized deductions, confiscation, or movement of customer funds.

## Suspicious and Unusual Activity Monitoring — Product Decision

NEXORA will provide configurable, explainable monitoring to identify transactions and operational patterns that may warrant review by authorized compliance, security, or management staff. Alerts are risk indicators for human investigation, not findings of wrongdoing and not automatic proof of fraud or misconduct.

### Detection coverage and alert creation
- Support configurable rules and analytical indicators for unusual transaction amounts or frequency, repeated similar transactions, unusual currency/rate/fee patterns, activity outside expected business hours, rapid reversals/refunds, unusual cash movements, limit breaches, and deviations from a customer's or employee's established activity patterns.
- Correlate relevant events across transactions, remittances, customer and counterparty records, cashboxes, branches, devices, approvals, and account-access events only where the user and monitoring service are authorized to access them.
- Allow thresholds and detection windows to be configured by organization, currency, branch, transaction type, and risk policy; retain rule versions and effective dates.
- Each alert must include the triggering indicators, linked record references, observed values, comparison baseline or rule, event time, severity, and explanation of why review is suggested.
- Distinguish rule-based alerts from statistical or AI-generated signals, and display confidence/limitations for analytical indicators. Avoid opaque risk scores as the sole basis for action.
- Support alert deduplication, grouping of related events, severity, assignment, due dates, escalation, and statuses such as new, triaged, under review, awaiting information, escalated, cleared, and confirmed policy breach.

### Human investigation and fair handling
- Route alerts to authorized compliance/security reviewers according to organization and branch scope; restrict sensitive investigation details to designated roles.
- Allow reviewers to record findings, evidence, explanations, customer/staff responses where appropriate, decisions, and follow-up actions.
- Provide outcomes such as no issue identified, false positive, policy exception, further monitoring, or referred for formal compliance review.
- Do not label a customer or employee as criminal, fraudulent, or guilty solely because an alert was generated.
- Do not automatically freeze accounts, block transactions, change limits, reject customers, discipline employees, or report a person to an authority based only on an algorithmic alert. Any protective hold or regulatory escalation must follow separately approved human procedures and applicable law.
- Support maker-checker approval for consequential actions and preserve the rationale, authority, and evidence for each decision.

### Privacy, security, audit, and reporting
- Apply data minimization, purpose limitation, retention schedules, encryption, and strict role-based access to alerts, profiles, and investigation evidence.
- Record alert creation, viewing of sensitive details, assignment, evidence access, decisions, escalations, exports, and closure in the append-only audit trail.
- Protect monitoring rules and thresholds from unauthorized changes; require approval and audit for rule creation, modification, activation, and retirement.
- Provide reports on alert volumes, categories, aging, dispositions, false-positive rates, branch trends, and review workload without presenting unverified alerts as confirmed misconduct.
- Ensure reports and exports obey the same organization, branch, and field-level permissions as operational screens.

### Offline and AI safeguards
- Local installations may run approved detection rules against locally available data; label alerts as local/provisional until required synchronization and reconciliation are complete.
- Synchronize alert IDs, source-event references, rule versions, and review states idempotently. Merge review histories explicitly; never use last-write-wins to overwrite investigation decisions.
- AI may explain a rule trigger, summarize authorized evidence, group related alerts, and prioritize human review with clear supporting references and limitations.
- AI must not independently accuse a person, determine legal guilt, approve or execute a transaction hold, freeze funds, change limits, close a case as misconduct, or make a regulatory filing.
- Prevent prompt injection and data leakage from customer documents or external content; enforce authorization before retrieval and again before displaying any result.

### Legal and compliance validation
- Validate monitoring scenarios, reporting thresholds, record retention, privacy notices, escalation routes, sanctions/AML controls where applicable, and any mandatory reporting obligations against current Afghan law, DAB requirements, and the exchange's approved compliance program.
- Tune and periodically review detection rules for local operating patterns, bias, drift, false positives, and missed alerts; maintain documented ownership and approval for each rule set.
- This feature provides decision support and case management; it does not replace the exchange's compliance officer, legal obligations, or regulator-directed processes.

## Customer Complaints and Dispute Case Management — Product Decision

NEXORA will provide a structured, traceable workflow for receiving, investigating, resolving, and reporting customer complaints about exchange services and related operations. The module is a case-management tool and does not replace legally required complaint channels, ombuds processes, or regulatory reporting.

### Complaint intake and categorization
- Create a unique complaint reference and capture submission date/time, organization, branch, channel, complainant/customer reference, preferred contact method, language, and a concise description.
- Support configurable categories including transaction amount or currency error, rate or fee dispute, delayed or failed remittance, payout/collection issue, cash discrepancy, customer-account balance dispute, staff conduct, service quality, suspected unauthorized activity, and other categories.
- Allow authorized staff to link complaints to transactions, receipts, remittances, customer accounts, employees, agents, branches, and existing exception or suspicious-activity cases.
- Accept supporting documents and evidence through private protected storage with encryption, malware validation, file-size/type limits, and restricted access.
- Support complaints submitted in Dari, Pashto, and English, with accessible status messages and acknowledgement receipts in the selected language.
- Record complaints received in person, by phone, or through approved digital channels; record the receiving employee and preserve the original complaint wording where appropriate.

### Case workflow, ownership, and response
- Support configurable statuses such as received, acknowledged, triaged, assigned, under investigation, awaiting customer information, awaiting counterparty response, proposed resolution, awaiting approval, resolved, rejected with reasons, escalated, reopened, and closed.
- Assign a responsible case owner, reviewing manager, priority, target response/resolution dates, and escalation path according to configurable service standards.
- Provide a chronological communication log for customer contact, requests for information, responses, internal notes, and decisions; clearly distinguish internal confidential notes from customer-visible messages.
- Send acknowledgement and status notifications through enabled channels, subject to customer consent and privacy policy; do not expose sensitive complaint details in notifications.
- Allow the customer to receive a tracking reference and permitted status updates without granting access to internal investigation material.
- Support reopening within a configurable period or when new evidence is submitted, retaining the prior resolution and full history.

### Investigation, resolution, and financial safeguards
- Record findings, evidence reviewed, relevant policy/contract terms, customer response, root cause, proposed remedy, and reasoned final decision.
- Support outcomes such as explanation provided, correction requested, transaction reversal/refund workflow initiated, fee adjustment proposed, remittance traced, service recovery, no issue found, referred to compliance, or escalated externally where required.
- Any refund, fee adjustment, ledger correction, payout, or movement of funds must use its separate authorized financial workflow and approval controls; resolving a complaint must not itself post money or change a financial record.
- Require maker-checker approval for material financial remedies and prohibit self-approval where separation of duties applies.
- Do not retaliate against complainants or automatically classify a complaint as false or malicious because it is unsubstantiated.
- Support urgent escalation for safety, suspected fraud, vulnerable customers, or regulatory deadlines under the exchange's approved procedures.

### Permissions, privacy, audit, and reporting
- Define separate permissions for intake, viewing, assignment, investigation, customer communication, financial remedy recommendation, approval, escalation, export, and closure.
- Restrict access to complaint identity, attachments, staff-related allegations, and compliance-sensitive details by organization, branch, and role; apply data minimization and retention policies.
- Keep customer-visible messages separate from internal notes and redact sensitive information from exports and notifications.
- Audit complaint creation, access, assignment, evidence handling, communications, status changes, decisions, approvals, exports, and closure in the append-only audit trail.
- Provide reports by category, branch, channel, age, status, resolution time, root cause, repeat issue, reopened cases, and customer feedback; enforce the same permissions on reports and exports.

### Offline and AI safeguards
- Permit offline intake where configured, but label the case as locally recorded/pending synchronization until accepted by the authoritative server.
- Use unique complaint IDs, idempotent submission, explicit conflict handling, and preserved communication history; do not overwrite case decisions using last-write-wins.
- AI may translate, summarize, classify, identify duplicate complaints, and suggest routing or response drafts for human review. It must not decide liability, reject a complaint autonomously, promise compensation, disclose confidential investigation details, or execute financial remedies.
- Enforce permission checks before AI retrieves complaint data and again before displaying generated summaries or drafts.

### Legal and operational validation
- Validate required complaint acknowledgement, response timelines, escalation, consumer disclosures, privacy, record retention, and external reporting obligations under applicable Afghan law, DAB requirements, and the exchange's approved policies.
- Define service standards and escalation ownership before launch; configurable internal targets must not be represented as statutory deadlines unless verified.
- This module provides internal complaint tracking and resolution evidence; it does not replace required legal or regulatory complaint-handling obligations.

## Customer Segmentation and VIP Relationship Management — Product Decision

NEXORA will support configurable customer segments and service profiles, such as standard, business, wholesale, and VIP. Segmentation is an operational relationship-management feature; it must not replace KYC, AML/CTF risk classification, legal customer categories, or transaction approval rules.

### Customer segments and profiles
- Allow authorized organization administrators to define, rename, activate, and retire customer segments, with descriptions, eligibility criteria, and effective dates.
- Provide configurable default segments such as standard, business, wholesale, and VIP, while allowing each exchange to adapt labels and criteria to its operating policy.
- Store a customer's current segment and dated segment history, including who assigned or changed it, the effective date, reason, and any required approval.
- Support customer-specific service notes and preferences, with privacy-aware access and no storage of unnecessary sensitive personal details.
- Keep relationship segment, KYC status, AML/CTF risk rating, sanctions results, credit eligibility, and transaction limits as distinct fields and decision processes. VIP status must never bypass identity checks, due diligence, limits, approvals, or monitoring.

### Eligibility, review, and service handling
- Allow configurable, explainable criteria for segment recommendations, such as verified relationship duration, historical transaction volume, frequency, and approved commercial agreements.
- Show the calculation period, currencies, data sources, exclusions, and effective date for any volume-based metric; do not combine currencies without an explicitly defined valuation basis.
- Permit authorized staff to propose a segment change, with approval for configurable sensitive changes and maker-checker separation where required.
- Support periodic review, expiry, downgrade, suspension, and reassignment with a recorded reason and customer communication where appropriate.
- Define optional service handling such as assigned relationship contact, appointment preference, service queue priority, or tailored reporting, subject to branch capacity and fair-treatment policy.
- Do not promise preferential rates, waive fees, extend credit, increase transaction limits, or bypass controls merely because a customer is VIP. Any such commercial term must use its separate approved workflow and contract.

### Reporting and customer privacy
- Provide segment-based reports for customer counts, transaction activity, volume by currency, relationship history, service usage, complaints, and retention trends.
- Apply organization, branch, role, and field-level authorization to customer segment data and all reports/exports.
- Avoid exposing VIP status or sensitive customer classifications to unauthorized employees or in public-facing receipts.
- Record segment creation, assignment, review, override, access to restricted notes, and exports in the append-only audit trail.

### Offline and AI safeguards
- Cache only the segment and service information needed by an authorized branch, with encryption and revocation-aware synchronization.
- Synchronize segment changes with versioning and explicit conflict handling; preserve approval history and do not use last-write-wins for approved changes.
- AI may summarize relationship history and suggest a segment for human review, with the evidence period and calculation basis displayed.
- AI must not independently assign VIP status, change commercial terms, approve credit, waive compliance checks, or alter transaction limits.

### Legal and policy validation
- Validate customer classification, fair-treatment expectations, privacy notices, profiling rules, retention, and any commercial benefits under applicable Afghan law and the exchange's approved policies.
- Ensure segment criteria are documented, consistently applied, periodically reviewed, and do not serve as a proxy for protected or sensitive personal characteristics.
- This feature organizes customer relationships and service levels; it does not confer regulatory status or exemption from compliance obligations.

## Exchange Rate Board, Display, and Print Layouts — Product Decision

NEXORA will provide a configurable exchange-rate board for displaying approved buy and sell rates across supported currencies. The board is intended for in-branch customer information, internal monitoring, printing, and compatible television/monitor displays.

### Rate board content and configuration
- Display currency name/code, buy rate, sell rate, applicable unit, effective time, and last update time.
- Support organization-wide and branch-specific published rate boards, using only rates approved for the relevant scope.
- Allow authorized administrators to configure which currencies appear, their order, labels, decimal precision, rounding presentation, and optional explanatory notes.
- Clearly distinguish buy and sell rates; never show an indicative, expired, draft, or pending-approval rate as an active approved rate.
- Show the rate's effective timestamp and a visible stale/expired indicator when its configured validity period has elapsed.
- Support the organization's selected display language (Dari, Pashto, or English), correct RTL/LTR layout, localized digits where configured, and readable typography.
- Allow an optional public-facing disclaimer that displayed rates are indicative or subject to confirmation, where required by policy.

### Screen and print formats
- Provide responsive layouts for desktop, tablet, and mobile screens.
- Provide a dedicated full-screen mode suitable for branch televisions and monitors, with configurable refresh behavior and no exposure of private customer or transaction data.
- Provide print-friendly layouts for paper display boards and PDF export, with print date/time, branch/organization identity, language, and rate validity information.
- Support configurable page sizes and compact or large-type layouts; printed/PDF output must remain readable and must not inherit dark-mode backgrounds.
- Permit optional organization logo and approved branding, while ensuring that branding does not obscure rates or validity notices.

### Publication, approvals, and reliability
- Only rates that have passed the configured rate approval workflow may be published to customer-facing boards.
- Preserve rate history and publication history, including who approved/published a rate, scope, and effective period.
- Provide controlled manual refresh and configurable automatic refresh; display the last successful refresh time.
- In offline mode, show the last locally available approved rate together with its original timestamp and an explicit offline/stale status; never imply that it is current.
- Keep board display read-only: viewing, printing, or exporting the board must not create or execute a transaction or modify a rate.
- Apply role permissions to configuration, publication, PDF export, and print actions; record administrative changes and publication events in audit logs.

### Security and AI boundaries
- Public or customer-visible display mode must expose only the approved rate-board fields, not internal margins, approval comments, user details, or other confidential configuration.
- Protect management endpoints with authentication, authorization, rate limiting, and tenant/branch scoping.
- AI may summarize rate movements or suggest presentation choices, but cannot publish, approve, or change rates.
- Validate display and print content against the same approved rate source used by the transaction workflow; the rate board is informational and does not itself reserve or guarantee a rate.

## Cashier Performance and Daily Activity Reports — Product Decision

NEXORA will provide separate, permission-controlled daily and period-based activity reports for each cashier. These reports support operational oversight and reconciliation; performance indicators must be interpreted in context and must not replace formal accounting, audit, or investigation procedures.

### Cashier activity metrics
- Report transaction counts, completed transaction volumes, and buy/sell totals, grouped by currency and transaction type.
- Show transaction statuses separately, including posted/completed, pending approval, pending synchronization, reversed/refunded, and cancelled; cancelled or reversed transactions must not be counted as completed business volume.
- Show cashier-attributed fees and realized profit only where the accounting model can reliably attribute them; clearly state calculation basis, reporting currency, exchange-rate conversion method, and reporting period.
- Show opening and closing cashbox balances by currency, cash inflows/outflows, approved cashbox transfers, and expected closing balances.
- Show physical count results, overages/shortages, unresolved differences, and linked reconciliation cases.
- Provide comparisons across days, shifts, cashiers, and branches where the viewer has the required permissions.

### Attribution and operational controls
- Attribute each transaction and cashbox movement to the authenticated actor who performed it, while retaining separate fields for approver, posting actor, device, branch, and any delegated or supervised action.
- Preserve immutable transaction and audit history; corrections must use linked reversal or adjustment records rather than editing historical activity.
- Distinguish cashier activity from accounting ownership and profit attribution; do not assume that transaction volume equals profit or employee performance.
- Support configurable shifts and cashier handover records, including opening count, closing count, cashbox responsibility, and acknowledgements by the outgoing/incoming cashier.
- Allow authorized supervisors to review and approve cash-count discrepancies, with evidence, reason codes, resolution status, and audit trail.

### Reports, exports, and access
- Provide daily, weekly, monthly, custom-period, and shift-based reports with filters for branch, cashier, currency, transaction type, and status.
- Provide printable reports and controlled PDF/Excel/CSV exports, including generated timestamp, reporting period, selected filters, and reporting currency where applicable.
- Enforce organization, branch, role, and field-level permissions on dashboards, drilldowns, search, and exports. Cashiers see only their authorized own activity; supervisors see permitted branch activity; organization administrators can view consolidated activity.
- Record report generation and sensitive exports in the append-only audit trail.

### Offline, reconciliation, and AI safeguards
- Mark locally recorded, pending-sync, and server-reconciled activity distinctly; never present pending offline totals as final reconciled balances.
- Use stable transaction identifiers and idempotent synchronization to prevent duplicate activity or double counting.
- Reconcile cashier reports against cashbox ledgers and the general ledger; disclose unresolved differences and excluded records.
- AI may summarize trends and flag unusual activity for human review, showing evidence and time range.
- AI must not independently accuse staff, determine misconduct, alter balances, approve discrepancies, or change compensation.

### Policy and fairness
- Document metric definitions and apply them consistently across branches and reporting periods.
- Account for shift length, assigned duties, currency mix, branch traffic, approved leave, and system downtime when comparing employees.
- Restrict sensitive employee reports to authorized roles and follow applicable Afghan employment, privacy, and records-retention requirements.



## Work Shifts, Attendance, and Cashier Handover — Product Decision

NEXORA will support configurable work shifts for cashiers and other staff, with shift-level operational tracking and controlled cashbox handover. Shift records are operational records and do not replace payroll, attendance, or accounting source records.

### Shift configuration and assignment
- Allow authorized administrators to define reusable shift templates, such as morning and evening, with configurable names, planned start/end times, breaks, applicable branches, and effective dates.
- Assign employees to shifts individually or through approved schedules; support rotating schedules, overnight shifts, exceptional changes, and temporary replacements.
- Keep planned shift times separate from actual clock-in and clock-out timestamps.
- Record schedule creation and changes with the responsible actor, reason, effective period, and audit history.
- Prevent unauthorized users from changing their own approved schedules or altering historical attendance records.

### Attendance and shift lifecycle
- Record actual shift start and end, late arrival, early departure, absence, break periods, and approved overtime where enabled.
- Support explicit states such as scheduled, started, on break, completed, missed, cancelled, and awaiting review.
- Permit authorized corrections through a reasoned, audited adjustment workflow; preserve the original timestamp and correction history.
- Support offline attendance capture only where configured, with device identity, timestamp provenance, pending-sync status, and duplicate protection. Clearly distinguish locally recorded times from server-verified records.
- Do not treat device time alone as tamper-proof evidence; define trusted time and exception-review policies for offline devices.

### Cashbox opening, closing, and handover
- Where a shift includes cashbox responsibility, capture opening count by currency, assigned cashbox, responsible cashier, and any opening discrepancy.
- At shift end, record closing physical counts by currency, expected ledger balances, overage/shortage, unresolved items, and supporting notes or evidence.
- Support handover between outgoing and incoming cashiers, including both parties' acknowledgements, handover timestamp, cashbox and currency balances, pending transactions, and unresolved discrepancies.
- Require supervisor review or approval for configured discrepancies and exceptional handovers; prohibit a handover record from silently changing ledger balances.
- Keep cashbox counts, movements, and financial postings in the cash-management/accounting workflows. Shift completion alone must not post or alter money.

### Shift reports, permissions, and payroll integration
- Provide reports by employee, branch, shift, date range, attendance status, transaction activity, and cashbox reconciliation status.
- Show planned versus actual hours, lateness, absence, approved breaks, overtime, and shift-level transaction totals with clear definitions.
- Separate attendance metrics from cashier transaction metrics and accounting profit attribution.
- Restrict employee attendance, payroll-related data, and shift reports by organization, branch, and granular role permissions; audit sensitive views and exports.
- Allow approved attendance and overtime summaries to be supplied to payroll as inputs, but require payroll validation and approval before any salary calculation or accounting posting.
- Support PDF, Excel, and CSV exports subject to permissions and privacy controls.

### Offline, AI, and policy safeguards
- Synchronize shift and attendance events using stable IDs, idempotent processing, versioning, and explicit conflict review; do not use last-write-wins to overwrite approved attendance or handover decisions.
- Display pending-sync, server-verified, and reconciled statuses distinctly in reports.
- AI may summarize shift coverage, identify unusual attendance patterns, or flag reconciliation items for human review, with evidence and time range.
- AI must not independently mark an employee absent, approve overtime, alter attendance, settle cash discrepancies, change compensation, or post financial entries.
- Validate working-hour limits, overtime, breaks, leave, biometric restrictions (if ever considered), employee privacy, and record-retention rules against applicable Afghan labor law and approved organizational policy before production use.


## Work Calendar, Public Holidays, and Branch Closures — Product Decision

NEXORA will provide organization and branch work calendars to manage scheduled working days, public holidays, exchange-specific closures, and exceptional operating hours. Calendar entries inform scheduling and attendance but do not automatically change payroll or financial posting rules.

### Calendar configuration
- Provide an organization-wide default work calendar and allow authorized administrators to define branch-specific calendars and exceptions.
- Support recurring weekly working patterns, normal opening/closing hours, weekends, split schedules, and special operating hours.
- Allow authorized users to add, edit before activation, publish, and retire calendar entries with an effective date, scope, reason, creator, and audit history.
- Support calendar categories such as Afghanistan public holidays, organization-declared closures, branch-specific closures, shortened working days, and special opening days.
- Maintain calendar years and versioned entries so historical attendance and reports continue to use the calendar version that applied at the time.
- Permit official-holiday entries to be imported from an approved source or entered manually by an authorized administrator. Record source, verification date, and approver; do not treat unverified dates as official.
- Account for dates whose observance may depend on lunar-calendar announcements or later government notices. Allow authorized updates and preserve the prior published version and change history.

### Scheduling and attendance integration
- Show holidays, closures, working days, and exceptional hours in staff and branch calendars.
- Use the applicable branch calendar when preparing employee shift schedules and identifying scheduled versus non-working days.
- Distinguish a public holiday from an employee's approved leave, absence, rest day, or an unscheduled branch closure.
- Allow authorized exceptions for a branch to open on a normally closed day or close on a normally open day, with reason and approval where configured.
- Recalculate future schedules only under an explicit authorized action; never silently rewrite completed shifts or historical attendance.
- Provide calendar views by organization, branch, employee, and date range, with localized Dari, Pashto, and English labels and correct RTL/LTR presentation.

### Permissions, notifications, and reporting
- Restrict calendar creation, publication, overrides, and historical changes to designated roles and branch scopes.
- Notify affected staff about published holidays, closures, changed operating hours, and schedule impacts through enabled in-app notification channels.
- Provide reports for working days, closures, holiday coverage, branch operating hours, and shifts affected by calendar changes.
- Apply organization/branch permissions to calendar views and exports; audit publication, overrides, notifications, and sensitive exports.

### Offline, AI, and legal safeguards
- Cache the published calendar version required by each authorized branch and clearly show its version and last synchronization time while offline.
- Synchronize calendar updates with versioning and explicit conflict handling; preserve publication and approval history rather than using last-write-wins for published calendars.
- AI may summarize upcoming closures or identify scheduling conflicts for human review, but must not independently declare a public holiday or change an approved work calendar.
- Validate official holiday sources, labor treatment of public holidays, overtime/pay entitlements, weekly rest requirements, and record-retention rules against current Afghan law and authoritative government announcements before production use.


## Employee Leave Requests and Approval Management — Product Decision

NEXORA will provide a controlled employee leave-request workflow integrated with work schedules, attendance, and payroll inputs. Leave approval records are operational HR records; approval alone must not create a payroll or accounting posting.

### Leave types and request submission
- Support configurable leave types, such as annual leave, sick leave, emergency leave, unpaid leave, maternity/paternity leave, and other organization-defined categories, subject to applicable law.
- Allow employees to submit requests with leave type, start/end dates and times, partial-day duration where supported, reason or note, contact details during leave if policy requires, and optional supporting documents.
- Support requests for consecutive days, hourly leave, and half-day leave where enabled by organizational policy.
- Show the employee's applicable work calendar, scheduled shifts, weekends, and public holidays when calculating requested working days; clearly distinguish calendar days from working days.
- Validate required fields, overlapping requests, available balances where configured, submission deadlines, and branch/role-specific policies.
- Allow employees to view their own request history and current status without exposing other employees' private leave details.

### Review and approval workflow
- Support configurable statuses such as draft, submitted, awaiting manager review, awaiting HR review, approved, partially approved, rejected, withdrawn, cancelled, and completed.
- Route requests to the appropriate branch manager, HR role, or additional approver according to organization policy and employee scope.
- Support approval, rejection, request for clarification, and partial approval with recorded reason, actor, timestamp, and decision history.
- Enforce maker-checker rules where required and prevent an employee from approving their own leave request.
- Allow withdrawal or amendment requests under configurable rules; preserve the original request and all prior decisions.
- Provide escalation and reminders for requests awaiting review, without automatically approving overdue requests.

### Leave balances, documents, and attendance integration
- Where leave balances are enabled, track opening entitlement, accruals, approved usage, adjustments, carry-over, expiry, and remaining balance by leave type and applicable period.
- Make balance calculation rules configurable and versioned; distinguish estimated balances from HR-verified balances.
- Store supporting documents in private protected storage with encryption, malware validation, file type/size limits, and restricted access. Sensitive medical information must have stricter permissions and must not appear in ordinary reports.
- Once approved, reflect leave in the employee schedule and attendance view, distinguishing approved leave from absence, public holiday, rest day, and branch closure.
- Preserve attendance history and prevent approved leave from silently rewriting already finalized attendance or payroll periods.
- Provide approved leave summaries as inputs to payroll only after HR validation; payroll calculation and accounting posting remain separate controlled workflows.

### Permissions, reporting, and notifications
- Employees may create and view their own requests; designated managers and HR staff may review requests only within authorized organization/branch scopes.
- Define separate permissions for viewing sensitive attachments, editing leave policies, adjusting balances, approving, rejecting, exporting, and auditing.
- Notify employees and relevant approvers when a request is submitted, updated, decided, withdrawn, or approaching its start date.
- Provide reports by employee, branch, leave type, period, status, utilization, pending requests, and staffing coverage, with privacy-aware aggregation.
- Apply role and branch permissions to dashboards, search, exports, and document access; audit decisions, balance adjustments, attachment access, and exports.

### Offline, AI, and legal safeguards
- Permit offline request drafting/submission only where configured; mark locally recorded requests as pending synchronization until accepted by the authoritative server.
- Use stable request IDs, idempotent synchronization, versioning, and explicit conflict review; never use last-write-wins to overwrite approvals, rejections, or verified leave balances.
- AI may summarize leave coverage, identify schedule conflicts, and help draft explanations for human review, but must not approve/reject requests or alter leave balances.
- Validate leave entitlements, categories, documentation requirements, privacy of medical data, public-holiday treatment, carry-over, and approval obligations against current Afghan labor law and approved organizational policy before production use.


## Employee Payroll and Salary Management — Product Decision

NEXORA will include a configurable payroll module for managing employee compensation. Payroll calculations must be reviewable, period-based, permission-controlled, and kept separate from the approval of HR inputs and the final accounting posting.

### Employee compensation profiles
- Maintain an effective-dated compensation profile for each employee, including base salary, currency, pay frequency, start/end dates, branch or cost center, and approved compensation components.
- Support monthly, weekly, daily, hourly, and other organization-configured pay schedules where legally appropriate.
- Keep salary history and approved changes; do not overwrite prior-period compensation records.
- Restrict access to salary details to the employee where policy allows, authorized HR/payroll staff, and designated approvers.

### Earnings, deductions, and advances
- Support configurable earning components such as base salary, overtime, bonuses, allowances, commissions, and other approved additions.
- Support configurable deductions such as unpaid leave, approved advances/loans, absence adjustments, and legally required deductions.
- Calculate overtime and attendance-related adjustments only from verified schedules, approved timesheets, and authorized HR inputs.
- Record salary advances and employee loans with amount, currency, date, approval, repayment schedule, outstanding balance, and links to payroll deductions.
- Prevent duplicate or overlapping earning/deduction entries and require reasons and evidence for manual adjustments.
- Version payroll rules and component definitions so historical payroll can be reproduced accurately.

### Payroll periods and processing workflow
- Support configurable payroll periods and a controlled workflow: draft, calculated, under review, approved, posted, partially paid, paid, reversed, and closed.
- Generate a payroll run from eligible employees and validated inputs for a defined organization/branch and period.
- Show gross earnings, each deduction, net pay, currency, calculation details, and exceptions for every employee.
- Validate missing attendance, unapproved leave, overlapping periods, inactive employees, duplicate runs, and unusual changes before approval.
- Support maker-checker approval, separation of payroll preparation and approval, and configurable thresholds for additional review.
- Permit controlled recalculation before posting; after posting, corrections must use linked adjustment or reversal records rather than editing finalized payroll.
- Lock closed periods against unauthorized changes and preserve a complete processing and approval history.

### Payslips and payments
- Generate an individual payslip for each employee showing the pay period, earnings, deductions, advances/repayments, net amount, currency, payment status, and authorized employer details.
- Provide secure employee access to their own payslips and controlled PDF/print/export options.
- Record payment method, payment date, paying account or cashbox reference, transaction reference, amount, currency, and payment confirmation.
- Support full and partial payments where policy permits; distinguish calculated, approved, posted, and actually paid amounts.
- Reconcile payroll liabilities and payments; unpaid payroll remains a liability and must not be marked paid without verified settlement evidence.
- Protect payslip and salary exports with role-based access and audit logging.

### Accounting, reports, and controls
- Integrate approved payroll with double-entry accounting through balanced, atomic journal entries using configured salary expense, deductions, advances, and payable accounts.
- Prevent duplicate accounting postings through unique payroll-run and posting references and idempotent processing.
- Provide reports by period, branch, employee, component, currency, payment status, outstanding liability, and payroll cost trends.
- Apply organization and branch scope to reports, dashboards, search, and exports; mask or aggregate sensitive salary data where detailed access is not authorized.
- Audit compensation changes, payroll calculations, manual adjustments, approvals, payslip access, exports, postings, and payment confirmations.

### Offline, AI, and legal safeguards
- Offline payroll preparation may use locally cached, authorized inputs, but final approval, authoritative posting, and payment confirmation require the configured authoritative server workflow.
- Synchronize payroll using stable identifiers, idempotency, version checks, and explicit conflict handling; never resolve conflicting finalized payroll or payment records by last-write-wins.
- AI may explain payroll variances, flag unusual changes, and help forecast payroll costs, but must not change compensation, approve payroll, post journals, or confirm payments.
- Validate minimum wage, overtime, leave-related pay, tax and social contribution obligations, payslip requirements, payment timing, and employee privacy against current Afghan law and approved policy before production deployment.


## Employee Loans and Financial Assistance — Product Decision

NEXORA will support controlled employee loans and financial assistance, integrated with employee records and payroll deductions. This feature is an internal employer-employee obligation workflow; it must not be confused with customer lending or public financial services.

### Loan and assistance records
- Allow authorized HR or finance staff to create an employee loan or assistance request/record with employee, amount, currency, purpose/category, request date, proposed disbursement date, and supporting documents.
- Distinguish repayable loans, salary advances, and non-repayable assistance/grants; each type must have its own accounting and repayment treatment.
- Record principal, any legally permitted charges or fees, repayment frequency, installment count, first due date, and proposed schedule.
- Support full or partial disbursement and record the actual disbursed amount, date, payment method, cashbox/bank reference, and evidence.
- Maintain effective-dated terms and a complete history of amendments; never silently overwrite approved terms.

### Review and approval workflow
- Support statuses such as draft, submitted, under review, approved, rejected, awaiting disbursement, partially disbursed, active, repaid, overdue, restructured, cancelled, and written off where lawfully authorized.
- Apply configurable approval limits based on amount, role, branch, and assistance type, with maker-checker separation.
- Prevent employees from approving their own requests and require documented reasons for rejection, amendment, restructuring, or exceptional treatment.
- Require a separate authorized approval for write-off, forgiveness, or changes to repayment terms.
- Notify the employee and authorized reviewers about decisions, disbursements, installment due dates, and overdue amounts.

### Repayment schedules and payroll integration
- Generate a dated installment schedule with principal allocation, any permitted charges, amount due, amount paid, outstanding balance, and status.
- Support payroll deduction only when supported by an approved employee agreement and applicable law; show the deduction clearly on the payslip.
- Allow manual repayments through authorized cashbox/bank receipts and allocate each repayment to the relevant obligation.
- Support partial payments, early settlement, approved rescheduling, pauses, and reconciliation without losing the original schedule or payment history.
- Validate that deductions do not exceed configured limits or applicable legal protections; do not automatically create a negative net salary.
- Prevent duplicate deductions and duplicate repayment postings using unique references and idempotent processing.

### Accounting, reporting, and privacy
- Map disbursements, repayments, outstanding receivables, approved assistance expenses, and any permitted charges to configured double-entry accounts.
- Keep repayable loans distinct from non-repayable assistance and salary expense; do not classify a loan principal as salary expense.
- Post approved disbursements and repayments atomically and reconcile them with cashboxes, bank accounts, and payroll.
- Provide authorized reports by employee, branch, currency, status, due date, overdue amount, outstanding principal, and repayment performance.
- Restrict access to personal purposes and supporting documents; audit viewing, changes, approvals, exports, disbursements, deductions, and repayments.

### Offline, AI, and legal safeguards
- Offline entry may be saved as pending synchronization, but authoritative approval, disbursement, payroll deduction, and accounting posting must follow the configured server-side controls.
- Synchronize with stable identifiers, version checks, and idempotency; conflicting approved terms or repayments require explicit review, never last-write-wins.
- AI may summarize repayment exposure or flag schedule inconsistencies, but must not approve, disburse, deduct, restructure, forgive, or write off an employee obligation.
- Validate Afghan labor, lending, tax, wage-deduction, privacy, and employment rules before enabling the feature in production; do not assume that every fee or deduction is lawful.


## Employee Guarantees, Guarantors, and Security Documents — Product Decision

NEXORA will support controlled records for employee-related guarantees and security arrangements, where permitted by applicable law and documented employment policy. This feature records obligations and custody evidence; it does not itself authorize withholding wages, retaining identity documents, or enforcing a guarantee.

### Guarantee record and parties
- Create a guarantee record linked to the employee and employing organization, with a unique reference, guarantee type, purpose, amount and currency where applicable, creation date, effective date, expiry/review date, and current status.
- Support configurable types such as personal guarantor, surety agreement, approved security deposit, and other organization-defined lawful arrangements.
- Record guarantor identity and contact details only where necessary, the guarantor's relationship to the employee, consent/acknowledgement, and the scope and limits of the guarantee.
- Record the legal basis, signed agreement reference, conditions, covered obligations, exclusions, and any maximum liability; do not imply unlimited liability.
- Support multiple documents and parties with clear links to the relevant guarantee and employee record.

### Documents, custody, and lifecycle
- Store signed agreements and supporting documents in private encrypted document storage with malware validation, access restrictions, version history, and audit logging.
- If any physical item or deposit is lawfully accepted, record its description, declared value where appropriate, custodian, secure storage location, receipt, handover history, and verification events.
- Do not require or retain an employee's original identity document, passport, or other personal property as a default guarantee mechanism; any exceptional custody must undergo explicit legal review and consent safeguards.
- Support lifecycle statuses such as draft, awaiting documents, under review, active, expiring, disputed, suspended, released, expired, and closed.
- Provide reminders for expiry, review, missing documents, and pending release; preserve all prior versions and status changes.

### Approval, release, and dispute handling
- Require authorized HR/legal/management review before activation, amendment, enforcement action, or release.
- Apply maker-checker separation and approval limits; the person recording a guarantee must not be its sole approver where dual control is required.
- Record each decision with actor, timestamp, reason, evidence, and linked policy/agreement version.
- On employee separation, trigger a review checklist for outstanding obligations and guarantee status; do not automatically retain, forfeit, or enforce a guarantee solely because employment ended.
- Support release/return confirmation, partial release where lawful, disputes, investigation, and escalation with documented evidence and acknowledgement by relevant parties.
- Any claim against a guarantor or security must follow the signed agreement, due process, and applicable law; no automatic deduction from salary or seizure of property.

### Permissions, reporting, and audit
- Employees may view their own guarantee records and relevant agreements; access to guarantor and sensitive documents is restricted to specifically authorized roles.
- Provide reports for active, expiring, disputed, released, and expired guarantees, with organization/branch filters and strict privacy controls.
- Audit creation, viewing, document access, edits, approvals, custody handovers, disputes, enforcement-related actions, and releases.
- Exclude sensitive guarantee details from general employee dashboards and exports unless the viewer has explicit permission.

### Offline, AI, and legal safeguards
- Offline creation or document capture must remain marked pending synchronization until accepted by the authoritative server; approval, activation, enforcement, and release require authoritative validation.
- Use stable identifiers, version checks, and idempotent synchronization; conflicting approvals or custody records require explicit review, never last-write-wins.
- AI may summarize records or flag missing/expiring documents for human review, but must not determine liability, enforce a guarantee, withhold wages, or release property.
- Before production use, obtain Afghan legal review of enforceability, employee consent, guarantor rights, data protection, document retention, wage-deduction restrictions, and lawful handling or return of any deposited property.


## Employee Performance Evaluation and Reviews — Product Decision

NEXORA will provide a structured employee performance review module for operational coaching and management decisions. Performance indicators must be transparent, role-relevant, evidence-based, and reviewed by humans; automated scores must never be treated as a complete or infallible judgment of an employee.

### Review cycles and evaluation criteria
- Support configurable review cycles, including monthly, quarterly, semiannual, and annual reviews, plus probation or role-change reviews where policy permits.
- Define role-specific evaluation templates for cashiers, accountants, branch managers, customer-service staff, remittance staff, and other organization-defined roles.
- Support configurable criteria such as transaction accuracy, reconciliation quality, compliance with approved procedures, attendance and punctuality, customer service, teamwork, task completion, and manager feedback.
- Use measurable targets only where the employee has meaningful control over the outcome; document the definition, source, period, and weighting of each metric.
- Allow organizations to configure weights, rating scales, minimum evidence requirements, and review questions, with version history for templates and scoring rules.
- Do not compare employees across materially different roles, branches, workloads, or operating conditions without appropriate normalization and context.

### Evidence and review workflow
- Build review summaries from permission-authorized operational records, such as attributable transaction counts, correction/error records, reconciliation outcomes, approved attendance records, customer complaint outcomes, and completed tasks.
- Distinguish verified system metrics from manager-entered observations and employee self-assessments.
- Allow employees to submit self-assessments, comments, and relevant supporting evidence.
- Support manager assessment, optional second-level/HR review, calibration, and finalization with recorded reasons and timestamps.
- Allow employees to acknowledge receipt and submit comments or an appeal; acknowledgement must not imply agreement with the evaluation.
- Preserve finalized reviews and corrections through linked amendment records rather than silent edits.

### Fairness, privacy, and safeguards
- Exclude protected or sensitive personal characteristics and unrelated private information from scoring.
- Do not use raw transaction volume or revenue alone as a measure of employee quality; consider accuracy, risk controls, customer impact, assignment, workload, and context.
- Treat customer complaints as evidence requiring review, not automatic proof of employee misconduct.
- Provide clear explanations of each rating and its underlying evidence; allow correction of inaccurate source records through their authorized workflows.
- Restrict individual evaluations to the employee and authorized managers/HR; aggregate reports must avoid unnecessary exposure of personal details.
- Prohibit hidden employee surveillance and avoid collecting unnecessary location, device, audio, or behavioral data for performance scoring.
- Keep performance evaluations separate from disciplinary decisions, salary changes, promotion, or termination; consequential decisions require separate human review and documented policy.

### Reports, permissions, and audit
- Provide employee, manager, HR, and organization-level views with strict role and branch scopes.
- Generate monthly, quarterly, and annual summaries showing criteria, targets, results, evidence coverage, trends, and reviewer comments.
- Support export and print only for authorized users, with sensitive fields minimized and all exports audited.
- Audit template changes, metric definitions, source-data access, review submissions, score changes, approvals, employee comments, appeals, and exports.

### Offline and AI safeguards
- Offline review drafts may be created from clearly labeled cached data; finalization requires synchronization and validation against authoritative records.
- Use stable review IDs, version checks, and explicit conflict handling; never overwrite finalized reviews or appeals through last-write-wins synchronization.
- AI may summarize verified evidence, identify missing data, and suggest coaching topics, but must not autonomously assign final ratings, determine misconduct, recommend termination, or change pay.
- Clearly label AI-generated suggestions and allow reviewers and employees to inspect the underlying evidence and correct errors.
- Validate employment-law, privacy, record-retention, and non-discrimination requirements in Afghanistan before production use.


## Cash Denomination Counting and Cashbox Reconciliation — Product Decision

NEXORA will support denomination-level cash counting when opening, closing, transferring, and auditing cashboxes. The feature calculates physical cash totals and compares them with the system's expected balances, while preserving currency separation and a complete reconciliation trail.

### Denomination configuration and count entry
- Maintain configurable denomination lists per currency, distinguishing banknotes and coins where applicable; do not hard-code one country's denominations as universal.
- Allow authorized users to enable or retire denominations with effective dates while preserving historical count records.
- During a count, record denomination, unit value, quantity, calculated subtotal, currency, cashbox, branch, count type, timestamp, and responsible employee.
- Support zero quantities, multiple count sessions, recounts, and optional notes or evidence for unusual counts.
- Calculate each denomination subtotal and the total per currency automatically using exact decimal/integer-safe monetary arithmetic; prevent floating-point rounding errors.
- Keep currencies separate and never add unlike currencies into one unconverted physical-cash total.

### Opening, closing, handover, and reconciliation
- Support opening counts, closing counts, interim counts, surprise counts, and two-person handover counts.
- Compare physical counted totals against expected system balances for the same cashbox, currency, and cutoff time.
- Show overage, shortage, and matched balances clearly, with a breakdown by denomination and transaction activity since the previous count.
- Require the cashier to confirm the count and allow an authorized second person to witness or verify counts according to policy.
- For handovers, preserve outgoing and incoming cashier acknowledgements, count time, cashbox identity, and any discrepancy statement.
- Recounts must create a new linked count version; never silently replace a previously confirmed count.

### Discrepancy handling and accounting
- Create an exception case for any overage or shortage beyond configured tolerance, with reason, investigation status, evidence, responsible reviewers, and resolution.
- Do not automatically change ledger balances to make them match a physical count.
- Any approved adjustment must use the established cash discrepancy/suspense and accounting workflows, with maker-checker approval, balanced journal posting, and links to the original count.
- Distinguish physical cash counted, expected ledger balance, pending transactions, and unresolved discrepancies in all screens and reports.
- Prevent duplicate count submissions and duplicate adjustment postings using stable IDs and idempotent processing.

### Permissions, reports, and audit
- Cashiers may enter counts for assigned cashboxes; branch managers and authorized auditors may review counts within their permitted scope.
- Restrict approval of discrepancy adjustments separately from count entry where dual control is required.
- Provide reports by branch, cashbox, currency, denomination, cashier, count type, date, and discrepancy status.
- Audit count creation, edits before confirmation, confirmation, witness verification, recounts, discrepancy investigations, approvals, and accounting adjustments.
- Protect exported count sheets and discrepancy evidence with role-based access and export audit.

### Offline and AI safeguards
- Permit offline count capture for assigned cashboxes, clearly marked as locally recorded and pending synchronization until accepted by the authoritative server.
- Use stable identifiers, version checks, and idempotent sync; conflicting confirmed counts or adjustments require explicit review, never last-write-wins.
- AI may highlight unusual denomination patterns or repeated discrepancies for human investigation, but must not alter counts, assign blame, or post adjustments.
- Preserve a clear distinction between a physically counted amount and a reconciled, authoritative cashbox balance.


## Bank Chequebook Inventory, Cheque Leaf Issuance, and Printing — Product Decision

NEXORA will extend bank account and cheque management with controlled chequebook inventory, cheque-leaf assignment, and printable cheque preparation. This supplements the existing incoming/outgoing cheque lifecycle; it does not replace bank authorization, signature requirements, or bank-side clearing.

### Chequebook and cheque-leaf inventory
- Register each chequebook against a specific bank account, including bank and branch, masked account reference, book reference, serial-number range, receipt date, and custody status.
- Track each cheque leaf by unique cheque number and book, with statuses such as unused, reserved, prepared, issued, presented, cleared, voided, cancelled, lost, or blocked.
- Enforce cheque-number uniqueness per bank account and prevent duplicate assignment or reuse.
- Record who receives, holds, prepares, approves, prints, issues, or voids each leaf, with timestamps and handover evidence.
- Support stock counts and reconciliation of unused, issued, voided, and missing cheque leaves.
- Provide lost/stolen cheque workflows and record bank notification and confirmation. Internal blocking must not be represented as a bank-side stop-payment unless confirmed by the bank.

### Cheque preparation and printing
- Prepare cheques using approved templates configured for the bank/account and cheque format, including payee, amount in digits and words, currency where supported, issue date, and permitted reference fields.
- Support localized amount-in-words rendering where the bank's format permits; require preview and human verification before printing.
- Allow alignment calibration and test printing without consuming a live cheque number.
- Restrict template changes to authorized administrators; version templates and retain the version used for each issued cheque.
- Support print, reprint, and void workflows. Control and audit every print attempt to prevent accidental duplicate presentation.
- Do not store or reproduce handwritten signatures, bank credentials, PINs, OTPs, or bank security features in ordinary templates. Any signature integration requires separate bank and legal approval.

### Approval, issuance, and accounting controls
- Require maker-checker approval based on configurable amount, account, branch, and risk thresholds before issuance.
- Separate preparation, approval, physical custody, and issuance where policy requires dual control.
- Link each cheque to its underlying payable, expense, transfer, payroll, or other approved obligation and prevent duplicate settlement.
- Preserve lifecycle statuses including presented, cleared, returned, and bounced.
- A printed or signed cheque is not proof of payment; recognize settlement only after authoritative bank confirmation and reconciliation.
- Record voids, cancellations, replacements, and stop-payment requests as linked events; never delete or recycle a cheque number.
- Reconcile cleared cheques with bank statements and the accounting ledger using unique references and idempotent processing.

### Permissions, privacy, and audit
- Apply role- and branch-scoped permissions to chequebook registration, leaf custody, preparation, approval, printing, issuance, voiding, and reconciliation.
- Mask bank account details by default and restrict cheque images and payee/payment data to authorized roles.
- Audit inventory movements, custody handovers, template changes, previews, print attempts, approvals, issuance, voiding, lost-cheque reports, and reconciliation.
- Provide reports for chequebook stock, unused leaves, issued/outstanding/cleared/returned cheques, voided leaves, and missing inventory.

### Offline and legal safeguards
- Offline preparation may create a clearly marked pending record, but final approval and authoritative issuance must follow server-side controls; prevent two devices from assigning the same cheque leaf.
- Use stable identifiers, version checks, and idempotency; conflicts involving cheque numbers, approvals, custody, or settlement require explicit review, never last-write-wins.
- AI may detect duplicate references or unusual issuance patterns for human review, but must not approve, sign, issue, cancel, or confirm settlement.
- Validate cheque formats, negotiability, authorized signatories, bank-specific requirements, and applicable Afghan law with the relevant bank and legal advisers before production use.


## Customer Valuables and Document Safekeeping — Product Decision

NEXORA will support controlled records for temporary safekeeping of customer-owned documents and valuables that an exchange is lawfully authorized to accept. This is a custody-record workflow, not a general safe-deposit or banking service, and it must not be enabled until the exchange's legal authority, insurance, premises, and operating procedures have been reviewed.

### Customer, item, and custody record
- Link each safekeeping case to a verified customer profile and assign a unique, non-sensitive reference number.
- Record the owner's identity, authorized depositor and recipient (if different), item category, clear description, declared value only where appropriate, quantity, condition at intake, purpose, received date/time, expected return date, and any agreed conditions.
- Support documents and items as distinct categories, including document envelopes, sealed packages, and other specifically approved property; do not assume every item type is acceptable.
- Capture intake evidence such as item photographs, document scans, seal numbers, and customer declarations where lawful and necessary. Keep evidence private and encrypted.
- Record the precise internal storage location using restricted location codes; do not expose sensitive storage details on ordinary receipts or customer-facing screens.
- Identify the receiving employee, witness, current custodian, and any subsequent authorized handler.

### Receipt, handover, and return lifecycle
- Generate a multilingual receipt showing the case reference, customer, item description at an appropriate level, quantity, intake date, expected return date, conditions, and signatures/acknowledgements where required.
- Support lifecycle states such as draft, awaiting approval, accepted into custody, stored, handover pending, returned partially, returned fully, disputed, overdue, lost/damaged under investigation, and closed.
- Require dual-person verification for intake, movement between storage locations, opening of sealed packages where authorized, and return, according to configurable policy.
- At return, verify the recipient's identity and authority, record the condition and quantity, obtain acknowledgement, and preserve the complete chain of custody.
- Support authorized representative collection only with documented customer authorization and verification.
- Record extensions, partial returns, customer disputes, damage/loss reports, investigations, and final resolution as linked events; never erase the original intake or handover history.
- Send reminders for approaching return dates and overdue items without revealing sensitive item details in notifications.

### Permissions, security, and audit
- Enforce organization and branch scope plus granular permissions for intake, approval, viewing, storage-location access, handover, return, dispute handling, and export.
- Restrict access to item descriptions, photographs, identity documents, and storage locations to specifically authorized staff.
- Encrypt stored documents and evidence, validate uploads, scan for malware, and use private storage; do not place evidence in public media directories.
- Audit every view or download of sensitive evidence, every custody movement, approval, receipt reprint, return, dispute, and export.
- Provide inventory and aging reports by branch, status, category, custodian, and expected return date while minimizing customer-identifying information.

### Offline, AI, and legal safeguards
- Offline intake may be captured as pending only; acceptance into authoritative custody, approval, custody transfer, and release must be validated by the designated authoritative server and applicable dual-control rules.
- Use stable case and event IDs, version checks, and idempotent synchronization. Conflicting custody events must be explicitly reconciled; never use last-write-wins.
- AI may help classify a description or flag overdue cases for human review, but must not decide ownership, approve acceptance, open sealed property, or authorize release.
- Do not accept prohibited, hazardous, illegal, or inadequately documented property. Define prohibited-item screening and escalation procedures.
- Before production, obtain Afghan legal review of the exchange's authority to hold customer property, contract terms, liability, insurance, customer consent, AML/CTF implications, privacy, retention, and dispute procedures. The feature must not imply that customer property is insured or guaranteed unless this is contractually and legally confirmed.


## Lost-and-Found Property and Customer Return — Product Decision

NEXORA will provide a controlled lost-and-found register for money, documents, and other property discovered at an exchange location. The workflow records custody and investigation; it does not itself establish ownership or authorize use of found property.

### Intake and case registration
- Create a unique case reference and record the discovery date/time, branch, exact internal location, finder, witnesses, item category, description, quantity, apparent condition, and any identifying marks.
- Record cash and each currency separately; do not combine unlike currencies or treat found funds as exchange working capital.
- Permit photographs or supporting evidence where lawful and necessary, stored privately with encryption and access controls.
- Keep sensitive details, exact storage location, and identifying clues restricted so a claimant can provide independent proof rather than simply repeat public details.
- Record whether the item may be linked to a customer, transaction, remittance, employee, or existing safekeeping case without assuming the link proves ownership.

### Custody, investigation, and claim handling
- Support statuses such as newly found, awaiting review, secured in custody, possible owner identified, claim submitted, under investigation, approved for return, returned, disputed, transferred to lawful authority, and closed.
- Require a receipt and, where policy requires, two-person verification when found property is accepted, moved, counted, or returned.
- Allow a potential owner to submit a claim with supporting evidence; record the claim without exposing restricted item details.
- Require an authorized reviewer to assess evidence and record the decision and reasons. Conflicting claims must be escalated and must not be resolved automatically.
- Verify claimant identity and authority before return; record the recipient, handover time, condition, quantity, acknowledgement, and witnesses.
- Support unclaimed, disputed, damaged, or suspected-criminal-property escalation according to a legally reviewed policy. Never automatically confiscate, spend, convert, or transfer found money or property to the exchange.

### Permissions, accounting, audit, and reporting
- Apply organization/branch-scoped permissions for registration, custody, investigation, claim review, approval, return, and export.
- Keep found property separate from cashbox balances, customer account balances, revenue, and ordinary inventory until ownership and lawful accounting treatment are established.
- If a legally approved accounting entry is required, use a designated suspense/clearing workflow with maker-checker approval and immutable ledger records; do not recognize found cash as income by default.
- Audit every case change, evidence view/download, custody movement, claim, decision, approval, handover, and export.
- Provide aging and status reports by branch, category, custodian, and case age while limiting exposure of personal information.

### Offline, AI, and legal safeguards
- Offline discovery records may be captured as pending; authoritative custody acceptance, ownership decisions, and release require server validation and required approvals.
- Synchronize with stable case/event IDs, version checks, and idempotency. Conflicting custody or claim events require explicit review, never last-write-wins.
- AI may help detect possible matches or summarize evidence for an authorized human reviewer, but must not decide ownership, reject a claim, or authorize release.
- Define procedures for suspected stolen property, sensitive identity documents, cash, hazardous/prohibited items, and referral to competent authorities.
- Obtain Afghan legal review of finder obligations, custody periods, reporting duties, claimant verification, unclaimed property, privacy, and any required notification to authorities before production use.


## Customer Receivables, Payables, and Debt Aging — Product Decision

NEXORA will provide a customer balance and debt-management workflow for lawful exchange-related receivables and payables. It must remain distinct from customer current-account ledgers, credit/instalment contracts, and the general ledger while reconciling to them through explicit references.

### Balance records and lifecycle
- Record each obligation against a verified customer and organization, with branch attribution, unique reference, originating transaction/document, reason, responsible employee, creation date, due date, status, and notes.
- Store amount and currency separately for every obligation; never aggregate unlike currencies without an explicitly selected, timestamped conversion basis.
- Distinguish amounts owed by the customer from amounts owed to the customer, and distinguish principal, approved fees, adjustments, and settled amounts.
- Support partial payments, partial settlements, credit notes, approved write-offs where lawful, extensions, disputes, and linked reversals without deleting the original obligation.
- Calculate outstanding balances from immutable, idempotent ledger events; prevent duplicate payment allocation and over-settlement.
- Support configurable due-date terms and aging buckets, with clear states for not due, due soon, overdue, disputed, partially settled, and closed.

### Collection, settlement, and customer communication
- Record each collection or payment with date/time, currency, method, receiving/paying cashbox or bank account, receipt/reference, actor, and linked accounting entry.
- Allow allocation of one payment across multiple obligations only through an explicit, reviewable allocation record.
- Generate customer statements showing opening balance, new obligations, payments, adjustments, and closing balance per currency and period.
- Provide configurable reminders for upcoming and overdue balances; notifications must not reveal sensitive financial details to unauthorized recipients.
- Record customer acknowledgements, disputes, promises to pay, and follow-up outcomes without treating a promise as payment.
- Require authorized approval for write-offs, material extensions, disputed adjustments, and other sensitive actions.

### Reconciliation, reports, and controls
- Reconcile customer receivables/payables to customer current-account records where applicable, cashboxes, bank movements, and the double-entry general ledger.
- Provide aging reports by customer, branch, currency, due date, responsible employee, and status; distinguish gross balances from disputed and provisionally pending amounts.
- Apply the same tenant, branch, field-level, and export permissions to statements and reports as to source records.
- Audit creation, allocation, collection, settlement, adjustment, approval, statement generation, and export.
- Never recognize an outstanding receivable as collected cash or an unsettled payable as paid.

### Offline, AI, and legal safeguards
- Offline entry may be queued as pending; authoritative payment acceptance, allocation, write-off, and ledger posting require server-side validation and idempotent processing.
- Conflicting payments or allocations require explicit reconciliation; never use last-write-wins for financial events.
- AI may summarize aging trends or suggest follow-up priorities, but must not contact customers autonomously, change contractual terms, approve write-offs, or collect/transfer funds.
- Validate the legal basis, disclosure, collection, limitation, privacy, and record-retention rules applicable in Afghanistan before production use.


## Customer Receivables, Payables, and Outstanding Balance Management — Product Decision

NEXORA will provide a customer balance and settlement view for amounts lawfully owed by or payable to customers. This module must use the authoritative accounting/customer-ledger records and must not create an unauthorized deposit, lending, or wallet product.

### Balance records and currency separation
- Show customer receivables and payables separately, with every balance identified by its currency; never add unlike currencies without an explicitly selected, timestamped conversion basis.
- Link each balance item to its originating transaction, remittance, approved credit arrangement, refund, adjustment, or other documented source.
- Record original amount, currency, reason/reference, creation date, due date, responsible branch, status, and applicable agreement or approval.
- Distinguish gross amount, settled amount, outstanding amount, disputed amount, overdue amount, and pending/unposted activity.
- Use the customer current-account ledger and double-entry general ledger as the authoritative sources; do not maintain an independently editable balance that can drift from ledger entries.

### Payments, partial settlement, and reconciliation
- Support full and partial settlements with date, amount, currency, payment method, receipt/reference, receiving branch, and responsible user.
- Prevent a payment in one currency from silently settling an obligation in another currency; any conversion must use an approved, recorded rate and explicit customer agreement/policy.
- Support allocation of one payment across eligible items only through an explicit, auditable allocation workflow.
- Handle refunds, reversals, write-offs, waivers, and corrections through separate permissioned approval workflows and linked immutable ledger entries.
- Reconcile settlements with cashboxes, bank accounts, customer current accounts, remittances, and general ledger postings.
- Enforce atomic posting, balanced accounting, stable references, and idempotency to prevent duplicate payment or settlement.

### Due dates, reminders, disputes, and statements
- Provide configurable due-date reminders and overdue alerts to authorized staff; customer-facing messages require approved templates and lawful contact preferences.
- Support payment plans only when supported by a separately approved agreement and applicable legal authority.
- Allow customers or staff to raise a dispute, attach evidence, pause collection reminders where policy requires, and track review and resolution.
- Generate customer statements by date range and currency, showing opening balance, charges, payments, adjustments, and closing balance.
- Clearly label balances as posted, pending, disputed, overdue, or unreconciled; cached/offline information must show its freshness and authority status.

### Permissions, reporting, and audit
- Apply organization, branch, customer relationship, and field-level permissions to view, create, allocate, approve, adjust, export, and communicate about balances.
- Provide aging reports by customer, branch, currency, due-date band, source, and status, with privacy-safe summaries.
- Audit balance item creation, source links, payment allocation, approvals, reversals, disputes, statement generation, exports, and customer communications.
- Never allow silent deletion or direct editing of posted receivables, payables, settlements, or accounting entries.

### Offline, AI, and legal safeguards
- Offline capture may remain pending; authoritative approval, payment posting, settlement, write-off, and balance finalization require server-side validation.
- Use stable operation IDs, version checks, and idempotent synchronization. Conflicting payment allocations or settlements require explicit reconciliation, never last-write-wins.
- AI may summarize aging trends and identify unusual balances for human review, but must not collect funds, approve credit, waive debt, determine liability, or post adjustments.
- Validate Afghan legal, DAB, AML/CTF, consumer-protection, tax, privacy, and contractual requirements before enabling customer debt/credit collection workflows in production.
- Do not describe customer balances as bank deposits or guaranteed stored-value accounts unless separately authorized by law.


## Remittance FX Conversion, Fees, and Payout Calculation — Product Decision

Every remittance must preserve a transparent, reproducible breakdown of the currency conversion and payout calculation. The remittance record and customer receipt must separately identify:

- The source amount and source currency supplied by the sender.
- The destination currency and the amount payable to the recipient.
- The exact exchange rate applied, its direction/pair, source, effective timestamp, and validity context.
- Any remittance fee or other explicitly agreed charge, including its currency and calculation basis.
- Any separately applicable rate difference, spread, or conversion component, with a clear explanation of how it was calculated; do not label an amount as profit unless the accounting policy supports that classification.
- The final net amount payable, rounding applied, and any partial payout or remaining balance where permitted.

Calculation and record controls:
- Use decimal arithmetic and currency-specific precision/rounding rules; never use binary floating-point for money or rates.
- Snapshot the approved rate and all calculation inputs on the remittance when it is accepted/posted. Later rate changes must never rewrite an existing remittance or receipt.
- Validate that the selected rate is approved, applicable to the currency pair and direction, and within its validity window. If offline operation uses a cached approved rate, clearly record its age and authority status and apply the organization's configured validity policy.
- Show the complete breakdown to authorized staff before confirmation and on the customer receipt, in the selected language (Dari, Pashto, or English).
- Keep sender amount, fee, conversion result, recipient payable amount, and any settlement adjustment as distinct values. Do not silently deduct a fee twice or mix currencies without an explicit conversion basis.
- Reconcile collection, payout, agent/counterparty settlement, cashbox/bank movements, and accounting entries using stable references and idempotent posting.
- Any correction after posting must use a linked reversal or adjustment workflow; preserve the original rate, inputs, receipt, and audit history.
- Apply organization/branch permissions and audit rate selection, calculation, confirmation, approval, payout, adjustment, and receipt reprint.
- AI may explain calculations or flag unusual rate/fee combinations for human review, but must not set the applied rate, change the fee, approve the remittance, or release funds.
- Validate fee disclosure, exchange-rate presentation, receipt requirements, and all applicable Afghan legal, DAB, AML/CTF, tax, and consumer-protection requirements before production use.

The precise fee policy, whether fees are paid by the sender or recipient, supported cross-currency payout patterns, and rounding conventions remain configurable product decisions to confirm with exchange operators and qualified local advisers.


## Remittance Payout Methods and Payment Reconciliation — Product Decision

The remittance workflow will support multiple payout/settlement methods, subject to the exchange's lawful authority, available infrastructure, and organization policy:

- Cash payout from an authorized branch cashbox.
- Bank-account payout or settlement through an exchange-owned/authorized bank account.
- Electronic payment services or payment-provider integrations, only where an approved provider, supported integration, and applicable legal authorization exist.

For every payout or settlement attempt, record:
- Remittance reference, recipient, branch, responsible user, and payment method.
- Amount and currency, with any conversion or fee breakdown linked to the approved remittance calculation.
- Cashbox or bank account used, or the payment provider and its transaction reference, as applicable.
- Initiation, confirmation, settlement, failure, rejection, cancellation, or reversal timestamps and statuses.
- Receipt/reference evidence and reconciliation outcome, with sensitive provider data minimized and protected.

Payment-state and accounting controls:
- Distinguish initiated, pending, provider-confirmed, settled, failed, rejected, cancelled, reversed, and disputed states as appropriate to each method.
- A payment request or provider response that is not authoritative confirmation must not be treated as completed payout. Define provider-specific confirmation and settlement semantics before enabling an integration.
- Do not mark a remittance fully paid until the required authoritative confirmation and reconciliation checks have succeeded. Support partial payout only when organization policy and the applicable remittance arrangement permit it; preserve the remaining payable balance.
- Post cash, bank, and electronic settlement effects atomically with the corresponding accounting entries, using stable references and idempotency keys to prevent duplicate payouts or postings.
- Reconcile bank statements and provider settlement reports against remittance records, cashbox movements, and the general ledger. Handle fees, reversals, chargebacks, and delayed settlement as explicit linked events.
- Offline devices may capture a payout intent as pending, but must not claim authoritative electronic or bank settlement without confirmation from the responsible authoritative system. Prevent duplicate payout on retry or synchronization.
- Preserve immutable posted events; correct errors through linked reversal/adjustment workflows and retain the original receipt and audit history.
- Apply role/branch permissions, maker-checker approval where required, and audit payment initiation, confirmation, settlement, failure, reversal, reconciliation, and receipt reprint.
- Never store bank passwords, PINs, OTPs, payment-card secrets, or provider authentication secrets in ordinary remittance records or logs. Use approved secure integration credential handling.
- AI may summarize payment status or flag reconciliation anomalies for human review, but must not initiate payments, approve payouts, release funds, or mark a payment settled.

Provider availability, supported payment rails, settlement timing, transaction limits, chargeback handling, fees, and Afghan legal/DAB/AML/CTF requirements must be verified with the relevant banks, licensed providers, and qualified local advisers before production use.


## Remittance Recipient Acknowledgement and Proof of Payout — Product Decision

NEXORA will support recording recipient acknowledgement when a remittance is paid, and retaining the evidence in the remittance case.

### Acknowledgement options
- Capture the recipient's handwritten signature on a touch screen or signature pad, where available.
- Support an electronic acknowledgement (for example, an explicit confirmation recorded by an authorized staff member with the recipient's consent) when a signature device is unavailable.
- A fingerprint/biometric confirmation may be considered only as an optional, separately governed method after legal, privacy, security, and device-capability review. Do not collect or store raw fingerprint images or biometric templates by default. Prefer a legally approved verification provider/device that returns a verifiable confirmation result without exposing biometric data to the application.
- Allow an authorized exception workflow when the recipient cannot sign or use the supported acknowledgement method; record the reason and any required witness/approval rather than fabricating acknowledgement.

### Evidence and receipt record
- Link each acknowledgement to the unique remittance and payout event.
- Record recipient identity reference and verification outcome, acknowledgement method, consent/notice where required, date/time, branch, device, responsible employee, and witness/approver if applicable.
- Preserve the signed/acknowledged receipt as a private, access-controlled document with integrity protection and version history.
- Provide a multilingual receipt showing the remittance reference, amount and currency paid, applicable conversion and fee breakdown, payout method, payment status, and acknowledgement status.
- Distinguish recipient acknowledgement from proof of bank/provider settlement: a signature alone must not mark an unconfirmed electronic payment as settled.
- Permit authorized receipt reprint/download with clear duplicate/reprint marking and audit logging.

### Security, privacy, and legal safeguards
- Apply least-privilege access to capture, view, download, and export acknowledgement evidence; audit every access and change.
- Encrypt evidence in transit and at rest, store it privately, validate uploaded files, and define retention/deletion and legal-hold policies.
- Do not expose signature or biometric evidence in ordinary reports or notifications.
- Obtain informed consent and validate the legal status and admissibility of electronic signatures, acknowledgements, witnesses, and any biometric processing under applicable Afghan law and relevant DAB/privacy requirements before production use.
- AI may help classify or locate receipt records, but must not forge, infer, or declare a recipient's acknowledgement or identity verification.

Offline capture may be stored as pending evidence with device/time metadata. The authoritative server must validate and reconcile the linked payout event during synchronization; conflicting or duplicate acknowledgement submissions require review and must not overwrite existing evidence.


## Remittance Cancellation and Sender Refund — Product Decision

NEXORA will support controlled cancellation of a remittance that has not been paid, with a linked refund/return workflow where funds have already been collected from the sender.

### Eligibility and authorization
- Cancellation is permitted only while the remittance remains unpaid and has not entered an irreversible payout/settlement state.
- Require a mandatory cancellation reason, actor, timestamp, branch, and applicable supporting evidence.
- Apply configurable approval rules and maker-checker separation for cancellation and refund; the initiator must not approve their own request where separation is required.
- Re-check the remittance status and version at approval and posting time to prevent cancellation racing with a payout or settlement.
- If payout is already completed, partially completed, or electronically initiated in a way that cannot safely be stopped, do not use ordinary cancellation. Route the case to a controlled recall, dispute, reversal, or recovery workflow appropriate to the payment rail.

### Refund and accounting treatment
- If sender funds were collected, record the refund as a separate linked event against the original remittance and collection, not as deletion or rewriting of the original transaction.
- Refund through an authorized method (cashbox, bank, or supported payment provider) and record amount, currency, method, reference, responsible user, confirmation status, and receipt.
- Support full or policy-authorized partial refund only with explicit calculation of any contractually and legally permitted non-refundable fee; never silently retain or deduct fees.
- Preserve the original source amount, destination amount, rate snapshot, fee breakdown, collection, and any payout attempts. Record any refund conversion basis separately and transparently if currencies differ.
- Post refund and accounting effects atomically, with balanced entries, stable references, and idempotency keys to prevent duplicate refunds.
- Reconcile the refund with cashbox/bank/provider records and the general ledger. A refund request or unconfirmed provider response must remain pending, not completed.
- If no funds were collected, cancellation must not create a cash refund or fictitious accounting movement; close or release any applicable reservation/hold through an explicit event.

### Status, audit, receipt, and synchronization
- Preserve lifecycle events and distinguish cancellation requested, awaiting approval, cancelled, refund pending, partially refunded, fully refunded, rejected, and recovery/dispute states as applicable.
- Generate a cancellation/refund receipt linked to the original remittance and clearly identify whether funds were actually returned or are still pending.
- Keep original remittance and receipt history immutable; mark copies as cancelled/reversed/refunded without erasing the source record.
- Apply organization/branch permissions and audit request, decision, cancellation, refund initiation, confirmation, rejection, reversal, and receipt reprint.
- Offline requests may be captured as pending only. Authoritative cancellation and refund posting require server-side status validation, approval, and idempotent synchronization; never use last-write-wins for payout/refund conflicts.

AI may summarize a case or flag suspicious cancellation/refund patterns for human review, but must not cancel a remittance, approve a refund, retain fees, or move funds. Validate cancellation rights, refund timing, fee treatment, customer disclosure, and applicable Afghan legal, DAB, AML/CTF, tax, and provider rules before production use.


## Remittance Search and Retrieval — Product Decision

NEXORA will provide a searchable remittance register for authorized users, supporting lookup and filtering by:
- Unique remittance/reference number.
- Sender name and recipient name.
- Sender or recipient contact number, subject to field-level permissions and privacy policy.
- Amount and currency, including exact amount and configurable ranges.
- Creation, collection, and payout date or date range.
- Originating and destination branches.
- Remittance lifecycle status, including draft/pending, awaiting approval, ready for payout, partially paid, paid/settled, cancellation/refund states, rejected, disputed, and reconciliation exceptions as applicable.

Search and access controls:
- Enforce organization and branch scope, customer relationship rules, and granular permissions server-side for every query and result.
- Do not reveal whether a restricted remittance exists through result counts, autocomplete, error messages, or timing differences.
- Mask sensitive identity/contact fields in result summaries unless the user has explicit permission to view them.
- Support combined filters, sorting, pagination, and a clear indication of the applied filters and result count.
- Search must cover authorized records only; exports and saved reports must apply the same authorization and privacy rules.
- Record sensitive searches, record openings, document access, and exports in the audit trail according to configurable policy; avoid logging raw search secrets or unnecessary personal data.

Offline and performance:
- Offline search may query only the locally cached records the user is authorized to access and must clearly identify cached/offline results and their last synchronization time.
- Search indexes and caches must be tenant/branch scoped, invalidated or refreshed on permission changes, and must not become an authorization source.
- Use indexed normalized fields and carefully designed search indexes for reference numbers, names, dates, amounts, branches, and statuses; apply rate limits and query validation to prevent abuse.
- Newly created or changed remittances remain marked pending synchronization until accepted by the authoritative server. Search results must distinguish pending, posted, and reconciled states.
- AI may assist with natural-language search only by translating the request into the same permission-filtered query; it must not bypass access controls or disclose restricted records.


## Remittance Customer Status Notifications — Product Decision

NEXORA will support optional, consent-based notifications to senders and recipients about relevant remittance lifecycle events, subject to available channels, provider support, and applicable law.

### Events and channels
- Configurable notifications may be sent for remittance registration/acceptance, dispatch or transfer to the destination branch/agent, readiness for payout, successful payout, partial payout where applicable, cancellation/refund status, and material delays or exceptions.
- Support SMS and WhatsApp through approved providers/integrations where available. In-app notifications may also be used for authenticated users.
- Channel availability, delivery receipts, provider limits, and costs must be explicit; do not claim delivery merely because a message was queued or submitted.
- Allow organization-level templates and language selection (Dari, Pashto, English), with recipient contact preferences and opt-out handling where legally required.

### Consent, privacy, and message content
- Record the recipient's/sender's communication preference, consent or other lawful basis, channel, timestamp, and source; provide a way to update preferences.
- Verify contact details and avoid sending to an unverified or reassigned number without appropriate safeguards.
- Use minimal, non-sensitive message content: a generic status update and a non-sensitive reference or secure instruction to check through an authorized channel.
- Do not include Tazkira/identity numbers, full account details, authentication codes, sensitive financial breakdowns, or unnecessary personal information in SMS/WhatsApp messages.
- Do not treat a delivered/read notification as proof of recipient identity, payment, payout, or legal acknowledgement.

### Reliability, audit, and security
- Use an asynchronous transactional outbox so notifications are queued only after the relevant business event is committed; retries must be idempotent and must not duplicate financial actions.
- Track queued, submitted, provider-accepted, delivered (when provider confirms), failed, and suppressed/opted-out states separately.
- Record template/version, channel, destination in masked form, provider reference, timestamps, delivery outcome, and triggering remittance event in the audit/notification history, while minimizing retained personal data.
- Protect provider credentials in a secrets manager/environment configuration; never store credentials, OTPs, or provider secrets in remittance records or logs.
- Apply organization/branch permissions to notification history and contact data. Prevent unauthorized staff from changing recipient contact details or communication preferences.
- Offline operations may queue notification intents locally, but dispatch should occur only after the authoritative remittance event is accepted; stale or rejected events must not trigger misleading status messages.
- Provide retry/backoff, provider outage handling, rate limits, template review, and safeguards against message abuse or enumeration.

AI may help draft or translate templates for human approval, but must not independently change recipient contact details, consent, or communication preferences, nor send messages that bypass the approved notification workflow. Validate Afghan telecom, privacy, consumer-protection, and provider terms before production activation.


## Group Remittance Batches — Product Decision

NEXORA will support grouping multiple individually identifiable remittances into an operational batch for controlled submission, review, tracking, settlement, and reporting. A batch is a workflow container and must not replace or merge individual remittance records.

### Batch creation and membership
- Create each batch with a unique reference, organization, responsible branch/agent/counterparty where applicable, creator, creation time, intended destination, currency context, and optional processing/settlement cycle.
- Add eligible remittances individually; validate eligibility and prevent assignment to incompatible active batches.
- Show item counts and totals separately per currency. Never add unlike currencies into one unqualified total; converted summaries must show the approved rate, timestamp, and conversion basis.
- Support draft, validated, submitted, awaiting review/approval, in progress, partially completed, completed, rejected, cancelled, and reconciliation states as appropriate.
- Allow authorized membership changes only before the relevant submission/approval stage and audit every addition, removal, or replacement.

### Processing, settlement, and exceptions
- Process each remittance as its own financial transaction and lifecycle. Batch approval does not mean every item is paid or settled.
- Track item-level success, pending, failure, rejection, cancellation, partial payout, and dispute outcomes alongside aggregate batch status.
- Support partial batch completion and clearly show completed and outstanding items and amounts per currency.
- Link batch acknowledgements/statements from agents or counterparties to exact remittance references; a batch statement alone is not proof that every recipient was paid.
- Reconcile batch items against counterparty statements, cashbox/bank/provider movements, and the general ledger. Differences create reviewable exceptions, not automatic balancing entries.
- Generate a batch manifest, itemized statement, and summary receipt/report with unique references and clear pending/posted/settled distinctions.

### Financial integrity, security, and audit
- Preserve immutable remittance and ledger records; batch operations must never rewrite or delete posted individual remittances.
- Use atomic posting per financial item, stable batch/item references, and idempotency keys to prevent duplicate inclusion, payout, settlement, or posting.
- Enforce organization, branch, agent, and granular role permissions server-side for batch creation, membership changes, submission, approval, processing, export, and reconciliation.
- Apply maker-checker approval where policy requires; the batch creator must not approve their own batch where separation of duties applies.
- Audit batch creation, membership changes, validation, submission, approvals, processing outcomes, statements, reconciliation, exports, and cancellation.
- Exports must apply the same access controls as the interface and protect customer identity/contact information.

### Offline, synchronization, and AI safeguards
- Offline batch preparation may be saved as a draft or pending submission, but authoritative acceptance, approval, financial posting, and settlement require server-side validation.
- Use version checks and idempotent synchronization; concurrent edits or conflicting membership must enter explicit conflict/reconciliation, never last-write-wins.
- Clearly label cached, pending-sync, accepted, posted, and reconciled batch/item states.
- AI may summarize totals, identify missing documents or unusual discrepancies, and suggest review priorities, but must not approve batches, alter membership, pay recipients, or post settlements.
- Validate agent-batch aggregation, cross-border remittance, reporting, and record-retention requirements under applicable Afghan law, DAB, AML/CTF rules, and relevant agreements before production use.


## مدیریت اختلافات حواله با نمایندگان (Agent Remittance Disputes)

### هدف
ثبت و پیگیری اختلاف میان سوابق حواله و تسویه صرافی با گزارش یا ادعای نماینده، بدون تغییر یا حذف سوابق مالی اصلی.

### قابلیت‌ها و داده‌ها
- ایجاد پرونده اختلاف با شناسه یکتا و پیوند به حواله، حواله‌های گروهی، نماینده، شعبه و دوره تسویه مربوط.
- ثبت نوع اختلاف: پرداخت ادعاشده اما تأییدنشده، مبلغ یا ارز متفاوت، کارمزد/نرخ متفاوت، پرداخت ناقص یا تکراری، حواله مفقود در گزارش، تأخیر در تسویه و سایر موارد قابل تنظیم.
- ثبت مبلغ و ارز مورد اختلاف، تاریخ‌های ادعاشده و ثبت‌شده، مرجع تراکنش، توضیحات هر دو طرف و منبع گزارش.
- ضمیمه‌کردن مدارک مانند رسید، تصویر سند، صورت‌حساب و مکاتبات؛ فایل‌ها خصوصی، اعتبارسنجی‌شده و تحت کنترل دسترسی و ثبت رویداد باشند.
- تعیین مسئول بررسی، اولویت، مهلت پاسخ، وضعیت پرونده و تاریخچه کامل تغییر وضعیت.
- گردش‌کار: جدید، در انتظار مدارک، در حال بررسی، پاسخ نماینده دریافت‌شده، حل‌شده، ردشده یا ارجاع‌شده؛ وضعیت‌ها قابل تنظیم باشند.
- ثبت نتیجه نهایی، دلیل تصمیم، مدارک پشتیبان، تأییدکننده و اقدامات اصلاحی پیشنهادی.
- امکان ثبت پاسخ و اعتراض نماینده و بازگشایی پرونده طبق صلاحیت و سیاست سازمان.
- گزارش اختلاف‌ها بر اساس نماینده، شعبه، نوع، مبلغ، سن پرونده و نتیجه؛ دسترسی و خروجی‌ها محدود به مجوز کاربر باشند.

### کنترل‌های مالی و امنیتی
- ثبت اختلاف به‌تنهایی به معنی تأیید پرداخت، تسویه یا ایجاد موجودی نیست.
- پرونده اختلاف نباید رکورد حواله یا دفترکل اصلی را ویرایش یا حذف کند؛ اصلاح مالی فقط از مسیر reversal/adjustment و گردش‌کار تأییدشده انجام شود.
- هیچ پرداخت، آزادسازی وجه یا ثبت قطعی در دفترکل صرفاً بر اساس ادعای نماینده یا ضمیمه‌شدن رسید انجام نشود.
- ثبت رویداد append-only و قابل حسابرسی برای ایجاد، مشاهده مدارک حساس، تصمیم‌ها و تغییر وضعیت؛ دسترسی به اسناد و اطلاعات مالی بر اساس نقش و شعبه.
- عملیات آفلاین فقط می‌تواند پیش‌نویس یا گزارش اختلاف را در صف امن ثبت کند؛ بررسی نهایی و تغییرات مالی نیازمند اعتبارسنجی سرور معتبر، شناسه idempotency و جلوگیری از ثبت تکراری است.
- AI می‌تواند مدارک و الگوها را خلاصه یا موارد ناسازگار را علامت‌گذاری کند، اما حق تعیین مالکیت پول، صدور رأی نهایی، تأیید تسویه یا اجرای پرداخت را ندارد.
- نگهداری مدارک، مهلت‌ها و رویه حل اختلاف باید با الزامات حقوقی و مقررات قابل‌اعمال افغانستان و قرارداد نماینده تطبیق داده شود.



## مدیریت اسکناس‌های مشکوک، آسیب‌دیده و غیرقابل‌استفاده

### هدف و دامنه
ثبت و پیگیری اسکناس‌هایی که صندوقدار یا مسئول مجاز آن‌ها را مشکوک به جعل، آسیب‌دیده، پاره، سوخته، فرسوده یا غیرقابل‌استفاده تشخیص می‌دهد. ثبت اولیه به‌معنی تأیید جعلی‌بودن اسکناس نیست.

### اطلاعات و گردش‌کار
- ثبت نوع ارز، مبلغ و واحد پول، تعداد قطعات، شماره سریال در صورت خوانا و مجازبودن، نوع و شرح مشکل، تاریخ و ساعت، شعبه، صندوق و کارمند ثبت‌کننده.
- امکان ضمیمه‌کردن تصاویر واضح از هر دو طرف اسکناس و مدارک مرتبط؛ فایل‌ها خصوصی، رمزگذاری‌شده و با دسترسی محدود نگهداری شوند.
- تعیین دسته: مشکوک به جعل، آسیب‌دیده، پاره، سوخته، فرسوده، یا سایر موارد قابل تنظیم.
- وضعیت‌های قابل تنظیم مانند ثبت‌شده، قرنطینه/جدا نگهداری‌شده، در انتظار بررسی، ارجاع‌شده به مرجع مجاز، تأییدشده به‌عنوان آسیب‌دیده، اصالت تأییدشده، جعلی‌بودن تأییدشده توسط مرجع صلاحیت‌دار، مستردشده یا مختومه.
- ثبت محل نگهداری امن، تحویل‌دهنده و تحویل‌گیرنده، زمان تحویل، شاهد/تأییدکننده و زنجیره نگهداری برای جلوگیری از مفقودی یا دست‌کاری.
- ثبت نتیجه بررسی، مرجع بررسی‌کننده، شماره سند یا رسید رسمی، دلیل تصمیم و اقدامات بعدی.
- جستجو و گزارش بر اساس ارز، شعبه، صندوق، کارمند، دسته، وضعیت و بازه زمانی؛ دسترسی بر اساس نقش و شعبه.

### کنترل‌های مالی، عملیاتی و امنیتی
- اسکناس مشکوک یا قرنطینه‌شده نباید به‌عنوان موجودی قابل‌استفاده صندوق، پرداخت یا تسویه ثبت شود؛ وضعیت حسابداری آن باید مطابق سیاست تأییدشده و بدون دوباره‌شماری مدیریت گردد.
- هرگونه تعدیل موجودی یا ثبت زیان فقط با سند، مجوز و گردش‌کار مالی جداگانه انجام شود؛ رکوردهای اصلی و audit trail حذف یا بازنویسی نشوند.
- کارمند ثبت‌کننده نباید به‌تنهایی نتیجه نهایی را تأیید کند؛ برای موارد حساس، بررسی دو نفره و maker-checker قابل تنظیم باشد.
- برای اسکناس مشکوک، سیستم صرفاً هشدار و ثبت پرونده فراهم می‌کند؛ تشخیص قطعی جعل و تحویل به مرجع رسمی مطابق قانون و دستورالعمل مرجع صلاحیت‌دار انجام می‌شود.
- ثبت آفلاین فقط به‌صورت پرونده موقت و امن مجاز است؛ تغییر قطعی موجودی و تصمیم نهایی پس از همگام‌سازی و اعتبارسنجی سرور انجام شود.
- ثبت مشاهده، بارگیری یا تغییر تصاویر و اسناد، تحویل فیزیکی، تصمیم‌ها و تعدیلات در audit trail append-only درج شود؛ اطلاعات حساس در log عمومی نوشته نشود.
- AI می‌تواند کیفیت تصویر را بررسی، اطلاعات قابل‌خواندن را استخراج یا موارد نیازمند بررسی را علامت‌گذاری کند؛ اما حق اعلام قطعی جعلی‌بودن، رد یا پذیرش اسکناس، یا اجرای تعدیل مالی را ندارد.
- رویه نگهداری، ارجاع، گزارش‌دهی و تحویل اسکناس باید با مقررات و دستورالعمل‌های نافذ افغانستان و مرجع پولی/صلاحیت‌دار تطبیق داده شود.



## بستن حساب روزانه صرافی (Daily Branch and Cashier Closing)

### هدف
فراهم‌کردن روند منظم برای بررسی و بستن روز کاری هر شعبه و صندوق، با امکان تهیه گزارش تجمیعی برای مدیر اصلی صرافی.

### امکانات
- تعیین تاریخ کاری و ساعت/منطقه زمانی شعبه؛ پشتیبانی از روز کاری‌ای که مطابق برنامه شعبه از نیمه‌شب عبور می‌کند.
- تهیه خلاصه روزانه خرید و فروش به تفکیک ارز، مبلغ، نرخ، کارمزد و وضعیت معامله.
- نمایش موجودی آغاز روز، ورود و خروج، انتقال‌ها و موجودی محاسبه‌شده پایان روز برای هر صندوق و هر ارز.
- ثبت شمارش واقعی پول توسط صندوقدار و مقایسه آن با موجودی محاسبه‌شده سیستم.
- نمایش اختلاف صندوق (اضافه یا کسری) به تفکیک ارز، همراه با توضیح، مسئول و روند بررسی.
- خلاصه حواله‌های ایجادشده، پرداخت‌شده، پرداخت ناقص، لغوشده و در انتظار؛ تفکیک وضعیت قطعی از موارد pending/offline.
- خلاصه دریافت‌ها، پرداخت‌ها، انتقال‌های صندوق و سایر عملیات روزانه مرتبط.
- گزارش سود و زیان روزانه فقط بر مبنای قواعد حسابداری تأییدشده و معاملات/ثبت‌های قطعی؛ نمایش موارد تخمینی یا هنوز تطبیق‌نشده به‌صورت جداگانه.
- تأیید صندوقدار و بررسی/تأیید مدیر یا مسئول مجاز طبق سیاست شعبه؛ پشتیبانی از تحویل صندوق بین دو کارمند.
- تولید گزارش قابل چاپ و خروجی PDF/Excel با زمان تهیه، شعبه، صندوق، ارزها، تهیه‌کننده و تأییدکنندگان.
- داشبورد مدیر اصلی برای مشاهده وضعیت بسته‌شدن همه شعبه‌ها و گزارش تجمیعی؛ مدیر شعبه فقط اطلاعات شعبه مجاز خود را می‌بیند.
- امکان بازکردن مجدد روز بسته‌شده فقط با مجوز ویژه، ثبت دلیل و audit؛ اصلاح ارقام از طریق اسناد اصلاحی و reversal/adjustment انجام شود، نه بازنویسی سوابق قبلی.
- پس از بسته‌شدن و تأیید شیفت یا صندوق، ثبت معامله، دریافت، پرداخت و انتقال جدید در همان شیفت/صندوق قفل شود؛ عملیات جدید باید در شیفت باز بعدی ثبت گردد.
- قفل باید در backend enforce شود و صرفاً مخفی‌کردن دکمه در رابط کاربری کافی نیست؛ درخواست‌های هم‌زمان یا آفلاینِ مربوط به شیفت بسته‌شده نیز نباید بدون اعتبارسنجی پذیرفته شوند.
- بازگشایی فقط برای مدیر یا نقش دارای مجوز ویژه، با دلیل اجباری، ثبت هویت تأییدکننده، زمان و audit مجاز باشد؛ در صورت نیاز، بازگشایی یک رویداد جدید باشد و سوابق بستن قبلی پاک نشود.
- گزارش بسته‌شدن باید وضعیت قفل را آشکارا نشان دهد؛ معاملات و اصلاحات مجاز پس از بازگشایی نیز با پیوند به دوره/شیفت اصلی قابل ردیابی باشند.

### کنترل‌های صحت و امنیت
- هر روز کاری و صندوق دارای وضعیت روشن باشد: باز، در حال شمارش، در انتظار تأیید، بسته‌شده یا نیازمند بررسی.
- بستن روز به‌صورت اتمیک و idempotent انجام شود تا تکرار درخواست باعث ثبت دوباره ارقام نشود.
- عملیات مالی آفلاین یا همگام‌نشده به‌عنوان قطعی نمایش داده نشود؛ موارد pending و cached از مانده تأییدشده جدا باشند.
- بستن نهایی در صورت وجود عملیات مالی نامشخص یا اختلاف حل‌نشده مطابق سیاست قابل تنظیم، متوقف یا با هشدار و تأیید مجاز انجام شود.
- سوابق معاملات و دفترکل پس از بستن روز تغییرناپذیر باقی بمانند؛ تمام تأییدها، شمارش‌ها، اختلاف‌ها، بازگشایی‌ها و خروجی‌ها در audit trail ثبت شوند.
- گزارش‌ها و خروجی‌ها فقط داده‌هایی را شامل شوند که کاربر اجازه دسترسی به آن‌ها را دارد.


## Customer Outstanding Balances and Partial Settlement

The system shall track customer amounts remaining unpaid or unsettled from exchange transactions. Each outstanding item must link to its originating transaction and record customer, branch, currency, original amount, amount settled, remaining balance, due date where applicable, and status. Support full and partial settlement with a clear allocation to the original balance, receipts, authorized adjustments, and customer statements. Balances must be maintained separately per currency; no implicit cross-currency netting. Posting must be atomic, idempotent, auditable, and reflected consistently in customer receivables/payables and the general ledger. Original financial entries remain immutable; corrections use approved reversal/adjustment workflows. Access is permission- and branch-scoped. Offline entries remain visibly pending until authoritative server validation and must not permit duplicate settlement. This extends the existing customer debit/credit and current-account ledgers rather than creating a duplicate source of truth.


## Customer Multi-Currency Exchange Transactions and Receipts

A customer may exchange one supported currency into another within a single transaction (for example, USD to AFN or EUR to USD). The transaction must capture the source amount and currency, destination amount and currency, approved applicable buy/sell rate, any fee and its currency, calculation/rounding details, branch, cashier, customer reference where required, and timestamp. The customer receipt must clearly show the complete calculation and final amount paid or received. Use precise decimal arithmetic and currency-specific precision; preserve the exact rate and terms used on a finalized transaction. Apply approval rules where configured, post financial entries atomically, prevent duplicate posting, and retain immutable audit history. Offline transactions must be marked pending until validated by the authoritative server.


## Customer Multi-Currency Transaction History

The customer profile shall provide an authorized, searchable history of the customer's exchange transactions across supported currencies and branches. Each entry should show date/time, source and destination currencies and amounts, applied rate, fees, branch, transaction reference, and lifecycle status (for example posted, reversed, pending synchronization). Provide filters by date range, currency pair, branch, and status, with permission-scoped access and appropriate masking of sensitive customer data. History must be sourced from immutable transaction records and linked reversals/adjustments, not duplicated editable summaries. Exports and printed statements require authorization and audit logging. Offline views must clearly distinguish cached records from pending or server-confirmed records.


## Customer Search and Identification

Authorized staff shall be able to find customer records using customer name, phone number, national ID/document reference, or unique customer code. Search must support safe normalization of phone numbers and names, exact/partial matching as appropriate, duplicate-customer warnings, and clear disambiguation when multiple records match. Sensitive identity values must be masked unless the user's permissions allow viewing them. Search results and access to customer profiles must be branch- and role-scoped, rate-limited where appropriate, and audit logged. Offline search is limited to locally cached records the user is authorized to access and must clearly indicate data freshness.


## Exchange Transaction Receipt Printing

The system shall generate printable and downloadable receipts for finalized exchange transactions. Receipts should include the exchange organization's name and logo, unique receipt/transaction reference, date and time, branch, authorized cashier identifier, source and destination currencies and amounts, applied rate, fees, and final amount delivered or received. A QR code may contain only a non-sensitive opaque reference that resolves through an authorized lookup; it is not proof of payment or approval. Support Dari, Pashto, and English with correct RTL/LTR layout, print preview, PDF output, and reprint marking/audit. Printing should be supported from web and mobile devices, including compatible Bluetooth and Wi-Fi/LAN printers where available. Offline receipts must visibly state pending status until the transaction is authoritatively confirmed; the receipt must never imply final posting when it is not.


## Cashier Daily Performance Reports

Each exchange organization may generate daily and date-range performance reports for its own cashiers, scoped to the branches and records the requesting manager is authorized to view. Reports should include transaction counts and volumes by currency and transaction type, attributable fees where supported by posted accounting data, reversals/cancellations, pending synchronization items, and cash shift opening/closing or over-short figures where available. Provide per-cashier and per-branch views, filters, and PDF/Excel/CSV exports. Clearly distinguish posted, reversed, pending, and cached records; do not present pending transactions as completed. Metrics must be traceable to source records and must not encourage unfair employee ranking without context. Enforce tenant isolation, role/branch permissions, and audit export/access events.


## Exchange Organization and Branch Business Hours

Each exchange organization shall configure its regular operating hours, working days, weekly closure days, and exceptional holidays or closures. Individual branches may inherit organization defaults or define their own schedules and special hours. The application shall display whether a branch is scheduled to be open or closed and show upcoming exceptions in the organization's configured timezone. Preserve historical schedule changes for audit and reporting. Calendar and schedule data should be available offline with clear last-updated information. Public holiday calendars may be suggested from verified sources but must remain reviewable and configurable by the organization; no unverified holiday rule should be hard-coded.


## Main Exchange Rate Board and Approved Rate Usage

The application shall provide an organization-scoped main rate board showing approved buy and sell rates for configured currencies. Authorized managers may create, update, schedule, and submit rate changes for approval according to organization policy. Staff shall use the currently effective approved rate during transactions; rates must not be silently changed after a transaction is finalized. Preserve rate history with effective dates/times, author, approver, branch scope, and reason for change. Branch-specific overrides may be enabled only by authorized organization policy and must be clearly distinguished. Display stale, expired, offline-cached, and pending-approval rates distinctly; offline transactions must retain the exact rate snapshot used and remain subject to server validation. The rate board may be displayed on the dashboard and a dedicated screen, with access controlled by role.


## Organization-Wide Currency Inventory

The system shall provide an organization-level view of currency balances across the exchange's authorized cashboxes, branches, bank accounts, and other approved custody locations. Show balances separately for each currency and allow drill-down by branch, cashbox, and location. Calculate balances from posted, reconciled ledger movements rather than editable summary fields; distinguish available, reserved/held, in-transit, and pending-sync amounts where applicable. Include opening/closing balances, inflows, outflows, transfers, and reconciliation differences, with date filters and authorized PDF/Excel/CSV exports. Transfers between locations must create linked, auditable entries and must not duplicate value. Enforce tenant and role/branch isolation; offline or unreconciled figures must be clearly labeled and never presented as confirmed available funds.


## Cashbox-to-Cashbox Transfers

Authorized staff shall be able to transfer funds between cashboxes within the same exchange organization, including cashboxes in the same or different branches where policy permits. Each transfer records source and destination cashboxes, currency, amount, initiating and receiving staff, timestamps, reason/reference, and lifecycle status. Require confirmation of receipt by the destination custodian, with configurable maker-checker approval for sensitive transfers. A transfer must create linked immutable debit/credit movements and update balances atomically only according to its defined custody/dispatch/receipt lifecycle; funds in transit must remain distinguishable from available cash. Generate a transfer receipt and retain a complete audit trail. Prevent negative balances unless an explicitly authorized policy allows them, prevent duplicate posting through idempotency keys, and reconcile discrepancies through a documented exception workflow. Offline transfers remain pending until authoritative validation and must never be shown as completed before confirmation.


## Initial Cashbox Balances and Opening Entries

During organization/branch onboarding or controlled migration to NEXORA, authorized staff shall record the opening physical balance of each cashbox separately by currency, as of a clearly defined opening date and time. The workflow must capture cashbox, branch, currency, counted amount, counting staff, reviewer/approver, supporting notes/documents, and the source of the opening figure. Opening balances must be posted through approved balanced opening journal entries and linked cashbox ledger movements; they must not be inserted as editable balance fields. Require independent review/approval and reconciliation where configured, prevent duplicate opening entries, and preserve immutable audit evidence. Opening figures must distinguish verified physical cash from estimated, unverified, in-transit, or pending amounts. Corrections after posting must use approved reversal/adjustment entries. Offline opening records remain drafts/pending until authoritative server validation.


## ثبت دریافت و پرداخت پول نقد

### هدف
ثبت دریافت و پرداخت نقدی روزمره در هر صندوق صرافی، با اتصال کامل به مشتری، کارمند مسئول و اسناد حسابداری.

### اطلاعات هر رویداد
- نوع عملیات: دریافت نقدی یا پرداخت نقدی.
- سازمان، شعبه و صندوق مربوط.
- مبلغ و ارز؛ پشتیبانی از چند ارز در یک صندوق با مانده جداگانه.
- مشتری مرتبط، در صورت وجود؛ عملیات بدون مشتری نیز فقط با دلیل مجاز ثبت شود.
- دلیل/شرح عملیات، تاریخ و زمان، کارمند ثبت‌کننده و شماره مرجع یکتا.
- رسید قابل چاپ و مشاهده مجدد؛ رسید بازچاپ‌شده با نشان «نسخه چاپی مجدد».
- وضعیت عملیات: پیش‌نویس، در انتظار تأیید، ثبت‌شده یا برگشت‌خورده.

### کنترل‌ها و حسابداری
- کنترل دسترسی بر اساس سازمان، شعبه، صندوق و نقش کاربر در backend.
- بررسی موجودی قابل استفاده پیش از پرداخت؛ جلوگیری از پرداخت بیش از موجودی، مگر در چارچوب مجوز و سیاست مصوب.
- ثبت مالی و تغییر مانده صندوق به‌صورت اتمیک؛ عدم ثبت دوباره با idempotency key و مرجع یکتا.
- ثبت دریافت/پرداخت در حسابداری دوطرفه با حساب مقابل مناسب؛ عدم اعتباردهی دوباره به رویداد واحد.
- عملیات نهایی‌شده قابل ویرایش یا حذف نیستند؛ اصلاح فقط از راه برگشت یا ثبت تعدیلِ مرتبط با عملیات اصلی انجام می‌شود.
- امکان الزام تأیید مدیر برای پرداخت‌ها یا دریافت‌های حساس طبق سیاست سازمان.
- ثبت کامل audit شامل صندوق، کاربر، دستگاه، زمان، دلیل و نتیجه؛ بدون ثبت رمزها یا اسرار.
- در حالت آفلاین، رویداد فقط به‌عنوان محلی/در انتظار همگام‌سازی نمایش داده شود؛ تا تأیید سرور مرجع، پرداخت نهایی یا موجودی قطعی اعلام نشود.
- گزارش‌گیری و فیلتر بر اساس تاریخ، نوع عملیات، ارز، صندوق، شعبه، مشتری و کارمند.


## ثبت نقش‌های کارمندان در هر معامله

برای هر معامله، علاوه بر کارمند ایجادکننده، تمام کارمندانی که در مراحل آن نقش دارند به‌صورت جداگانه ثبت شوند:
- ثبت‌کننده معامله و زمان ثبت.
- بررسی‌کننده یا حسابدار و زمان بررسی، همراه با نتیجه و توضیح در صورت رد یا برگشت.
- تأییدکننده یا مدیر و زمان تأیید؛ در صورت عدم نیاز به تأیید، این مرحله به‌عنوان «نیاز ندارد» مشخص شود.
- کارمند پرداخت‌کننده/تحویل‌دهنده پول و کارمند دریافت‌کننده/تحویل‌گیرنده، هرگاه با ثبت‌کننده متفاوت باشند.
- هر اقدام بعدی مانند لغو، برگشت، اصلاح یا بازگشایی، همراه با عامل، زمان، دلیل و ارجاع به رویداد اصلی.

هر نقش باید از حساب کاربری معتبر و در محدوده سازمان و شعبه مجاز انتخاب شود؛ نام کارمند به‌تنهایی هویت یا مجوز را ثابت نمی‌کند. سیستم باید از خودتأییدی در گردش‌کارهایی که جداسازی وظایف لازم دارند جلوگیری کند. مراحل لازم بر اساس نوع و مبلغ معامله و سیاست سازمان قابل تنظیم باشند.

این اطلاعات در تاریخچه غیرقابل‌دست‌کاری معامله و audit trail نگهداری شوند و در جزئیات معامله، رسیدهای مدیریتی و گزارش عملکرد قابل مشاهده باشند؛ نمایش اطلاعات حساس و خروجی گرفتن همچنان تابع مجوزهای کاربر باشد. ثبت نقش‌ها و تغییر وضعیت باید اتمیک، دارای شناسه یکتا و در حالت آفلاین تا تأیید سرور با وضعیت «در انتظار همگام‌سازی» مشخص باشد. ثبت نقش‌های مختلف نباید باعث ایجاد چندباره معامله یا چندباره ثبت مالی شود.
