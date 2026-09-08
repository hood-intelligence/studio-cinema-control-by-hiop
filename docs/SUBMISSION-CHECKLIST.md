# Submission Gate

Do not submit until every checkbox is evidenced.

- [x] Hosted public project URL returns the UI and `/healthz`. (`https://studio-cinema-control-hiop-483518734142.us-central1.run.app`)
- [ ] Repository is public and contains the top-level Apache-2.0 license.
- [ ] `google-adk` is imported and Gemini is actually called during the recorded run.
- [ ] Official `mcp-clickhouse` is installed, launched, and `run_query` is actually called at runtime.
- [ ] ClickHouse telemetry query shows the same trace ID used in the UI.
- [ ] High-risk demo returns `PERMIT_WITH_APPROVAL` + `NO_DISPATCH`.
- [ ] Human approval fact is recorded but does not directly dispatch.
- [ ] Fresh permission decision returns `PERMIT` before dispatch.
- [ ] Fossil receipt is produced after dispatch.
- [ ] Permission Δ remains 0.
- [ ] Duplicate approval/effect test passes.
- [ ] Cross-tenant test passes.
- [ ] No API keys/secrets exist in repo or video.
- [ ] Demo video is <= 3:00 and publicly visible on YouTube/Vimeo. (Local file captured: `Downloads\STUDIO-CINEMA-CONTROL-BY-HIOP-DEMO.mp4`, ~1:39. Upload still required.)
- [ ] Devpost text accurately describes what is implemented, not aspirational features.
- [ ] Repository build/deploy steps have been tested from a clean checkout.
