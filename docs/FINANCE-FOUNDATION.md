# Finance foundation

This increment establishes the initial multi-tenant financial domain:

- Global currency catalog.
- Organization/branch-scoped exchange rates.
- Organization-scoped customers and cashboxes.
- Exchange transaction records with draft/posted/reversed lifecycle fields.
- Append-only ledger entries and a journal posting service.
- Journal posting validates branch ownership and debit/credit equality separately for each currency, and writes all entries atomically.

## Important implementation boundaries

- Balances are not stored on cashboxes; they must be derived from posted ledger entries.
- Posted ledger entries cannot be edited or deleted through the model API. Corrections must use reversal journals.
- This is a domain foundation, not a complete financial workflow. Customer/cashbox/rate/transaction REST endpoints, transaction approval rules, reversal workflow, audit-chain signing, reconciliation, and comprehensive tenant-isolation tests remain to be implemented.
- Generate migrations locally with `python manage.py makemigrations finance`, then apply with `python manage.py migrate`. These migrations have not been generated or tested in this commit.
- Before production use, add database-level immutability protections and test every financial posting path.
