Basrar Engineering Review — 7 December 2026
Changes in this review
PDF export
Replaced whole-page slicing of one long dashboard screenshot with independent block capture and A4 page packing.
Report headings and narrative sections are captured as separate units; long narrative sections are chunked before capture.
KPI and chart cards are captured individually so a chart cannot be split between pages.
Added consistent page header/footer, page numbering, PDF metadata, JPEG compression, and exclusion of interactive controls.
Moved export logic into `frontend/src/components/pdfExport.js`.
Dashboard
Added Basrar Signature as the default theme, based on the site's beige/olive identity.
Kept all previous themes available.
Localized theme names in English and Arabic.
Explicitly styled Recharts tooltip label/value text and hover cursor; added an active bar treatment and light pie labels.
Removed the global forced 900 font weight from `index.css`; restored a readable type hierarchy and keyboard focus styling.
Offline analysis
Excluded identifier-like numeric fields from metric selection and correlation analysis.
Added robust-z extreme-outlier detection (absolute robust z-score greater than 10) as an investigation signal, not an automatic cleaning action.
Added row-level inspection of extreme outliers, IQR outliers, negative values, and high-missingness fields.
Added observed first-to-last period change, skewness interpretation, and stronger caveats around low-reliability forecasts.
Prevented misleading pie charts when the category aggregation contains only a top-N subset.
Added a specific warning when the leading segment contains an extreme value that may affect its ranking.
Reports and safeguards
Offline sessions now receive a deterministic report without calling the LLM narrator.
Fixed the offline report's cleaning audit interpretation so applied changes are reported and rejected changes are not.
Localized offline report framing in Arabic/English.
Tightened narrator instructions for executive tone, causality, forecast caveats, and evidence discipline.
Narrator number checks now validate against the exact fact sheet sent to the model rather than unrelated evidence in the session.
Starting a new AI run clears a previous offline-mode marker.
Evaluation
Added `backend/app/eval/run_offline_eval.py` for deterministic T1–T5 checks without API keys.
Added regression tests for offline report fallback, approval audit, robust outliers, identifier exclusion, T1 negative-profit handling, T3 high missingness, T4 seasonal peak, and T5 anomaly handling.
Verification performed
Backend regression suite: 15 tests passed.
Deterministic offline T1–T5 evaluation: 28/28 checks passed.
Frontend JSX/module syntax parsing: 9 files checked, no parse diagnostics.
Python compile check: passed.
A full Vite production build was not run in this environment because frontend dependencies were not installed; `npm ci` did not complete before the execution timeout. Run `npm ci`, `npm run lint`, and `npm run build` locally before merging.
Important data observation
The T1 dataset currently present in the uploaded project contains 1,620 rows, 120 duplicate rows, and 373 negative-profit rows before duplicate removal. Its truth file specifies 343 negative-profit unique rows after duplicates are removed. This is the value used by the new offline evaluation. Do not reuse earlier T1 counts from another dataset revision.
Remaining work / limitations
PDF content is still rasterized to preserve Arabic shaping and exact chart appearance; selectable/searchable text is not yet implemented.
The browser-side PDF export should be visually checked in Chrome and Edge with both English and Arabic exports, including datasets with unusually long narratives and many charts.
AI-provider quality and quota behavior still require live-provider evaluation; offline tests do not certify LLM performance.
Offline analysis is deterministic and more informative than before, but it is not equivalent to an expert human analyst or an AI agent that can interpret a user-specific business objective.
Forecasts must remain caveated; extreme outliers can materially distort forecasts and segment rankings.