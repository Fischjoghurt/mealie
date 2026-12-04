# Personal agent setup (lives only on the `personal-import-hook` branch; rebase features --onto mealie-next before upstream PRs)
## Agent skills

### Issue tracker

GitHub Issues on the fork `Fischjoghurt/mealie` (always pass `-R Fischjoghurt/mealie`; `gh` defaults to upstream). See `docs/agents/issue-tracker.md`.

### Triage labels

Default five-role vocabulary (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
