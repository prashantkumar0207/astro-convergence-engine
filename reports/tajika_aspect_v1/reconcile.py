"""ADR-0155 s4, s5.8 A0: compare a filled TAJIKA_ASPECT_V1 transcription form with Claude's sealed transcription.

Every cell is classed by its key path:
- compared cells (values, positions, kinds and rules), checked exactly. A rule in f or d is compared by value at f = 0, 1/2, 1, ...,
  30 (and d = 30r + f for the remainder it belongs to), so an equal rule written differently agrees;
- review cells (descriptions and notes), listed side by side for a human reader and never counted as agreement or disagreement.
A cell that is null on either side is a disagreement if the other side holds a value.

    python reports/tajika_aspect_v1/reconcile.py <filled form> [<reference>]   # JSON report; exit 1 on any disagreement
"""

import ast
import json
import re
import sys
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
REFERENCE = HERE / "witness" / "transcription_claude.json"
HEADER = {"form", "form_version", "transcriber", "witness", "notation", "instructions", "notes"}
#: Key paths (regular expressions over "/"-joined keys) of the compared cells.
COMPARED = (
    r"T1_places/(samarasimha_value|vamana_haribhatta_value|kind)/\d+", r"T1_places/no_aspect_places",
    r"T2_n1_constants/(by_remainder|difference_column)", r"T3_tuka_table/(rows|samarasimha_rows|remainders_without_row)",
    r"T4_n2_easy_method/by_remainder/\d+", r"T5_example_177/(aspected|aspecting)/(planet|longitude)",
    r"T5_example_177/stated_value_easy_method", r"T6_n3_tuka/by_remainder_(vamana|samarasimha)_ratios/\d+",
    r"T7_orbs/degrees/\w+", r"T9_itthashala/perfected_limit_degrees", r"T10_examples/E\d/planets/\w+",
    r"T10_examples/E\d/stated", r"T11_strength/worked/\w+",
)
RULES = (r"T4_n2_easy_method/by_remainder/(\d+)", r"T6_n3_tuka/by_remainder_\w+_ratios/(\d+)")


def leaves(node, path=()):
    if isinstance(node, dict):
        for key, value in node.items():
            yield from leaves(value, path + (key,))
    else:
        yield "/".join(path), node


def evaluate(text, **names):
    source = str(text).replace(" ", "").replace("x", "*")
    source = re.sub(r"(\d)([a-z(])", r"\1*\2", source)
    source = re.sub(r"\)([\d(a-z])", r")*\1", source)
    tree = ast.parse(source, mode="eval")

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int):
            return F(node.value)
        if isinstance(node, ast.Name) and node.id in names:
            return F(names[node.id])
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -ev(node.operand)
        if isinstance(node, ast.BinOp) and type(node.op) in (ast.Add, ast.Sub, ast.Mult, ast.Div):
            a, b = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Add):
                return a + b
            if isinstance(node.op, ast.Sub):
                return a - b
            return a * b if isinstance(node.op, ast.Mult) else a / b
        raise ValueError(text)

    return ev(tree)


def normal(value):
    if isinstance(value, list):
        return [normal(v) for v in value]
    if isinstance(value, (int, float)):
        return str(F(value))
    if isinstance(value, str):
        text = value.strip().lower().replace(" ", "")
        try:
            return str(F(text))
        except (ValueError, ZeroDivisionError):
            return text
    return value


def rule_equal(path, a, b):
    remainder = next(int(m.group(1)) for pattern in RULES if (m := re.fullmatch(pattern, path)))
    try:
        for k in range(61):
            f = F(k, 2)
            d = 30 * remainder + f
            if evaluate(a, f=f, d=d) != evaluate(b, f=f, d=d):
                return False
        return True
    except (ValueError, SyntaxError, ZeroDivisionError, TypeError):
        return normal(a) == normal(b)


def reconcile(form, reference):
    mine, theirs = dict(leaves(reference)), dict(leaves(form))
    disagreements, review, compared = [], [], 0
    for path in sorted(set(mine) | set(theirs)):
        if path.split("/")[0] in HEADER or path.split("/")[-1] == "locator":
            continue
        a, b = mine.get(path), theirs.get(path)
        locator = mine.get("/".join(path.split("/")[:1] + ["locator"]))
        if not any(re.fullmatch(p, path) for p in COMPARED):
            review.append({"cell": path, "locator": locator, "claude": a, "second": b})
            continue
        compared += 1
        if a is None or b is None:
            same = a is None and b is None
        elif any(re.fullmatch(p, path) for p in RULES):
            same = rule_equal(path, a, b)
        else:
            same = normal(a) == normal(b)
        if not same:
            disagreements.append({"cell": path, "locator": locator, "claude": a, "second": b})
    return {"compared_cells": compared, "disagreements": disagreements, "review_cells": review}


def main():
    form = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    reference = json.loads(Path(sys.argv[2] if len(sys.argv) > 2 else REFERENCE).read_text(encoding="utf-8"))
    report = reconcile(form, reference)
    print(json.dumps(report, indent=1, ensure_ascii=True))
    return 1 if report["disagreements"] else 0


if __name__ == "__main__":
    sys.exit(main())
