---
name: render-brief-pdf
description: Rebuild the Russian architect brief PDF after edits to the HTML, styles, or charts in brief/publish. Validate local links and write the fixed-name PDF beside the HTML.
---

# Render the architect brief

## Summary

Use the local Chromium print engine to export `brief/publish/index.html` with its print CSS, bundled fonts, and chart images. The output is `brief/publish/autoinstrumentation-architect-brief.pdf`.

From the repository root run:

```powershell
python brief/build.py
```

Run the build after every brief update. It checks local links, section anchors, and CSS assets and verifies one PDF page per `section.page` before replacing the export. If pagination fails, inspect the affected section and its print styles in `brief/publish/style.css`. Visually check the affected PDF pages after layout changes.

When a PDF viewer holds the export open, the build reports the lock. Close the open copy and rebuild at the fixed path. Upload the complete `brief/publish/` folder. See the [brief README](../../../brief/README.md) for the chart rebuild command.
