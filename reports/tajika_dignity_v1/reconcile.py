"""Cell-by-cell reconciliation of the two TAJIKA_DIGNITY_V1 transcriptions (ADR-0151 s3).

Usage: python reconcile.py <claude.json> <ceo.json> <out.json>

Only representation is normalized (int vs str, '7 30' vs '7;30', diacritics in printed labels, case of labels).
No value is corrected. Every structured cell is compared; descriptive (prose) fields are listed for a manual reading.
"""
import json
import sys
import unicodedata

A = json.load(open(sys.argv[1], encoding="utf-8"))  # Claude
B = json.load(open(sys.argv[2], encoding="utf-8"))  # CEO


def norm(v):
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, str):
        s = unicodedata.normalize("NFKD", v.strip())
        s = "".join(c for c in s if not unicodedata.combining(c))
        parts = s.split(" ")
        if len(parts) == 2 and all(p.isdigit() for p in parts):
            s = ";".join(parts)
        return s.lower()
    if isinstance(v, list):
        return [norm(x) for x in v]
    if isinstance(v, dict):
        return {k: norm(x) for k, x in v.items()}
    raise TypeError(v)


cells = []  # (path, claude, ceo, agree)


def cmp(path, a, b):
    na, nb = norm(a), norm(b)
    if isinstance(na, list) and isinstance(nb, list) and len(na) == len(nb) and \
            all(not isinstance(x, (list, dict)) for x in na + nb):
        for i, (x, y) in enumerate(zip(na, nb)):
            cells.append((f"{path}[{i}]", x, y, x == y))
        return
    if isinstance(na, list) and isinstance(nb, list) and len(na) == len(nb):
        for i, (x, y) in enumerate(zip(a, b)):
            cmp(f"{path}[{i}]", x, y)
        return
    if isinstance(na, dict) and isinstance(nb, dict):
        for k in sorted(set(na) | set(nb)):
            if k not in na or k not in nb:
                cells.append((f"{path}.{k}", na.get(k, "<absent>"), nb.get(k, "<absent>"), False))
            else:
                cmp(f"{path}.{k}", a[k], b[k])
        return
    cells.append((path, na, nb, na == nb))


SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]

# T1, T2: whole structured forms
cmp("T1.verse", A["T1_domicile"]["verse"], B["T1_domicile"]["verse"])
cmp("T1.table_english", A["T1_domicile"]["table_english"], B["T1_domicile"]["table_english"])
cmp("T2.verse", A["T2_exaltation"]["verse"], B["T2_exaltation"]["verse"])
cmp("T2.table_english", A["T2_exaltation"]["table_english"], B["T2_exaltation"]["table_english"])
# T3 haddas: three forms x 12 signs x 5 [ruler, extent]
for f in ("verse", "table_english", "table_sanskrit"):
    for s in SIGNS:
        cmp(f"T3.{f}.{s}", A["T3_hadda"][f][s], B["T3_hadda"][f][s])
# T4 decans: three forms x 12 x 3
for f in ("verse", "table_english", "table_sanskrit"):
    for s in SIGNS:
        cmp(f"T4.{f}.{s}", A["T4_decan"][f][s], B["T4_decan"][f][s])
