"""Browser collect (06-collect-dates.md 14.3, Q03 · CL-13): Lambda `rqa-collect-browser`.

`render` is pure (a browser port, the body link, the version text, the state payload) and is
shared with the download Lambda, which unpacks the rendered page. `chromium` is the Playwright
adapter the container image runs (ingest/collect/browser/Dockerfile); tests use a fake port.
"""
