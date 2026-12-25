"""Human-readable report: English summary + Arabic control sheet."""
from .allocate import GATE_AR


def _cell_label(c):
    return f"{c['cell'][0]}..{c['cell'][0]+1}N {c['cell'][1]}..{c['cell'][1]+1}E"


def render(result):
    s = result["summary"]
    lines = []
    lines.append("JaradGate — desert-locust surge gate & QAFZA allocation")
    lines.append("=" * 64)
    lines.append(f"Model fingerprint: {result.get('model_fingerprint', '?')}   "
                 f"sheet valid for assessment date {result['as_of']} "
                 f"(re-assess with fresh observations; do not reuse stale sheets)")
    lines.append(f"As of {result['as_of']}   cells judged: "
                 f"{len(result['cells'])}   teams: {s['teams']}   "
                 f"pesticide: {s['pesticide_litres']:.0f} L   "
                 f"horizon: {s['horizon_days']} days")
    lines.append("")
    lines.append("Cells (gate uses safety-upper P(>=500 ha gregarious "
                 "area within 42 days)):")
    for c in sorted(result["cells"], key=lambda x: -x["p_upper"]):
        if c["gate"] == "SURVEY_FIRST":
            lines.append(f"  {_cell_label(c):<18} {c['region']:<4} "
                         f"SURVEY_FIRST ({c.get('reason', 'insufficient data')})")
            continue
        alloc = (f"ALLOCATED {c['litres']:.0f} L, {c['team_days']:.1f} team-days"
                 if c["allocated"] else "not allocated")
        lines.append(
            f"  {_cell_label(c):<18} {c['region']:<4} "
            f"{c.get('location', '')[:18]:<18} "
            f"greg42 {c['greg_area_42']:.0f}ha  p={c['p_surge']:.0%} "
            f"(upper {c['p_upper']:.0%})  fledge ~{c['days_to_fledging']:.0f}d  "
            f"{c['gate']:<10} {alloc}")
    lines.append("")
    lines.append("QAFZA allocation (equity floor first, then marginal "
                 "uncovered risk):")
    if result["schedule"]:
        for i, a in enumerate(result["schedule"], 1):
            lines.append(
                f"  {i}. cell {a['cell']} ({a['region']}) {a['gate']} "
                f"treat {a['treated_ha']:.0f} of {a['treatable_ha']:.0f} ha, {a['litres']:.0f} L, "
                f"{a['team_days']:.1f} team-days [{a['phase']}]")
    else:
        lines.append("  (no TREAT_NOW/PREPARE cells — survey and re-check)")
    lines.append(f"Used {s['litres_used']:.0f} L of {s['pesticide_litres']:.0f} L; "
                 f"{s['team_days_used']:.1f} team-days. "
                 f"Uncovered expected risk: {s['uncovered_risk_ha']:.0f} ha "
                 f"in {s['uncovered_cells']} cell(s).")
    for r in s["revisit"][:5]:
        lines.append(f"  revisit cell {r['cell']} ({r['region']}) by "
                     f"{r.get('revisit_by', '?')} — "
                     f"{r['expected_uncovered_ha']:.0f} expected ha uncovered")
    lines.append("")
    lines.append("Arabic control sheet / ورقة المكافحة:")
    for c in sorted(result["cells"], key=lambda x: -x["p_upper"]):
        lines.append(f"  {_cell_label(c)} ({c['region']}): {GATE_AR[c['gate']]}")
    lines.append("تنبيه: هذه الأداة دعم قرار لا بديل عن مركز مكافحة الجراد. "
                 "المبيد يُرش فقط بفرق مرخصة وبمعدات الوقاية. "
                 "غياب المشاهدات لا يعني غياب الجراد.")
    lines.append("Note: decision support only — never a substitute for the "
                 "national locust centre. Pesticide only by licensed "
                 "operators with PPE. No observations never means no locusts.")
    return "\n".join(lines)
