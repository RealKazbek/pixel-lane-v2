# Contributing to Pixel Lane

Thank you for considering a contribution.

Pixel Lane is a research and engineering project for urban-traffic modelling, simulation, and adaptive signal-control experiments. Contributions should improve reproducibility, correctness, safety, or developer experience.

## Before you start

1. Read the root [README](README.md) to understand the system and its current capabilities.
2. Review the relevant documentation under [docs/](docs/) and the component-specific README before changing a subsystem.
3. Check existing issues and pull requests to avoid duplicating work.
4. For a substantial change, open an issue first to discuss the approach.

## Development principles

- Keep changes focused and explain the problem they solve.
- Preserve existing API contracts unless a breaking change is explicitly discussed.
- Keep simulation results reproducible. Document seeds, scenario settings, and relevant environment assumptions.
- Do not present simulated or bench-top results as deployment-ready traffic-control capability.
- Preserve safety interlocks and the project's simulation/bench-top-only boundary.
- Never commit credentials, private datasets, personal information, generated secrets, or local environment files.

## Pull request checklist

- [ ] Explain the motivation and scope.
- [ ] Describe affected components and any API/data-contract changes.
- [ ] Add or update tests for changed behavior.
- [ ] Run the relevant test suite and report the exact command and result.
- [ ] Update documentation and examples where needed.
- [ ] Include screenshots or reproducible experiment output for user-facing or research-result changes.
- [ ] Call out limitations, assumptions, and follow-up work.

## Testing

Run the tests relevant to the code you changed. For Python services, use the repository's configured pytest setup. For the web application, use the package scripts defined in `apps/web/package.json`.

Do not claim the full project test suite passes unless you ran the complete suite against the commit being proposed. Include failures and skipped tests in your PR description.

## Scope and review

The maintainer may request changes, narrow the scope, or close contributions that are unsafe, unrelated, unverifiable, or inconsistent with the project's research goals. By submitting a contribution, you agree that it may be distributed under the repository's [MIT License](LICENSE).
