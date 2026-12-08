# Contract Renewal Indexer & Uplift Automator (HUBSPOT)

Automatically calculates contract price adjustments based on global inflation indices like CPI or IGP-M and updates renewal deals with the new ARR. It prevents revenue leakage by ensuring multi-year contracts are indexed accurately at the point of renewal.

- **Live Cloud Console & OAuth Install:** https://www.cronorio.com.br/platform-hub/apps/hubspot/contract-renewal-indexer-uplift-automator
- **REST Execution Endpoint:** `https://www.cronorio.com.br/platform-hub/api/hubspot/contract-renewal-indexer-uplift-automator/execute`
- **Webhook Receiver:** `https://www.cronorio.com.br/platform-hub/webhooks/hubspot/contract-renewal-indexer-uplift-automator`
- **Commercial License (Stripe / PIX):** https://www.cronorio.com.br/venture-studio/apps/contract-renewal-indexer-uplift-automator/checkout.php?plan=Pro&amount=79

## Run Tests Locally
```bash
pytest test_handler.py -v
```
