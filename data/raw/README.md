This folder contains simulated raw feeds for the platform.

The project intentionally generates *messy* inputs to resemble real multi-channel operations:
- inconsistent date formats
- duplicated order lines
- SKU aliases and casing differences
- missing values
- malformed prices and mixed currencies
- products present in one feed but missing in another

Generate the sample feeds (CSV + Excel) with:

```powershell
.\run_pipeline.ps1
```

or:

```powershell
python -m app.cli generate-sample-data
```

