---
role: Brief editing and publishing instructions
---

# Architect brief

## Summary

Edit the brief in `publish/` and regenerate its PDF after every site update.

- Run `python brief/build.py` from the repository root after changing the brief. Use `--charts` when changing a chart generator.
- Keep the PDF at `publish/autoinstrumentation-architect-brief.pdf` and use paths relative to `publish/` for the site's bundled files.
- Upload `publish/` as a unit. Generators and project notes live alongside it.
