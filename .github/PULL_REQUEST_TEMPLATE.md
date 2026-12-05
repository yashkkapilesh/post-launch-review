## What does this change?

<!-- One or two sentences. Link the issue if there is one. -->

## Checklist

- [ ] `ruff check .` and `python -m pytest -q` pass
- [ ] If outputs changed: regenerated `examples/output/` (`cd examples && post-launch-review prd.md metrics.csv --feedback feedback.csv -q --out-dir output`) and copied the example inputs to `src/post_launch_review/demo/` if they changed
- [ ] No runtime dependencies added (stdlib only)
- [ ] CHANGELOG.md updated under "Unreleased"
