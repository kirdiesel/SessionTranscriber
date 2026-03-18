---
phase: 03
slug: output-ux-ops
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-03-18
---

# Phase 03 Ч Validation Strategy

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
| 03-01-01 | 01 | 1 | OUT-01 | unit | `python -m pytest -q` | W0 | pending |
| 03-01-02 | 01 | 1 | OUT-02 | unit | `python -m pytest -q` | W0 | pending |
| 03-01-03 | 01 | 1 | UX-01 | unit | `python -m pytest -q` | W0 | pending |
| 03-01-04 | 01 | 1 | LOG-01 | unit | `python -m pytest -q` | W0 | pending |

*Status: pending Ј green Ј red Ј flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_output_format.py` Ч формат и склейка сегментов
- [ ] `pytest` install and minimal config

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Progress bars in console | UX-01 | визуальна€ проверка | «апустить `python main.py` и убедитьс€ в tqdm |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 10s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
