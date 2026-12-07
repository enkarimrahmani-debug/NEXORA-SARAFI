# NEXORA SARAFI — Implementation Delivery

## Delivered in this implementation batch

The first backend foundation is now in the repository:

- Organization/tenant model with lifecycle status and unique slug.
- Organization membership linking Django users to one organization.
- Branch model scoped to an organization with organization-unique branch codes.
- Explicit user-to-branch access assignments.
- Organization-scoped roles, permissions, role permissions, and membership role assignments.
- Django admin registrations for the foundation models.
- Tenant membership lookup and organization queryset filtering helpers.
- CSRF-protected Django session authentication endpoints (CSRF token, login, current user, logout).
- REST framework configured to accept browser session authentication only; Basic Authentication is not enabled.
- React frontend login screen connected to the Django session endpoints through the Vite development proxy.
- Frontend restores the signed-in session on reload, displays the authenticated user's account name, and provides CSRF-protected logout.
- Authenticated read-only API for the signed-in user's organization/branch context.
- Organization branch-list API that checks active membership and limits non-admin users to explicitly assigned branches.
- Initial API tests for primary-admin scope, branch-user scope, outsider denial, and anonymous access.
- Core applications registered in Django settings.\n- Tenant-scoped RBAC permission resolver, stable permission catalog, branch-access helper, and effective-permissions API.
- Organization-scoped role listing/creation and membership-role assignment endpoints, with tenant ownership validation.
- Member branch-access read/replace API with organization-bound branch validation and atomic assignment updates.\n- Initial RBAC service tests for primary-admin scope, role grants, suspended memberships, and branch isolation.

## Files added or updated

- `backend/config/settings.py`
- `backend/apps/organizations/apps.py`
- `backend/apps/organizations/models.py`
- `backend/apps/organizations/admin.py`
- `backend/apps/organizations/services.py`
- `backend/apps/organizations/migrations/__init__.py`
- `backend/apps/branches/apps.py`
- `backend/apps/branches/models.py`
- `backend/apps/branches/admin.py`
- `backend/apps/branches/migrations/__init__.py`
- `backend/apps/accounts/apps.py`
- `backend/apps/accounts/models.py`
- `backend/apps/accounts/admin.py`
- `backend/apps/accounts/migrations/__init__.py`

## Browser session authentication

- `GET /api/auth/csrf/` — sets the CSRF cookie and returns a CSRF token.
- `POST /api/auth/login/` — accepts JSON `{\"username\": \"...\", \"password\": \"...\"}` and creates a session. Send the CSRF token in `X-CSRFToken` and keep cookies enabled.
- `GET /api/auth/me/` — returns the authenticated user's basic profile; returns HTTP 401 when signed out.
- `POST /api/auth/logout/` — ends the current session; requires the CSRF token.

The API uses Django session cookies and CSRF protection. Configure HTTPS and secure cookie settings before any public production deployment. Password reset, MFA, login throttling, and account recovery are not implemented yet.

## Organization context API (read-only)

- `GET /api/me/context/` — returns active organization memberships for the authenticated user. Primary administrators receive all active branches in their organization; other members receive only branches explicitly assigned to them.
- `GET /api/organizations/<organization_uuid>/branches/` — returns active branches after validating the authenticated user's active membership. Non-primary administrators are restricted to their assigned branches.
- Both endpoints require authentication. These endpoints are read-only; organization/branch creation and role assignment are not exposed yet.

Run the initial API tests with:

```powershell
python manage.py test apps.organizations.tests apps.accounts.tests
```

## Role and permission foundation\n\n- `GET /api/me/permissions/?organization_id=<uuid>` returns the effective permission codes for an active organization membership.
- `GET/POST /api/organizations/<uuid>/roles/` lists or creates roles; role creation requires `roles.manage`.
- `POST /api/organizations/<uuid>/members/<membership_uuid>/roles/` assigns a role after checking both membership and role belong to that organization.
- `GET/PUT /api/organizations/<uuid>/members/<membership_uuid>/branches/` reads or replaces branch assignments; requires `staff.manage` and rejects branches from other organizations.\n- Primary administrators receive the current permission catalog for their own organization.\n- Other users receive only permissions granted through roles assigned to their membership in that same organization.\n- `apps.accounts.permissions` provides reusable `has_permission` and `can_access_branch` helpers for enforcing checks inside future write APIs.\n- The permission catalog is a foundation; not every financial API exists yet, and each future endpoint must explicitly enforce its required permission and branch scope.\n\n## Local migration commands

Run from the backend directory after pulling the repository:

```powershell
python manage.py makemigrations organizations branches accounts
python manage.py migrate
python manage.py check
```

This is an initial implementation foundation, not the complete exchange platform. The browser login flow and organization context APIs are implemented, but the React dashboard's business data is still demo content and is not connected to financial APIs. Financial posting, endpoint-by-endpoint role/permission enforcement, full staff lifecycle APIs, tenant-isolation coverage for every business endpoint, offline synchronization, and production hardening remain outstanding. Do not use this foundation for production financial data until those controls and tests are completed.


