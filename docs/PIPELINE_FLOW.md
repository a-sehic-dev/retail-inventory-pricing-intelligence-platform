## Pipeline flow (operational)

This project is structured like an internal ops platform with an idempotent ingestion + intelligence loop.

### End-to-end run
- **Generate messy feeds**: `app.ingestion.sample_data.generate_raw_feeds`
- **Initialize SQLite tables**: `app.storage.db.init_db`
- **Ingest + normalize + dedupe**: `app.ingestion.pipeline.ingest_raw_feeds`
- **Compute intelligence**
  - Alerts: `app.analytics.service.generate_alerts`
  - Repricing: `app.analytics.service.generate_repricing_recommendations`
  - Snapshots: `app.analytics.service.snapshot_analytics`
- **Export reporting**: `app.exports.excel_report.build_excel_report`

### Idempotency (important for real ops)
The ingestion pipeline uses a stable SHA256 `source_row_hash` per logical record and stores it as a unique key.
Re-running ingestion:
- skips already-seen rows
- updates product dimension fields when new sources provide better data

