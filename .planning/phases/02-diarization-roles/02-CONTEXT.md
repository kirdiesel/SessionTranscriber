# Phase 2: Diarization + Roles - Context

**Gathered:** 2026-03-17
**Status:** Ready for planning

<domain>
## Phase Boundary

��������� ����������, ����������� ����� � ��������, ��������� ����.
</domain>

<decisions>
## Implementation Decisions

### ���������� ����
- ������ �������� ������������ �� ������������� overlap �� �������.
- �������� ���������� �������� �� ��������������.
- � ������ �������� ���������� ������ `[OVERLAP]` ����� ��������.
- ���� ���������� �� ������.

### �������� ��������
- �����: <= 0.3 ���.
- ��������: ������� � ��������� ���������.
- ��������� �� ���� ��������.
- �� ���������� ��������.

### ���������� �����
- ���� 2 �������: �������� ������������ �� ����� �������� � ������ ����� (� ���� ������ ��������).
- ���� >2 �������: ������������ `������ 1..N`.
- ������� � ������: `��������:` / `������:`.
- ������������ speaker_id �� ��������������� (�������� ��� ����).
- ��� ������ ����������: ���������� (�� ����).

### Claude's Discretion
- ��� ������ ������� ������ (���� `?` ��� ���������).
</decisions>

<code_context>
## Existing Code Insights

### Reusable Assets
- `psycho_transcriber/transcribe.py` ���������� �������� � ����������
- `psycho_transcriber/main.py` ��������� `merged_segments`

### Established Patterns
- ���������������� ��������� � ���������� ���������

### Integration Points
- ���������� ������������ ����� `merged_segments` � WAV
</code_context>

<specifics>
## Specific Ideas

- �������� ������������ �� ����� �������� � ������ �����.
</specifics>

<deferred>
## Deferred Ideas

- None � discussion stayed within phase scope.
</deferred>

---
*Phase: 02-diarization-roles*
*Context gathered: 2026-03-17*
