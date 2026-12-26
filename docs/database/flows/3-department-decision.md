# Flow 3 · Department decision

← [2 Mail pipeline](2-mail-pipeline.md) · Next → [4 Review and corrections](4-review-and-corrections.md) · Code: `worker/department_decision.py`, `worker/analysis.py`

Principle: **a wrong forward is worse than no forward.** When unsure, mail stays in *General* and goes to review.

![Department decision](../images/routing-decision.svg)

## Inputs

| Input | From |
|---|---|
| Active departments (name, description, `routing_keywords`) | `departments` |
| Threshold | `clients.dept_confidence_limit` → else `settings.dept_confidence_limit` (0.70) |
| Past human decisions as examples | `mail_feedback` (field `department`) |
| Local classifier score | keyword/description match, `local_dept_confidence` |
| LLM score | Ollama, `llm_dept_confidence` (+ `llm_usage_logs` row) |

## `dept_source` values

| Value | Department | `department_disagreement` |
|---|---|---|
| `routing_rule` | The one matching department, confidence 1.0 | 0 |
| `rule_conflict` | General | 1 |
| `consensus` | Both classifiers agree | 0 |
| `disagreement` | General | 1 |
| `local` / `ollama` | The only classifier above threshold | 0 |
| `uncertain` | General | 0 |

## Same call also sets sentiment and importance

```mermaid
flowchart LR
    P{"active profile?"} -- no --> SK["analysis_status=Skipped<br/>needs_review=1"]
    P -- yes --> LO["Local first: keyword sentiment +<br/>importance (no match → default level)"]
    LO --> AI{"Ollama returned<br/>valid JSON?"}
    AI -- yes --> OV["LLM sentiment + known level<br/>replace the local values"]
    AI -- no --> NR
    OV --> NR["needs_review = no department<br/>OR disagreement<br/>OR confidence < analysis_min_confidence"]
```

Reanalysis (`keep_routing=True`) refreshes sentiment and importance **only**: department columns stay, and a mail a person already reviewed (`overridden_by` set) stays out of the review queue.