# T4 rules: map field names
a, b = A["T4_decan"]["rule_ST_1_30"], B["T4_decan"]["rule_ST_1_30"]
cmp("T4.rule_ST_1_30.first", a["first_decans_from"], b["first"])
cmp("T4.rule_ST_1_30.middle", a["middle_decans_from"], b["middle"])
cmp("T4.rule_ST_1_30.third", a["third_decans_from"], b["third"])
a, b = A["T4_decan"]["rule_Haribhatta"], B["T4_decan"]["rule_Haribhatta"]
cmp("T4.rule_Haribhatta.add", [a["add_first"], a["add_second"], a["add_third"]], b["add_to_current_sign_number"])
cmp("T4.rule_Haribhatta.modulus", a["reduce_by"], b["modulus"])
cmp("T4.rule_Haribhatta.count_from", a["count_from"], b["count_from"])
# T5
cmp("T5.start_sign", A["T5_ninth_part"]["start_sign"], B["T5_ninth_part"]["start_sign"])
# T6
cmp("T6.verse", A["T6_friendship_F4"]["verse"], B["T6_friendship_F4"]["verse"])
cmp("T6.table_english", A["T6_friendship_F4"]["table_english"], B["T6_friendship_F4"]["table_english"])
# T7 tables
a, b = A["T7_pancavargi"], B["T7_pancavargi"]
cmp("T7.fourfold_table_english_p203", a["fourfold_table_english_p203"], b["fourfold_table_english_p203"])
cmp("T7.fivefold_table_english_p203", a["fivefold_table_english_p203"]["rows"], b["fivefold_table_english_p203"])
cmp("T7.twofold_table_english_p203", a["twofold_table_english_p203"], b["twofold_table_english_p203"])
cmp("T7.twofold_table_sanskrit_p202", a["twofold_table_sanskrit_p202"], b["twofold_table_sanskrit_p202"])
cmp("T7.dignities_Samarasimha[0:3,4]", [a["dignities_Samarasimha"][i] for i in (0, 1, 2, 4)],
    [b["dignities_Samarasimha"][i] for i in (0, 1, 2, 4)])
g = a["full_values_Grahajnabharana"]
cmp("T7.full_values_Grahajnabharana", [g["domicile"], g["exaltation"], g["hadda"], g["decan"], g["ninth_part"], g["total"], g["divisor"]],
    [b["full_values_Grahajnabharana"][k] for k in ("Domicile", "Exaltation", "Hadda", "Decan", "Ninth-part", "total", "divisor")])
t = a["twofold_verse_Tajikasara_74_75"]
cmp("T7.twofold_verse_Tajikasara_74_75.Domicile", t["domicile"], b["twofold_verse_Tajikasara_74_75"]["Domicile"])
cmp("T7.twofold_verse_Tajikasara_74_75.Hadda[0:2]", t["hadda_thirtieth_part"][:2], b["twofold_verse_Tajikasara_74_75"]["Hadda"][:2])
cmp("T7.twofold_verse_Tajikasara_74_75.Decan", t["decan_third"], b["twofold_verse_Tajikasara_74_75"]["Decan"])
cmp("T7.twofold_verse_Tajikasara_74_75.Ninth[0:2]", t["ninth_part"][:2], b["twofold_verse_Tajikasara_74_75"]["Ninth-part"][:2])
cmp("T7.twofold_verse_Paddhatibhusana_30.Domicile", a["twofold_verse_Paddhatibhusana_30"]["domicile"],
    b["twofold_verse_Paddhatibhusana_30"]["Domicile"])
cmp("T7.divisor_Paddhatibhusana_31", "4", b["divisor_Paddhatibhusana_31"])  # Claude: "one fourth of the sum"
# T8
for f in ("table_english", "table_sanskrit"):
    cmp(f"T8.{f}", A["T8_triplicity_T1"][f], B["T8_triplicity_T1"][f])
cmp("T8.verse_Manittha", A["T8_triplicity_T1"]["verse_Manittha"], B["T8_triplicity_T1"]["verse_Manittha"])
a, b = A["T8_triplicity_T1"]["verse_Tejahsimha"], B["T8_triplicity_T1"]["verse_Tejahsimha"]
cmp("T8.verse_Tejahsimha.day", a["from_Aries_day"], b["Aries_through_Cancer"]["day"])
cmp("T8.verse_Tejahsimha.night", a["from_Aries_night"], b["Aries_through_Cancer"]["night"])
cmp("T8.verse_Tejahsimha.constant", a["from_Sagittarius_constant"], b["Sagittarius_through_Pisces"]["constant"])

agree = sum(1 for c in cells if c[3])
diff = [c for c in cells if not c[3]]
print(f"structured cells compared: {len(cells)}; agree {agree}; differ {len(diff)}")
for p, x, y, _ in diff:
    print(f"  DIFF {p}: claude={x!r} ceo={y!r}")
CELLS = cells
json.dump({"compared": len(cells), "agree": agree, "differ": [{"path": p, "claude": x, "ceo": y} for p, x, y, _ in diff]},
          open(sys.argv[3], "w", encoding="utf-8"), indent=1, ensure_ascii=False)