## Finance foundation increment

The finance domain models are now registered: currency catalog, organization/branch-scoped exchange rates, customers, cashboxes, exchange transactions, ledger journals, and ledger entries. Atomic journal posting validates debit/credit equality per currency. See `docs/FINANCE-FOUNDATION.md` for constraints and outstanding work. Generate and apply finance migrations locally before running the backend. These changes have not yet been executed or tested.


## Finance API increment

Added tenant-scoped customer, exchange-rate, cashbox, and draft exchange-transaction endpoints, plus a branch-scoped accounting balance report derived from posted ledger entries. Added initial tests for tenant isolation, draft-only transaction creation, exchange-rate creation, and accounting report aggregation. These tests have been committed but have not been run. Finance database migrations still need to be generated and applied in the local environment.


## Transaction lifecycle and audit increment

Added cashbox-linked draft transactions, atomic posting to balanced multi-currency journals, opposite-journal reversal, ledger-derived cashbox balances, and append-only per-organization hash-chained audit events with an integrity-check endpoint. Added initial automated tests for posting/reversal, balances, tenant scoping, and audit integrity. Tests remain unexecuted; migration generation and local runtime validation are outstanding.


## Finance hardening increment

Added shared currency catalog API and seed command, customer detail/update API, transaction summary reporting, one-time cashbox opening balances, currency precision/rate amount checks, timezone-aware rate timestamps, cashbox locking and insufficient-funds checks during posting, model/admin protections for posted financial records, and audit-chain verification/tamper-detection coverage. All additions are committed but remain unexecuted and untested in the local environment.


## Organization staff management increment

Added tenant-scoped staff listing, linking an existing user account to an organization as a member, and activating/suspending non-primary memberships. Staff listing returns assigned roles and branch IDs; the existing role and branch-assignment endpoints complete the initial access-management flow. New membership and status changes are audited. Invitation emails and self-service invitation acceptance are not yet implemented.


## Organization and branch administration increment

Added authenticated staff listing, adding an existing user to an organization, suspending/reactivating non-primary memberships, branch creation, branch editing/deactivation, and audit records for these actions. Branch reads and writes now use explicit permission checks, and non-primary members can only edit branches assigned to them. Self-service invitations and email delivery remain outstanding.

Role assignment changes are now audited, and organization administrators can remove a role assignment with `DELETE /api/organizations/{organization_id}/members/{membership_id}/roles/` using a `role_id` body. Role creation and assignment remain organization-scoped.


## Dashboard and organization onboarding increment

Added authenticated organization onboarding (creates the organization, primary administrator membership, and initial branch), multiple-organization selection in the frontend, a first-run organization setup form, and a live dashboard API connection for summary counts, recent transactions, and latest rates. The dashboard no longer relies on hard-coded demo values for those connected sections. Other module pages and the historical chart remain presentation placeholders pending their dedicated APIs.


## Connected transaction workflow UI increment

The frontend now loads branches, currencies, cashboxes, and customers for the transaction form; creates a draft transaction through the API; and refreshes the dashboard/list after creation. The transaction list exposes authorized post and reverse actions, with reversal requiring a reason. Server-side accounting permission checks and cashbox-balance validation remain authoritative. The UI still depends on currencies and cashboxes being seeded/configured first.

The frontend now also includes connected create forms for customers, exchange rates, and cashboxes. Cashbox creation can optionally record an opening balance through a balanced ledger journal. These forms depend on the user's assigned permissions and the seeded currency catalog.

The frontend now includes an organization-wide branch selector. Dashboard summaries, transaction lists, rate lists, cashbox lists/balances, accounting balances, and transaction summary reports can be narrowed to the selected branch; server-side membership and branch-access checks remain in force.

The staff page now supports searching active existing accounts by username, email, first name, or last name and adding a selected account to the organization. New members are not automatically granted branch access or roles; an administrator must assign those separately. Self-service account invitations and password setup are still pending.

The staff page also exposes a permission editor for assigning/removing organization roles and replacing a member's allowed branch list. The UI calls the existing role and branch-assignment APIs; the backend still enforces `roles.manage`, `staff.manage`, and branch ownership rules.

New organizations are provisioned with four starting roles: branch manager, cashier, accountant, and employee. These are editable through the organization role API (system roles are marked in metadata); the primary administrator can assign them and set branch access.


## Staff lifecycle and access-control verification increment

The organization API now exposes the current staff lifecycle foundation:
- list members within the active organization (`GET /members/`), gated by `staff.view`;
- add an existing active platform user to the organization (`POST /members/`), gated by `staff.manage`;
- suspend or reactivate a non-primary member (`PATCH /members/{membership_id}/status/`), gated by `staff.manage`;
- search for active platform users not yet in the organization (`GET /available-users/?q=...`), gated by `staff.manage`;
- assign roles and branch access through their dedicated organization-scoped endpoints.

New automated tests cover denial without staff permissions and ensure member listings do not leak users from another organization. These tests are authored but have not yet been executed. Adding a member currently requires that the user account already exists on the platform; invitation email delivery and self-service registration remain future work.
