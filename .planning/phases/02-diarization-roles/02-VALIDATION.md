---
phase: 02
slug: diarization-roles
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-17
---

# Phase 02 Ч Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x |
| **Config file** | none Ч Wave 0 installs |
| **Quick run command** | `python -m pytest -q` |
| **Full suite command** | `python -m pytest` |
| **Estimated runtime** | ~5 seconds |

---

## Sampling Rate

- **After every task commit:** Run `python -m pytest -q`
- **After every plan wave:** Run `python -m pytest`
- **Before `$gsd-verify-work`:** Full suite must be green
- **Max feedback latency:** 10 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 02-01-01 | 01 | 1 | DIAR-01 | unit | `python -m pytest -q` | W0 | pending |
| 02-01-02 | 01 | 1 | DIAR-02 | unit | `python -m pytest -q` | W0 | pending |
| 02-01-03 | 01 | 1 | ROLE-01 | unit | `python -m pytest -q` | W0 | pending |
| 02-01-04 | 01 | 1 | ROLE-02 | unit | `python -m pytest -q` | W0 | pending |

*Status: pending Ј green Ј red Ј flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_alignment.py` Ч overlap alignment and short segment merge
- [ ] `tests/test_roles.py` Ч role mapping heuristic
- [ ] `pytest` install and minimal config

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| ƒиаризаци€ на реальном аудио | DIAR-01 | «ависит от модели/данных | «апустить на реальном .webm и проверить выход |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 10s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
