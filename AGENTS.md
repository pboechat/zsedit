# Project instructions

These instructions apply to work in this repository.

## Python package

- Keep the importable package under `src/zsedit`.
- Keep the CLI entry point exposed as `zsedit` through `pyproject.toml`.
- Keep localisation data and item catalogue data packaged with the distribution.
- Prefer small, focused changes with clear user-facing behaviour.

## Validation

### Pre-commit

After changing any file in this project, run:

```sh
pre-commit run --all-files
```

Resolve formatting, import ordering, and repository hook failures before considering the change complete.

### Tests and checks

- Run the relevant test suite when behaviour changes.
- Check `git diff --check` before committing.
- For installer changes, test both checkout installation and standalone archive installation when practical.

## Versioning

Evaluate the version bump for every user-visible or distribution-related change. Follow Semantic Versioning (`MAJOR.MINOR.PATCH`):

- **Major**: incompatible CLI or save-editing behaviour, a major structural redesign, or a fix for a crippling bug that changes the supported contract. A first stable public release may use `1.0.0` when the project is ready to declare its public contract.
- **Minor**: new backwards-compatible actions, options, supported languages, item capabilities, or other meaningful features; ordinary bug fixes that materially improve behaviour may also be grouped into a minor release when appropriate.
- **Patch**: small contained fixes, documentation-only changes, dependency maintenance, code formatting, and cosmetic output changes.

When bumping the version, update every authoritative version location together, currently `pyproject.toml` and `src/zsedit/__init__.py`. Keep the CLI version output consistent with that value.

If a change does not warrant a bump, record that judgement in the work summary. Do not bump versions mechanically for every edit.
