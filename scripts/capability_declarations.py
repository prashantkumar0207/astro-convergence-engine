"""Capability enumeration and per-gate coverage declarations (ADR-0101 s2-s3, ADR-0107).

`certification_support.emit()` applies this table, so every certifier writes its
own `capabilities`, `scope_not_gated` and per-gate `exercises` from the run that
produced the artifact. The two-segment capability slug, the callable-path members
and the member-level dispositions are the owner's selections (2-B, 3-C). ADR-0108 s3,
ratified, specifies the rest of the shape.

These are declarations, not observations (ADR-0101 s3). `scripts/check_scope_coverage.py`
checks them against the source by a separate static method, and a declaration
it cannot support fails the gate.

Member dispositions:
  GATED                    at least one gate in this artifact exercises the member.
  SCOPE_NOT_GATED          named in `scope_not_gated` with a reason. Not coverage.
  OPEN_SCOPE_OVERCLAIM     an ADR-0099 s4 overclaim, open and tracked in the backlog.
                           Not coverage, and no DP-040 option is selected by it.
  INHERITED_NEUTRALITY_PROVEN
                           ADR-0099 s5: a delegator whose neutrality a committed test
                           proves. Must name that test (ADR-0152 D6: transits.returns).
"""

from __future__ import annotations

GATED = "GATED"
SCOPE_NOT_GATED = "SCOPE_NOT_GATED"
OPEN_SCOPE_OVERCLAIM = "OPEN_SCOPE_OVERCLAIM"
INHERITED = "INHERITED_NEUTRALITY_PROVEN"

CAPABILITY_SCHEMA = "ace-capability-enumeration-v1"

CLASSIFY = "engine.astrology.varga_classifier.classify"
DIVISIONAL = "engine.astrology.divisional_chart.divisional_chart"
BUILDER = "engine.astrology.varga_chart_builder.build_varga_chart"
RULE_HASH = "engine.astrology.varga_rules.rule_content_sha256"
CALCULATE = "engine.calculations.calculations.calculate"

_NO_PRODUCTION_REACH = ("the validator recomputes from its own embedded reference and calls no "
                        "production code, so it exercises no production callable")


def _fn(path, *gates):
    return {"callable": path, "kind": "callable", "disposition": GATED, "exercised_by": list(gates)}


def _data(path, *gates):
    return {"callable": path, "kind": "data", "disposition": GATED, "exercised_by": list(gates)}


def _ungated(path, reason):
    return {"callable": path, "kind": "callable", "disposition": SCOPE_NOT_GATED, "exercised_by": [],
            "reason": reason}


def _overclaim(path, entry):
    return {"callable": path, "kind": "callable", "disposition": OPEN_SCOPE_OVERCLAIM, "exercised_by": [],
            "backlog_entry": entry}


def _inherited(path, delegate, neutrality_test):
    """ADR-0099 s5: a delegator whose neutrality a committed test proves (S9 checks the test exists)."""

    return {"callable": path, "kind": "callable", "disposition": INHERITED, "exercised_by": [],
            "delegate": delegate, "neutrality_test": neutrality_test}


def _cap(capability_id, *members):
    return {"id": capability_id, "members": list(members)}


def _varga_five(number, rule):
    """D2, D3, D7, D12 and D30: five gates, each with a validator that reaches production."""

    return {
        "capabilities": [_cap(
            f"vargas.d{number}",
            _data(rule, "A_table_integrity", "B_dense_sweep", "C_oracle", "D_non_invasiveness"),
            _fn(CLASSIFY, "B_dense_sweep", "C_oracle", "E_independent_validator"),
            _fn(f"engine.astrology.varga_d{number}.ensure_registered", "D_non_invasiveness"),
            _fn(DIVISIONAL, "D_non_invasiveness"),
        )],
    }


def _varga_nine_registered(number, rule, last_gate="I_static_reference_regression", composed=True):
    """D20, D24, D40 and D45: production-registered, with the post-ADR-0083 battery."""

    rule_gates = ["A_table_integrity", "B_dense_sweep", "C_oracle", "D_non_invasiveness", "F_boundary_cases",
                  "G_protected_holdout", "H_negative_controls"]
    classify_gates = ["B_dense_sweep", "C_oracle", "F_boundary_cases", "G_protected_holdout", "H_negative_controls"]
    empty = {}
    if last_gate == "I_static_reference_regression":
        rule_gates.append(last_gate)
        classify_gates.append(last_gate)
        empty["E_independent_validator"] = _NO_PRODUCTION_REACH
    members = [
        _data(rule, *rule_gates),
        _fn(CLASSIFY, *classify_gates),
        _fn(RULE_HASH, "A_table_integrity", "D_non_invasiveness", "H_negative_controls"),
        _fn(f"engine.astrology.varga_d{number}.ensure_registered", "D_non_invasiveness"),
    ]
    if composed:
        members.append(_fn(DIVISIONAL, "D_non_invasiveness"))
    declaration = {"capabilities": [_cap(f"vargas.d{number}", *members)]}
    if empty:
        declaration["empty_exercises"] = empty
    return declaration


def _varga_nine_standalone(number):
    """D4 and D16: certified, deliberately unregistered, rule embedded in the certifier."""

    return {
        "capabilities": [_cap(
            f"vargas.d{number}",
            _fn(CLASSIFY, "B_dense_sweep", "C_oracle", "F_boundary_cases", "G_protected_holdout",
                "H_negative_controls", "I_static_reference_regression"),
            _fn(RULE_HASH, "A_table_integrity", "D_isolation", "H_negative_controls"),
        )],
        "empty_exercises": {"E_independent_validator": _NO_PRODUCTION_REACH},
    }


_D45 = _varga_nine_registered(45, "engine.astrology.varga_d45.D45_PARASHARA", last_gate="I_composition_verification")
for _member in _D45["capabilities"][0]["members"]:
    if _member["callable"] == RULE_HASH:
        _member["exercised_by"].remove("A_table_integrity")  # D45's Gate A checks the table cell by cell.
    if _member["callable"] == CLASSIFY:
        _member["exercised_by"] += ["E_independent_validator", "I_composition_verification"]
    if _member["callable"] == DIVISIONAL:
        _member["exercised_by"] += ["E_independent_validator", "I_composition_verification"]
_D45["capabilities"][0]["members"].append(_fn(BUILDER, "E_independent_validator", "I_composition_verification"))

_SIGNIFICATORS = "engine.kp.significators"
_YOGA = "engine.parashari.mahapurusha_yoga"
_HOUSE_LORD = "engine.parashari.house_lord"
_PANCHANGA = "engine.astrology.panchanga"
_TRANSITIONS = "engine.astrology.panchanga_transitions"
_RISE_SET = "engine.astronomy.rise_set"
_SOLAR_RETURN = "engine.transits.solar_return"
_VARSHA = "engine.varshaphal.record"
_TAJIKA = "engine.varshaphal.tajika_dignity"
_TAJIKA_ASPECT = "engine.varshaphal.tajika_aspect"
_VARSHESH = "engine.varshaphal.varshesh"
_MUDDA = "engine.varshaphal.mudda_dasha"
_SAHAM = "engine.varshaphal.saham"
_EVENTS = "engine.transits.events"
_NAVAMSA = "engine.astrology.navamsa_chart"
_DASHAMSA = "engine.astrology.dashamsa_chart"
_DASHA = "engine.dasha.vimshottari"
_CONVENTIONS = "engine.astrology.sign_conventions"
_REPOSITORY = "engine.knowledge.repository.KnowledgeRepository"
_STORE = "engine.evidence.store.EntityStore"
_EVENT_STORE = "engine.evidence.event_store.EventStore"
_LEDGER = "engine.evidence.ledger.HistoricalLedger"
_EVIDENCE_STORE = "engine.evidence.evidence_store.EvidenceStore"

_DASHA_GATES = ("oracle_pratyantar_rows_compared", "oracle_lord_mismatches", "oracle_max_start_delta_days",
                "independent_validator", "cases", "near_boundary_coverage", "boundary_proximity_indicator")
_DASHA_WRAPPER_REASON = ("a public wrapper over the gated vimshottari_from_moon. No certification gate calls it. "
                         "Test coverage is not gate coverage, and no inherited certification is claimed")

ARTIFACT_DECLARATIONS = {
    "current_engine_certification.json": {
        "capabilities": [
            _cap("kernel.sidereal_longitudes", _fn(CALCULATE, "A_holdout_comparison")),
            _cap("kernel.ascendant_and_cusps", _fn(CALCULATE, "A_holdout_comparison")),
            _cap("kernel.ayanamsa_profiles", _fn(CALCULATE, "B_ayanamsa_profile_check")),
            _cap("vargas.d9", _fn(f"{_NAVAMSA}.navamsa_sign", "C_d9_independent_validator"),
                 _fn(f"{_NAVAMSA}.navamsa_longitude", "C_d9_independent_validator")),
            _cap("vargas.d10", _fn(f"{_DASHAMSA}.dashamsa_sign", "D_d10_independent_validator"),
                 _fn(f"{_DASHAMSA}.dashamsa_longitude", "D_d10_independent_validator")),
        ],
    },
    "KP_CHAIN_V1_certification.json": {
        "capabilities": [
            _cap("kp.lordship_chain",
                 _fn("engine.kp.chain.kp_chain", "A_legacy_oracle_equivalence", "C_fixture_structural_200",
                     "D_independent_validator"),
                 _fn("engine.kp.intervals.all_boundaries", "A_legacy_oracle_equivalence")),
            _cap("kp.fact_chart", _fn("engine.kp.chart.kp_chart", "B_holdout_chart_equivalence")),
        ],
    },
    "KP_SIGNIFICATOR_V1_certification.json": {
        "capabilities": [_cap(
            "kp.marriage_judgment",
            _fn(f"{_SIGNIFICATORS}.judge_marriage", "D_non_invasiveness", "F_retrograde_cases", "G_node_aspect_cases",
                "I_protected_holdout"),
            _fn(f"{_SIGNIFICATORS}.signification_set", "D_non_invasiveness", "G_node_aspect_cases",
                "J_negative_controls"),
            _fn(f"{_SIGNIFICATORS}.node_substitute", "D_non_invasiveness", "G_node_aspect_cases",
                "J_negative_controls"),
            _fn(f"{_SIGNIFICATORS}.is_aspecting", "D_non_invasiveness", "G_node_aspect_cases", "J_negative_controls"),
            _fn(f"{_SIGNIFICATORS}.is_conjunct", "D_non_invasiveness", "G_node_aspect_cases", "J_negative_controls"),
            _fn(f"{_SIGNIFICATORS}.aspected_signs", "D_non_invasiveness", "G_node_aspect_cases"),
            _fn(f"{_SIGNIFICATORS}.house_of_placidus", "D_non_invasiveness", "H_strength_order_cases",
                "J_negative_controls"),
            _fn(f"{_SIGNIFICATORS}.sign_of", "D_non_invasiveness", "E_boundary_cases", "G_node_aspect_cases",
                "H_strength_order_cases", "J_negative_controls"),
            _fn(f"{_SIGNIFICATORS}.full_name", "F_retrograde_cases", "G_node_aspect_cases", "H_strength_order_cases",
                "J_negative_controls"),
            _fn(f"{_SIGNIFICATORS}.rule_content_sha256", "A_table_integrity", "D_non_invasiveness",
                "J_negative_controls"),
            _fn("engine.kp.chain.kp_chain", "B_dense_sweep", "C_independent_validator", "D_non_invasiveness",
                "E_boundary_cases", "F_retrograde_cases", "G_node_aspect_cases", "H_strength_order_cases",
                "J_negative_controls"),
            _fn("engine.kp.chart.kp_chart", "C_independent_validator", "I_protected_holdout"),
            _data(f"{_SIGNIFICATORS}.PROMISE_HOUSES", "A_table_integrity", "J_negative_controls"),
            _data(f"{_SIGNIFICATORS}.DENY_HOUSES", "A_table_integrity", "J_negative_controls"),
            _data(f"{_SIGNIFICATORS}.SPECIAL_ASPECTS", "A_table_integrity", "G_node_aspect_cases"),
        )],
    },
    "PANCHANGA_V1_certification.json": {
        "capabilities": [
            _cap("panchanga.tithi", _fn(f"{_PANCHANGA}.tithi_index", "A_convention_integrity", "B_dense_sweep",
                                        "C_boundary_and_vara_edge_cases", "E_independent_validator",
                                        "F_external_oracle")),
            _cap("panchanga.yoga", _fn(f"{_PANCHANGA}.yoga_index", "A_convention_integrity", "B_dense_sweep",
                                       "E_independent_validator", "F_external_oracle")),
            _cap("panchanga.karana",
                 _fn(f"{_PANCHANGA}.karana_index", "A_convention_integrity", "B_dense_sweep",
                     "C_boundary_and_vara_edge_cases", "E_independent_validator", "F_external_oracle"),
                 _fn("engine.astrology.panchanga_names.karana_name", "C_boundary_and_vara_edge_cases")),
            _cap("panchanga.nakshatra",
                 _fn(f"{_PANCHANGA}.nakshatra_index", "D_non_invasiveness"),
                 _fn("engine.astrology.nakshatra.nakshatra", "D_non_invasiveness")),
            _cap("panchanga.vara", _fn(f"{_PANCHANGA}.vara", "C_boundary_and_vara_edge_cases")),
            _cap("panchanga.at_instant", _fn(f"{_PANCHANGA}.panchanga", "E_independent_validator")),
        ],
    },
    "PARASHARI_DRISHTI_V1_certification.json": {
        "capabilities": [_cap(
            "drishti.graha_full",
            _data("engine.parashari.drishti.DRISHTI_OFFSETS", "A_table_integrity", "B_combinatorial_12x12"),
            _fn("engine.parashari.drishti.aspected_signs", "B_combinatorial_12x12", "D_independent_validator"),
            _fn("engine.parashari.drishti.parashari_drishti", "C_oracle"),
            _fn("engine.parashari.drishti.graha_drishti_from_snapshot", "C_oracle"),
        )],
    },
    "PARASHARI_YOGA_V1_certification.json": {
        "capabilities": [_cap(
            "yogas.panch_mahapurusha",
            _fn(f"{_YOGA}.mahapurusha_yoga", "C_independent_validator", "D_non_invasiveness",
                "G_retrograde_disclosure", "H_static_reference_regression", "J_composition_verification"),
            _fn(f"{_YOGA}.graha_mahapurusha_from_snapshot", "C_independent_validator", "D_non_invasiveness",
                "J_composition_verification"),
            _fn(f"{_YOGA}.yoga_present", "D_non_invasiveness", "F_multi_yoga_cases", "G_retrograde_disclosure"),
            _fn(f"{_YOGA}._yoga_predicate_from_sign_and_house", "B_logical_enumeration", "C_independent_validator",
                "D_non_invasiveness", "I_negative_controls"),
            _fn("engine.astrology.house.whole_sign_house", "B2_longitude_plumbing", "C_independent_validator",
                "D_non_invasiveness", "E_boundary_cases", "J_composition_verification"),
            _fn("engine.astrology.signs.zodiac_sign", "B2_longitude_plumbing", "C_independent_validator",
                "D_non_invasiveness", "E_boundary_cases", "J_composition_verification"),
            _fn("engine.astrology.dignity.is_exalted", "A_table_integrity", "D_non_invasiveness"),
            _fn("engine.astrology.dignity.is_own_sign", "A_table_integrity", "D_non_invasiveness"),
            _fn(f"{_YOGA}.rule_content_sha256", "D_non_invasiveness", "I_negative_controls"),
            _data(f"{_YOGA}.YOGA_GRAHAS", "A_table_integrity", "B_logical_enumeration", "D_non_invasiveness",
                  "F_multi_yoga_cases", "G_retrograde_disclosure", "I_negative_controls"),
            _data(f"{_YOGA}.KENDRA_HOUSES", "A_table_integrity", "B_logical_enumeration", "D_non_invasiveness",
                  "I_negative_controls"),
        )],
    },
    # ADR-0133 D5 (PROPOSED): certified support for INTERPRETATION's condition evaluation, not a production input.
    "PARASHARI_HOUSE_LORD_V1_certification.json": {
        "capabilities": [_cap(
            "parashari.house_lords",
            _fn(f"{_HOUSE_LORD}.house_lords", "C_oracle", "G_static_reference_regression"),
            _fn(f"{_HOUSE_LORD}.house_lords_from_snapshot", "B2_placement_composition", "C_oracle",
                "D_independent_validator", "F_boundary_cases", "G_static_reference_regression",
                "I_composition_verification", "J_profile_refusal"),
            _fn(f"{_HOUSE_LORD}.house_sign", "B_logical_enumeration", "B2_placement_composition"),
            _fn(f"{_HOUSE_LORD}.house_lord", "B_logical_enumeration", "B2_placement_composition"),
            _fn(f"{_HOUSE_LORD}.HouseLordChart.placement", "B2_placement_composition", "C_oracle",
                "G_static_reference_regression", "I_composition_verification"),
            _fn(f"{_HOUSE_LORD}.HouseLordChart.lordship", "G_static_reference_regression"),
            _fn(f"{_HOUSE_LORD}.rule_content_sha256", "A_table_integrity", "E_non_invasiveness"),
            _data(f"{_HOUSE_LORD}.PLACED_GRAHAS", "B2_placement_composition", "G_static_reference_regression"),
            _data(f"{_HOUSE_LORD}.HOUSES", "B_logical_enumeration", "B2_placement_composition"),
            _fn("engine.astrology.sign_lord.sign_lord", "A_table_integrity", "C_oracle", "E_non_invasiveness"),
            _data("engine.astrology.sign_lord.SIGN_LORDS", "A_table_integrity"),
            _fn("engine.astrology.house.whole_sign_house", "B2_placement_composition", "E_non_invasiveness",
                "F_boundary_cases"),
            _fn("engine.astrology.signs.zodiac_sign", "B2_placement_composition", "E_non_invasiveness",
                "F_boundary_cases"),
        )],
        "empty_exercises": {
            "H_negative_controls": "compares planted corrupted copies with the real production output; the production "
                                   "module itself is corrupted only by gate I's monkeypatch self-check",
        },
    },
    "RISE_SET_V1_certification.json": {
        "capabilities": [
            _cap("rise_set.sunrise", _fn(f"{_RISE_SET}.sunrise", "A_convention_integrity", "B_dense_sweep",
                                         "C_independent_reference", "D_non_invasiveness",
                                         "E_independent_validator")),
            _cap("rise_set.sunset", _fn(f"{_RISE_SET}.sunset", "B_dense_sweep", "C_independent_reference",
                                        "E_independent_validator")),
            _cap("rise_set.horizon_dip", _fn(f"{_RISE_SET}.horizon_dip_degrees", "B_dense_sweep",
                                             "C_independent_reference")),
        ],
    },
    "SIGN_CONVENTION_V1_certification.json": {
        "capabilities": [
            _cap("conventions.sign_type",
                 _fn("engine.astrology.sign.Sign.from_one_based", "B_sign_type", "D_cross_layer_agreement"),
                 _fn("engine.astrology.sign.Sign.from_zero_based", "B_sign_type", "D_cross_layer_agreement"),
                 _fn("engine.astrology.sign.Sign.one_based", "B_sign_type", "D_cross_layer_agreement"),
                 _fn("engine.astrology.sign.Sign.name", "B_sign_type"),
                 _data("engine.astrology.sign.SIGN_COUNT", "B_sign_type")),
            _cap("conventions.declarations",
                 _fn(f"{_CONVENTIONS}.declared", "C_declaration_coverage"),
                 _fn(f"{_CONVENTIONS}.is_index", "C_declaration_coverage"),
                 _data(f"{_CONVENTIONS}.SIGN_FIELD_CONVENTIONS", "C_declaration_coverage"),
                 _data(f"{_CONVENTIONS}.SIGN_FUNCTION_CONVENTIONS", "D_cross_layer_agreement")),
            _cap("conventions.cross_layer",
                 _fn("engine.astrology.signs.zodiac_sign", "D_cross_layer_agreement"),
                 _fn(f"{_NAVAMSA}.navamsa_sign", "A_non_invasiveness", "D_cross_layer_agreement"),
                 _fn(f"{_DASHAMSA}.dashamsa_sign", "A_non_invasiveness", "D_cross_layer_agreement"),
                 _fn(CLASSIFY, "A_non_invasiveness", "D_cross_layer_agreement"),
                 _fn("engine.kp.chain.kp_chain", "D_cross_layer_agreement"),
                 _fn("engine.parashari.drishti.aspected_signs", "D_cross_layer_agreement")),
            _cap("conventions.chart_fields",
                 _fn(f"{_NAVAMSA}.navamsa_chart", "C_declaration_coverage"),
                 _fn(f"{_DASHAMSA}.dashamsa_chart", "C_declaration_coverage"),
                 _fn("engine.astrology.chart_factory.build_master_chart", "C_declaration_coverage"),
                 _fn("engine.kp.chart.kp_chart", "C_declaration_coverage"),
                 _fn("engine.parashari.drishti.parashari_drishti", "C_declaration_coverage")),
            _cap("vargas.d1",
                 _fn(DIVISIONAL, "C_declaration_coverage"),
                 _fn("engine.astrology.chart_builder.build_chart", "C_declaration_coverage")),
        ],
    },
    "TRANSIT_V1_certification.json": {
        "capabilities": [
            _cap("transits.crossing", _fn("engine.transits.crossing.find_crossings", "A_residual_battery",
                                          "D_independent_validator", "E_declared_division",
                                          "F_entered_division")),
            _cap("transits.sign_ingress", _fn(f"{_EVENTS}.sign_ingresses", "A_residual_battery", "C_oracle_anchors",
                                              "D_independent_validator", "E_declared_division",
                                              "F_entered_division")),
            _cap("transits.nakshatra_ingress", _fn(f"{_EVENTS}.nakshatra_ingresses", "A_residual_battery",
                                                   "D_independent_validator", "E_declared_division",
                                                   "F_entered_division")),
            # ADR-0152 D6: DP-040 1-B (inherited through the committed neutrality test), 2-A and 3-A (gated).
            _cap("transits.returns", _inherited(
                f"{_EVENTS}.returns", "engine.transits.crossing.find_crossings",
                "engine/tests/test_transit_scope_dispositions.py::test_returns_is_neutral_over_find_crossings")),
            _cap("transits.natal_conjunctions", _fn(f"{_EVENTS}.natal_conjunctions", "G_natal_conjunctions")),
            _cap("transits.natal_view", _fn("engine.transits.view.transit_view", "H_natal_view")),
        ],
    },
    # ADR-0148 s8: certified support, not a production input. It is not the legacy returns() (inherited, ADR-0152 D6).
    "SOLAR_RETURN_V1_certification.json": {
        "capabilities": [_cap(
            "solar_return.sidereal",
            _fn(f"{_SOLAR_RETURN}.solar_return", "A_convention_and_parent", "B_event", "C_iae_2027", "D_meeus_vsop87",
                "E_independent_finder", "F_boundaries", "G_containment_and_uniqueness", "H_uncertainty",
                "I_refusals_and_controls", "J_non_invasiveness"),
            _fn(f"{_SOLAR_RETURN}.natal_parent", "A_convention_and_parent", "I_refusals_and_controls"),
            _data(f"{_SOLAR_RETURN}.ORIGIN_CERTAINTIES", "A_convention_and_parent", "H_uncertainty"),
            _data(f"{_SOLAR_RETURN}.SIDEREAL_YEAR_DAYS", "C_iae_2027", "F_boundaries", "G_containment_and_uniqueness"),
            _data(f"{_SOLAR_RETURN}.WINDOW_HALF_DAYS", "F_boundaries", "G_containment_and_uniqueness"),
            _data(f"{_SOLAR_RETURN}.DOMAIN_START_JD", "F_boundaries"),
            _data(f"{_SOLAR_RETURN}.DOMAIN_END_JD", "F_boundaries"),
        )],
    },
    # ADR-0150 s8: certified support, not a production input. No annual evidence is admitted (D17 deferred).
    "VARSHA_RECORD_V1_certification.json": {
        "capabilities": [_cap(
            "varshaphal.annual_base_record",
            _fn(f"{_VARSHA}.bind", "R1_parent_binding", "R6_immutability", "R7_path_reduction"),
            _fn(f"{_VARSHA}.issue", "R1_parent_binding", "R2_varsha_lagna", "R3_muntha", "R4_day_night", "R5_stability",
                "R6_immutability", "R7_path_reduction"),
            _fn(f"{_VARSHA}.membership", "R5_stability"),
            _fn(f"{_VARSHA}.lineage", "R1_parent_binding", "R6_immutability", "R7_path_reduction"),
            _fn(f"{_VARSHA}.superseded", "R6_immutability"),
            _fn("engine.varshaphal.store.VarshaphalStore.close", "R7_path_reduction"),
            _data(f"{_VARSHA}.VARSHAPHAL_TAJIKA", "R1_parent_binding", "R8_non_invasiveness"),
            _data(f"{_VARSHA}.PRECISION_HALF_WIDTH", "R1_parent_binding"),
            _data(f"{_VARSHA}.RATE_BOUNDS", "R5_stability"),
            _data(f"{_VARSHA}.LATITUDE_LIMIT", "R1_parent_binding"),
        )],
    },
    # ADR-0151 s10, s12: certified support pending the CEO's checkpoint and the owner's ratification; not a production input.
    "TAJIKA_DIGNITY_V1_certification.json": {
        "capabilities": [_cap(
            "varshaphal.tajika_dignity",
            _fn(f"{_TAJIKA}.relation", "G1_witness_and_tables", "G3_known_answers_and_bounds"),
            _fn(f"{_TAJIKA}.dignity", "G2_isolation", "G3_known_answers_and_bounds", "G4_protected_holdout"),
            _fn(f"{_TAJIKA}.interval_dignity", "G3_known_answers_and_bounds", "G4_protected_holdout"),
            _fn(f"{_TAJIKA}.supremum", "G3_known_answers_and_bounds"),
            _fn(f"{_TAJIKA}.triplicity_ruler", "G4_protected_holdout"),
            _fn(f"{_TAJIKA}.issue_component", "G5_component_and_stability"),
            _fn(f"{_TAJIKA}.component_payload", "G5_component_and_stability"),
            *(_data(f"{_TAJIKA}.{name}", "G1_witness_and_tables") for name in (
                "DOMICILE", "EXALTATION", "HADDA", "DECANS", "NINTH_PART_START", "F4_GROUPS", "TWOFOLD", "DIVISOR",
                "EXALTATION_DIVISOR", "TRIPLICITY_T1")),
            # ADR-0151 s12.2: the D9 provenance every friendship-dependent output carries.
            _data(f"{_TAJIKA}.SOURCE_SELECTION", "G5_component_and_stability"),
        )],
        "empty_exercises": {
            "G6_negative_controls": "runs the other gates' checks against substituted copies of the module, so no "
                                    "production callable is the thing under test",
            "G7_non_invasiveness_and_mutation": "checks pinned blobs and the committed mutation audit; it calls no "
                                                "production callable",
        },
    },
    # ADR-0155 s5: certified support pending the CEO's checkpoint and the owner's ratification; not a production input.
    "TAJIKA_ASPECT_V1_certification.json": {
        "capabilities": [_cap(
            "varshaphal.tajika_aspect",
            _fn(f"{_TAJIKA_ASPECT}.place", "A1_numeric_method", "A2_known_answers"),
            _fn(f"{_TAJIKA_ASPECT}.aspect_value", "A1_numeric_method", "A2_known_answers"),
            _fn(f"{_TAJIKA_ASPECT}.value_interval", "A1_numeric_method"),
            _fn(f"{_TAJIKA_ASPECT}.o1_class", "A1_numeric_method", "A3_orb_membership"),
            _fn(f"{_TAJIKA_ASPECT}.configuration", "A2_known_answers", "A3_orb_membership", "A4_retrograde_and_station"),
            _fn(f"{_TAJIKA_ASPECT}.issue_component", "A3_orb_membership", "A6_component_and_stability"),
            _fn(f"{_TAJIKA_ASPECT}.component_payload", "A6_component_and_stability"),
            *(_data(f"{_TAJIKA_ASPECT}.{name}", "A0_witness_and_transcription") for name in (
                "ASPECT_PLACES", "PLACE_KIND", "PLACE_VALUE", "N3_RULES", "ORBS", "PERFECTED_LIMIT", "ISARAPHA_LIMIT",
                "STATION_SPEED", "RELATIVE_SPEED", "ACCELERATION_BOUNDS", "SPEED_DEPARTURE_BOUNDS")),
        )],
        "empty_exercises": {
            "A5_isolation": "reads the module's imports by syntax tree and its public API and dataclasses by inspection; "
                            "no production callable's output is under test",
            "A7_negative_controls": "runs the other gates' checks against substituted copies of the module, so no "
                                    "production callable is the thing under test",
            "A8_non_invasiveness_and_mutation": "checks pinned blobs and the committed mutation audit; it calls no "
                                                "production callable",
        },
    },
    # ADR-0156 s5: certified support pending the CEO's checkpoint and the owner's ratification; not a production input.
    "VARSHESH_V1_certification.json": {
        "capabilities": [_cap(
            "varshaphal.varshesh",
            _fn(f"{_VARSHESH}.candidates", "V2_candidate_multiplicity"),
            _fn(f"{_VARSHESH}.choose", "V1_chain", "V3_no_aspect_and_all_weak"),
            _fn(f"{_VARSHESH}.possible_values", "V1_chain", "V3_no_aspect_and_all_weak"),
            _fn(f"{_VARSHESH}.issue_component", "V6_component_lineage_and_stability"),
            _fn(f"{_VARSHESH}.component_payload", "V6_component_lineage_and_stability"),
            *(_data(f"{_VARSHESH}.{name}", "V1_chain") for name in ("ROLES", "STEPS", "NO_UNIQUE_RESULT")),
            _data(f"{_VARSHESH}.WEAK_LIMIT", "V3_no_aspect_and_all_weak"),
            *(_data(f"{_VARSHESH}.{name}", "V4_no_death") for name in ("VALUES", "OUTPUTS", "CHOICES")),
        )],
        "empty_exercises": {
            "V5_isolation": "reads the module's imports by syntax tree and its public API and dataclasses by inspection; "
                            "no production callable's output is under test",
            "V7_negative_controls": "runs the other gates' checks against substituted copies of the module, so no "
                                    "production callable is the thing under test",
            "V8_non_invasiveness_and_mutation": "checks pinned blobs and the committed mutation audit; it calls no "
                                                "production callable",
        },
    },
    # ADR-0158 s5: certified support pending the CEO's checkpoint and the owner's ratification; not a production input.
    "MUDDA_DASHA_V1_certification.json": {
        "capabilities": [_cap(
            "varshaphal.mudda_dasha",
            _fn(f"{_MUDDA}.nakshatra_lord", "M2_misra"),
            _fn(f"{_MUDDA}.year_lord", "M2_misra"),
            _fn(f"{_MUDDA}.boundary_offsets", "M1_exact_sums"),
            _fn(f"{_MUDDA}.hierarchy", "M1_exact_sums", "M3_w1_known_answers"),
            _fn(f"{_MUDDA}.locate", "M7_membership"),
            _fn(f"{_MUDDA}.issue_component", "M4_year_closes_at_next_return", "M5_seed_near_boundaries",
                "M6_hermetic_baseline", "M9_component_lineage_and_stability"),
            _fn(f"{_MUDDA}.membership", "M7_membership"),
            _fn(f"{_MUDDA}.component_payload", "M9_component_lineage_and_stability"),
            # ORDER, DAYS and MULTIPLIERS are not declared: M1 and M3 check every span against the validator's own tables,
            # never against the module's constants, so they are verified through the callables above.
            _data(f"{_MUDDA}.CHOICES", "M9_component_lineage_and_stability"),
        )],
        "empty_exercises": {
            "M8_isolation": "reads the module's imports by syntax tree and its public API and dataclasses by inspection, and "
                            "P1's R8 import rule; no production callable's output is under test",
            "M10_negative_controls": "runs the other gates' checks against substituted copies of the module and P1's R8 on "
                                     "planted trees, so no production callable is the thing under test",
            "M11_non_invasiveness_and_mutation": "checks pinned blobs, P1's R8 call site and the committed mutation audit; it "
                                                 "calls no production callable",
        },
    },
    # ADR-0159 s9: certified support pending the CEO's checkpoint and the owner's ratification; not a production input.
    "SAHAM_V1_certification.json": {
        "capabilities": [_cap(
            "varshaphal.saham",
            _fn(f"{_SAHAM}.formula", "S4_day_night_exchange", "S5_scope_rejection"),
            _fn(f"{_SAHAM}.saham_value", "S3_add_one_boundary"),
            _fn(f"{_SAHAM}.saham", "S2_known_answers", "S5_scope_rejection"),
            _fn(f"{_SAHAM}.evaluate", "S1_formulas", "S3_add_one_boundary", "S5_scope_rejection"),
            _fn(f"{_SAHAM}.enclose", "S5_scope_rejection", "S6_enclosures_and_stability"),
            _fn(f"{_SAHAM}.issue_component", "S6_enclosures_and_stability", "S7_component_and_lineage"),
            _fn(f"{_SAHAM}.component_payload", "S7_component_and_lineage"),
            *(_data(f"{_SAHAM}.{name}", "S1_formulas") for name in ("FORMULAS", "EXCEPTIONS", "NAMES", "SAHAMS")),
            _data(f"{_SAHAM}.EXCLUDED", "S1_formulas"),
            *(_data(f"{_SAHAM}.{name}", "S1_formulas", "S8_isolation") for name in ("LORDS", "FIXED_POINTS")),
            _data(f"{_SAHAM}.CHOICES", "S7_component_and_lineage"),
        )],
        "empty_exercises": {
            "S9_negative_controls": "runs the other gates' checks against substituted copies of the module and its reach check "
                                    "on planted trees, so no production callable is the thing under test",
            "S10_non_invasiveness_and_mutation": "checks pinned blobs and the committed mutation audit; it calls no production "
                                                 "callable",
        },
    },
    "TRIKALAM_V1_certification.json": {
        "capabilities": [_cap(
            "trikalam.periods",
            _fn("engine.astrology.trikalam.trikalam_period", "B_dense_sweep", "C_boundary_ulp_and_circumpolar",
                "E_independent_validator", "F_external_oracle"),
            # ADR-0152 D4: the local-day daylight pairing; trikalam no longer consumes panchanga.vara (UT-anchored).
            _fn("engine.astrology.trikalam.local_daylight", "B_dense_sweep", "C_boundary_ulp_and_circumpolar",
                "D_non_invasiveness", "E_independent_validator", "F_external_oracle"),
            _data("engine.astrology.trikalam.PYJHORA_TRIKALAM_V1", "A_convention_integrity", "B_dense_sweep",
                  "C_boundary_ulp_and_circumpolar", "E_independent_validator", "F_external_oracle"),
            _data("engine.astrology.trikalam.PERIOD_FRACTION", "A_convention_integrity", "B_dense_sweep"),
        )],
    },
    # ADR-0175 (ADR-0164 s7): GAP-1, written by scripts/register_panchanga_transition_certification.py from the verified
    # F2 run. One public call returns all three timelines, so each capability has the same members.
    "PANCHANGA_TRANSITION_V1_certification.json": {
        "capabilities": [
            _cap(f"panchanga.{kind}_transitions",
                 _fn(f"{_TRANSITIONS}.panchanga_transitions", "A", "B", "C", "D", "G", "H", "K", "holdout"),
                 _fn(f"{_TRANSITIONS}.provider_evaluator", "C"))
            for kind in ("tithi", "karana", "yoga")
        ],
        "empty_exercises": {
            "E": "judges the durations of the elements of the engine runs that Gates A, B and D judge; no capability "
                 "is claimed for it, because the S10 static reading cannot attribute it (the certifier's key E also "
                 "names the elongation function)",
            "F": "measures the provider's rates over all of C with its own sweep and calls no production callable; "
                 "Gate K compares the module's frozen rates with its output",
            "I": "kills mutants of copies of the module; it judges the gates' strength and certifies no production "
                 "callable",
            "J": "non-invasiveness: committed blobs and evidence against f920f14; it calls no production callable",
            "L": "4 of 4 CI jobs green at the exact head; it calls no production callable",
        },
    },
    "SUPPORT_PATHS_V1_certification.json": {
        "capabilities": [
            _cap("support.house_helpers",
                 _fn("engine.astrology.house.equal_house_from_ascendant", "A_equal_house_closed_form"),
                 _fn("engine.astrology.planet_mapper.map_planet", "B_map_planet_closed_form")),
            _cap("support.time_conversion",
                 _fn("engine.core.timezone_engine.to_utc", "C_to_utc_reference")),
            _cap("support.knowledge_access",
                 _fn("engine.knowledge.loader.KnowledgeLoader.load", "D_knowledge_access_fidelity"),
                 _fn(f"{_REPOSITORY}.load_json", "D_knowledge_access_fidelity"),
                 _fn(f"{_REPOSITORY}.planets", "D_knowledge_access_fidelity"),
                 _fn(f"{_REPOSITORY}.signs", "D_knowledge_access_fidelity"),
                 _fn(f"{_REPOSITORY}.houses", "D_knowledge_access_fidelity"),
                 _fn(f"{_REPOSITORY}.dignities", "D_knowledge_access_fidelity"),
                 _fn(f"{_REPOSITORY}.nakshatras", "D_knowledge_access_fidelity"),
                 _fn(f"{_REPOSITORY}.natural_relationships", "D_knowledge_access_fidelity",
                     "E_natural_relationship_oracle"),
                 _fn("engine.knowledge.registry.KnowledgeRegistry.get", "D_knowledge_access_fidelity"),
                 _fn("engine.knowledge.registry.KnowledgeRegistry.clear", "D_knowledge_access_fidelity"),
                 _fn("engine.knowledge.validator.SchemaValidator.load_json", "D_knowledge_access_fidelity")),
            _cap("support.natural_relationship",
                 _fn("engine.astrology.dignity.natural_relationship", "E_natural_relationship_oracle")),
            _cap("support.d1_delegate",
                 _fn("engine.astrology.rashi_chart.rashi_chart", "F_rashi_chart_neutrality")),
            _cap("support.entity_foundations",
                 _fn("engine.evidence.identifiers.EntityId.from_number", "H_entity_foundations"),
                 _fn("engine.evidence.identifiers.EntityId.number", "H_entity_foundations"),
                 _fn("engine.evidence.entity.AstrologicalSubject.chart", "H_entity_foundations"),
                 _fn("engine.evidence.entity.rectification_permitted", "H_entity_foundations"),
                 _fn(f"{_STORE}.persist", "H_entity_foundations", "I_entity_store_refusals"),
                 _fn(f"{_STORE}.append_revision", "H_entity_foundations", "I_entity_store_refusals"),
                 _fn(f"{_STORE}.history", "H_entity_foundations"),
                 _fn(f"{_STORE}.load", "H_entity_foundations"),
                 _fn(f"{_STORE}.entity_ids", "H_entity_foundations"),
                 _fn(f"{_STORE}.add_link", "H_entity_foundations", "I_entity_store_refusals"),
                 _fn(f"{_STORE}.links", "H_entity_foundations"),
                 _fn(f"{_STORE}.issued_count", "H_entity_foundations", "I_entity_store_refusals"),
                 _fn(f"{_STORE}.close", "H_entity_foundations", "I_entity_store_refusals"),
                 _fn("engine.evidence.store.subject_to_record", "H_entity_foundations", "I_entity_store_refusals"),
                 _fn("engine.evidence.store.subject_from_record", "H_entity_foundations", "I_entity_store_refusals")),
        ],
        "empty_exercises": {
            "G_negative_controls": "runs the other gates' comparators against planted wrong functions, so no "
                                   "production callable is the thing under test",
        },
    },
    "EVIDENCE_FOUNDATIONS_V1_certification.json": {
        # ADR-0115 s4: structural certification of the EVIDENCE foundations, not astrological calculation.
        "capabilities": [
            _cap("evidence.entity_foundations",
                 _fn("engine.evidence.identifiers.EntityId.from_number", "A_entity_model_integrity",
                     "B_entity_store_refusals"),
                 _fn("engine.evidence.identifiers.EntityId.number", "A_entity_model_integrity"),
                 _fn("engine.evidence.entity.AstrologicalSubject.chart", "A_entity_model_integrity"),
                 _fn("engine.evidence.entity.rectification_permitted", "A_entity_model_integrity"),
                 _fn(f"{_STORE}.persist", "A_entity_model_integrity", "B_entity_store_refusals"),
                 _fn(f"{_STORE}.append_revision", "A_entity_model_integrity", "B_entity_store_refusals"),
                 _fn(f"{_STORE}.history", "A_entity_model_integrity", "B_entity_store_refusals"),
                 _fn(f"{_STORE}.load", "A_entity_model_integrity"),
                 _fn(f"{_STORE}.entity_ids", "A_entity_model_integrity"),
                 _fn(f"{_STORE}.add_link", "A_entity_model_integrity", "B_entity_store_refusals"),
                 _fn(f"{_STORE}.links", "A_entity_model_integrity"),
                 _fn(f"{_STORE}.issued_count", "A_entity_model_integrity", "B_entity_store_refusals"),
                 _fn(f"{_STORE}.close", "A_entity_model_integrity", "B_entity_store_refusals"),
                 _fn("engine.evidence.store.subject_to_record", "A_entity_model_integrity", "B_entity_store_refusals"),
                 _fn("engine.evidence.store.subject_from_record", "A_entity_model_integrity",
                     "B_entity_store_refusals")),
            _cap("evidence.event_records",
                 _fn("engine.evidence.event_identifiers.EventRecordId.from_number", "C_event_model_integrity",
                     "D_event_store_refusals"),
                 _fn("engine.evidence.event_identifiers.EventRecordId.number", "C_event_model_integrity"),
                 _fn("engine.evidence.event_classes.registered", "C_event_model_integrity"),
                 _fn("engine.evidence.event_store.event_to_record", "C_event_model_integrity", "D_event_store_refusals"),
                 _fn("engine.evidence.event_store.event_from_record", "C_event_model_integrity",
                     "D_event_store_refusals"),
                 _fn("engine.evidence.event_store.confirmation_to_record", "C_event_model_integrity",
                     "D_event_store_refusals"),
                 _fn("engine.evidence.event_store.confirmation_from_record", "C_event_model_integrity",
                     "D_event_store_refusals"),
                 _fn(f"{_EVENT_STORE}.persist", "C_event_model_integrity", "D_event_store_refusals"),
                 _fn(f"{_EVENT_STORE}.append_revision", "C_event_model_integrity", "D_event_store_refusals"),
                 _fn(f"{_EVENT_STORE}.confirm", "C_event_model_integrity", "D_event_store_refusals"),
                 _fn(f"{_EVENT_STORE}.history", "C_event_model_integrity", "D_event_store_refusals"),
                 _fn(f"{_EVENT_STORE}.load", "C_event_model_integrity"),
                 _fn(f"{_EVENT_STORE}.event_ids", "C_event_model_integrity"),
                 _fn(f"{_EVENT_STORE}.confirmations", "C_event_model_integrity", "D_event_store_refusals"),
                 _fn(f"{_EVENT_STORE}.confirmation_state", "C_event_model_integrity", "D_event_store_refusals"),
                 _fn(f"{_EVENT_STORE}.validation_input_permitted", "C_event_model_integrity",
                     "D_event_store_refusals"),
                 _fn(f"{_EVENT_STORE}.issued_count", "C_event_model_integrity", "D_event_store_refusals"),
                 _fn(f"{_EVENT_STORE}.close", "C_event_model_integrity", "D_event_store_refusals")),
            _cap("evidence.event_class_seed",
                 _data("engine.evidence.event_classes.SEED", "E_event_class_registry")),
            # ADR-0116 s4: the H2 ledger, protected holdouts, protocols and access log.
            _cap("evidence.historical_ledger",
                 _fn(f"{_LEDGER}.admit", "G_ledger_integrity", "H_ledger_refusals"),
                 _fn(f"{_LEDGER}.correct", "G_ledger_integrity", "H_ledger_refusals"),
                 _fn(f"{_LEDGER}.history", "G_ledger_integrity", "H_ledger_refusals"),
                 _fn(f"{_LEDGER}.freeze_and_select", "G_ledger_integrity", "H_ledger_refusals", "I_holdout_leakage"),
                 _fn(f"{_LEDGER}.holdout", "G_ledger_integrity", "H_ledger_refusals", "I_holdout_leakage"),
                 _fn(f"{_LEDGER}.reproduces", "G_ledger_integrity", "I_holdout_leakage"),
                 _fn(f"{_LEDGER}.protected", "G_ledger_integrity", "H_ledger_refusals"),
                 _fn(f"{_LEDGER}.register_protocol", "G_ledger_integrity", "H_ledger_refusals", "I_holdout_leakage"),
                 _fn(f"{_LEDGER}.protocol", "G_ledger_integrity"),
                 _fn(f"{_LEDGER}.read", "G_ledger_integrity", "H_ledger_refusals", "I_holdout_leakage"),
                 _fn(f"{_LEDGER}.counts", "G_ledger_integrity"),
                 _fn(f"{_LEDGER}.access_log", "G_ledger_integrity", "H_ledger_refusals"),
                 _fn(f"{_LEDGER}.close", "G_ledger_integrity", "H_ledger_refusals", "I_holdout_leakage"),
                 _fn("engine.evidence.ledger.content_hash", "G_ledger_integrity"),
                 _fn("engine.evidence.ledger.ordered_selection", "G_ledger_integrity", "I_holdout_leakage"),
                 _fn("engine.evidence.ledger.entry_to_record", "G_ledger_integrity", "H_ledger_refusals"),
                 _fn("engine.evidence.ledger.entry_from_record", "G_ledger_integrity", "H_ledger_refusals"),
                 _fn("engine.evidence.ledger.holdout_to_record", "G_ledger_integrity"),
                 _fn("engine.evidence.ledger.holdout_from_record", "G_ledger_integrity"),
                 _fn("engine.evidence.ledger.protocol_to_record", "G_ledger_integrity", "H_ledger_refusals"),
                 _fn("engine.evidence.ledger.protocol_from_record", "G_ledger_integrity", "H_ledger_refusals"),
                 _fn("engine.evidence.ledger.leakage_findings", "G_ledger_integrity", "H_ledger_refusals",
                     "I_holdout_leakage")),
            # ADR-0119 s3: the H4 evidence model, its store, the EVD and RUL issuers, joins, aggregates and
            # structural relationships.
            _cap("evidence.evidence_model",
                 _fn(f"{_EVIDENCE_STORE}.register_rule", "J_evidence_integrity", "K_evidence_refusals",
                     "L_relationships_and_provenance", "N_registry_refusals"),
                 _fn(f"{_EVIDENCE_STORE}.rule_versions", "J_evidence_integrity"),
                 _fn(f"{_EVIDENCE_STORE}.rule_version", "J_evidence_integrity", "K_evidence_refusals"),
                 _fn(f"{_EVIDENCE_STORE}.persist", "S_evidence_read_integrity", "J_evidence_integrity", "K_evidence_refusals", "L_relationships_and_provenance"),
                 _fn(f"{_EVIDENCE_STORE}.load", "U_historical_rule_integrity", "S_evidence_read_integrity", "J_evidence_integrity", "K_evidence_refusals"),
                 _fn(f"{_EVIDENCE_STORE}.evidence_ids", "U_historical_rule_integrity", "S_evidence_read_integrity", "J_evidence_integrity"),
                 _fn(f"{_EVIDENCE_STORE}.recomputations", "S_evidence_read_integrity", "J_evidence_integrity"),
                 _fn(f"{_EVIDENCE_STORE}.issued_count", "J_evidence_integrity"),
                 _fn(f"{_EVIDENCE_STORE}.join", "U_historical_rule_integrity", "S_evidence_read_integrity", "J_evidence_integrity", "K_evidence_refusals"),
                 _fn(f"{_EVIDENCE_STORE}.counts", "U_historical_rule_integrity", "S_evidence_read_integrity", "J_evidence_integrity"),
                 _fn(f"{_EVIDENCE_STORE}.classify", "U_historical_rule_integrity", "T_relationship_integrity", "S_evidence_read_integrity", "L_relationships_and_provenance"),
                 _fn(f"{_EVIDENCE_STORE}.relate", "U_historical_rule_integrity", "T_relationship_integrity", "S_evidence_read_integrity", "K_evidence_refusals", "L_relationships_and_provenance"),
                 _fn(f"{_EVIDENCE_STORE}.relationship_counts", "T_relationship_integrity", "S_evidence_read_integrity", "L_relationships_and_provenance"),
                 _fn(f"{_EVIDENCE_STORE}.close", "J_evidence_integrity", "K_evidence_refusals", "L_relationships_and_provenance"),
                 _fn("engine.evidence.evidence_store.item_to_record", "J_evidence_integrity", "K_evidence_refusals"),
                 _fn("engine.evidence.evidence_store.item_from_record", "J_evidence_integrity", "K_evidence_refusals"),
                 _fn("engine.evidence.evidence_store.rule_to_record", "J_evidence_integrity", "K_evidence_refusals"),
                 _fn("engine.evidence.evidence_store.rule_from_record", "J_evidence_integrity", "K_evidence_refusals"),
                 _fn("engine.evidence.evidence.provenance_differences", "L_relationships_and_provenance"),
                 _fn(f"{_EVIDENCE_STORE}.relationships", "T_relationship_integrity", "S_evidence_read_integrity", "K_evidence_refusals", "L_relationships_and_provenance"),
                 _fn("engine.evidence.evidence_store.relationship_to_record", "K_evidence_refusals",
                     "L_relationships_and_provenance"),
                 _fn("engine.evidence.evidence_store.relationship_from_record", "K_evidence_refusals",
                     "L_relationships_and_provenance"),
                 _fn("engine.evidence.evidence_identifiers.RuleId.from_number", "N_registry_refusals"),
                 _fn("engine.evidence.evidence_identifiers.EvidenceId.from_number", "K_evidence_refusals")),
            # ADR-0120 s4 and ADR-0121: the H5 rule registry, its pinned snapshot and RUL issuance.
            _cap("evidence.rule_registry",
                 _fn("engine.evidence.rule_registry.pinned", "M_registry_integrity", "N_registry_refusals"),
                 _fn("engine.evidence.rule_registry.sourced", "X_provisional_sourced_publication"),
                 _fn("engine.evidence.rule_registry.load_registry", "V_genuine_rule_publication", "O_snapshot_fails_closed",
                     "X_provisional_sourced_publication"),
                 _fn("engine.evidence.rule_registry.read_history", "M_registry_integrity"),
                 _fn("engine.evidence.rule_registry.rule_from_record", "V_genuine_rule_publication", "M_registry_integrity", "N_registry_refusals"),
                 _fn("engine.evidence.rule_registry.content_record", "V_genuine_rule_publication", "M_registry_integrity", "N_registry_refusals"),
                 _fn("engine.evidence.rule_registry.content_hash", "M_registry_integrity"),
                 _fn("engine.evidence.rule_registry.canonical", "O_snapshot_fails_closed"),
                 _fn("engine.evidence.rule_registry.RuleRegistry.rules", "M_registry_integrity"),
                 _fn("engine.evidence.rule_registry.RuleRegistry.lookup", "V_genuine_rule_publication", "M_registry_integrity", "N_registry_refusals"),
                 _fn("engine.evidence.rule_registry.RuleRegistry.versions", "M_registry_integrity"),
                 _fn("engine.evidence.rule_registry.RuleRegistry.variants", "M_registry_integrity"),
                 _fn("engine.evidence.rule_registry.RuleRegistry.by_key", "V_genuine_rule_publication", "N_registry_refusals"),
                 _fn("engine.evidence.rule_registry.statement_digest", "V_genuine_rule_publication"),
                 _fn("engine.evidence.rule_registry.source_from_record", "V_genuine_rule_publication"),
                 _fn("engine.evidence.rule_registry.verification_from_record", "V_genuine_rule_publication"),
                 _fn("engine.evidence.rule_registry.RuleRegistry.sources", "V_genuine_rule_publication"),
                 _fn("engine.evidence.rule_registry.RuleRegistry.rule_version", "V_genuine_rule_publication", "M_registry_integrity",
                     "N_registry_refusals")),
            # ADR-0130: the explanation boundary, a fail-closed structured contract rendered from trusted data.
            _cap("evidence.explanation_boundary",
                 _fn("engine.evidence.explanation_boundary.parse", "W_explanation_boundary"),
                 _fn("engine.evidence.explanation_boundary.admit", "W_explanation_boundary"),
                 _fn("engine.evidence.explanation_boundary.render", "W_explanation_boundary"),
                 _fn("engine.evidence.explanation_boundary.render_segment", "W_explanation_boundary")),
            # ADR-0122 s4: the provenance graph, recorded at evidence-creation time.
            _cap("evidence.provenance_graph",
                 _fn("engine.evidence.provenance_graph.record_graph", "P_graph_integrity", "Q_graph_refusals",
                     "R_graph_agreement"),
                 _fn("engine.evidence.provenance_graph.reproduce", "R_graph_agreement"),
                 _fn("engine.evidence.provenance_graph.recorded_fields", "R_graph_agreement"),
                 _fn("engine.evidence.provenance_graph.unjustified_rows", "R_graph_agreement"),
                 _fn("engine.evidence.provenance_graph.node_to_row", "P_graph_integrity", "Q_graph_refusals"),
                 _fn("engine.evidence.provenance_graph.node_from_row", "P_graph_integrity", "Q_graph_refusals"),
                 _fn("engine.evidence.provenance_graph.edge_from_row", "Q_graph_refusals"),
                 _fn("engine.evidence.provenance_graph.make_node", "Q_graph_refusals", "R_graph_agreement"),
                 _fn("engine.evidence.provenance_graph.input_node", "Q_graph_refusals"),
                 _fn("engine.evidence.provenance_graph.astronomical_node", "P_graph_integrity", "Q_graph_refusals"),
                 _fn("engine.evidence.provenance_graph.chart_node", "P_graph_integrity", "Q_graph_refusals"),
                 _fn("engine.evidence.provenance_graph.parent_chart_node", "P_graph_integrity"),
                 _fn("engine.evidence.provenance_graph.timing_node", "Q_graph_refusals"),
                 _fn("engine.evidence.provenance_graph.rule_node", "Q_graph_refusals"),
                 _fn("engine.evidence.provenance_graph.evidence_node", "Q_graph_refusals", "R_graph_agreement"),
                 _fn(f"{_EVIDENCE_STORE}.graph", "Q_graph_refusals", "R_graph_agreement"),
                 _fn(f"{_EVIDENCE_STORE}.item_graph", "U_historical_rule_integrity", "S_evidence_read_integrity", "P_graph_integrity", "Q_graph_refusals", "R_graph_agreement"),
                 _fn(f"{_EVIDENCE_STORE}.incident", "Q_graph_refusals", "R_graph_agreement"),
                 _fn(f"{_EVIDENCE_STORE}.recorded_graph", "U_historical_rule_integrity", "S_evidence_read_integrity", "P_graph_integrity", "Q_graph_refusals",
                     "R_graph_agreement"),
                 _fn(f"{_EVIDENCE_STORE}.reproduce", "U_historical_rule_integrity", "S_evidence_read_integrity", "R_graph_agreement")),
            # ADR-0133 WP-I1 (PROPOSED): synthetic rule application, verification and deterministic explanation.
            _cap("interpretation.rule_application",
                 _fn("engine.interpretation.conditions.evaluate", "Y_rule_application"),
                 _fn("engine.interpretation.conditions.answer", "Y_rule_application"),
                 _fn("engine.interpretation.application.apply_rule", "Y_rule_application"),
                 _fn("engine.interpretation.application.apply_published", "Y_rule_application"),
                 _fn("engine.interpretation.application.admit", "Y_rule_application"),
                 _fn("engine.interpretation.application.require_synthetic", "Y_rule_application"),
                 _fn("engine.interpretation.application.require_school", "Y_rule_application"),
                 _fn("engine.interpretation.application.require_content", "Y_rule_application"),
                 _fn("engine.interpretation.application.canonical", "Y_rule_application"),
                 _fn("engine.interpretation.application.record_hash", "Y_rule_application"),
                 _fn("engine.interpretation.application.claims_of", "Y_rule_application"),
                 _fn("engine.interpretation.application.verify", "Y_rule_application"),
                 _fn("engine.interpretation.application.verify_application", "Y_rule_application"),
                 _fn("engine.interpretation.application.check_shape", "Y_rule_application"),
                 _fn("engine.interpretation.application.check_hash", "Y_rule_application"),
                 _fn("engine.interpretation.application.check_identity", "Y_rule_application"),
                 _fn("engine.interpretation.application.check_published", "Y_rule_application"),
                 _fn("engine.interpretation.application.check_evaluations", "Y_rule_application"),
                 _fn("engine.interpretation.application.check_coverage", "Y_rule_application"),
                 _fn("engine.interpretation.application.check_origin", "Y_rule_application"),
                 _fn("engine.interpretation.application.ChartOrigin.from_snapshot", "Y_rule_application"),
                 _fn("engine.interpretation.application.ChartOrigin.digest", "Y_rule_application"),
                 _fn("engine.interpretation.application.ChartOrigin.chart", "Y_rule_application"),
                 _fn("engine.interpretation.application.SyntheticChart.chart", "Y_rule_application"),
                 _fn("engine.interpretation.explanation.render", "Y_rule_application"),
                 _fn("engine.interpretation.explanation.render_application", "Y_rule_application")),
            # ADR-0134 WP-I2: explicitly untimed natal evidence, verified on every write and read.
            _cap("evidence.untimed_natal",
                 _fn("engine.projection.natal.birth_data", "Z_untimed_natal_evidence"),
                 _fn("engine.projection.natal.kernel_chart", "Z_untimed_natal_evidence"),
                 _fn("engine.projection.natal.fact_text", "Z_untimed_natal_evidence"),
                 _fn("engine.projection.natal.natal_context", "Z_untimed_natal_evidence"),
                 _fn("engine.projection.natal.expected_item", "Z_untimed_natal_evidence"),
                 _fn("engine.projection.natal.verify_natal_item", "Z_untimed_natal_evidence"),
                 _fn("engine.projection.natal.natal_store", "Z_untimed_natal_evidence"),
                 _fn("engine.projection.natal.entity_chart", "Z_untimed_natal_evidence"),
                 _fn("engine.projection.natal.require_fired", "Z_untimed_natal_evidence"),
                 _fn("engine.projection.natal.require_entity_chart", "Z_untimed_natal_evidence"),
                 _fn("engine.projection.natal.project", "Z_untimed_natal_evidence"),
                 _fn("engine.evidence.evidence_store.untimed_timing_from", "Z_untimed_natal_evidence"),
                 _fn("engine.evidence.evidence_store.untimed_conflict", "Z_untimed_natal_evidence"),
                 _fn("engine.evidence.evidence_store.withholds_independence", "Z_untimed_natal_evidence"),
                 _fn("engine.evidence.evidence_store.EvidenceStore._require_untimed", "Z_untimed_natal_evidence"),
                 _fn("engine.evidence.evidence_store.EvidenceStore._candidate", "Z_untimed_natal_evidence"),
                 _fn("engine.evidence.provenance_graph.untimed_node", "Z_untimed_natal_evidence"),
                 _fn("engine.evidence.provenance_graph.untimed_timing", "Z_untimed_natal_evidence"),
                 _fn("engine.evidence.evidence.require_projection_timing", "Z_untimed_natal_evidence"),
                 _fn("engine.evidence.evidence_store.require_governed_verifier", "Z_untimed_natal_evidence"),
                 _fn("engine.projection.natal.require_expected", "Z_untimed_natal_evidence")),
            # ADR-0135 WP-I3: ADR-0133 D2 activated; the twelve provisional source records on synthetic charts only.
            _cap("interpretation.sourced_application",
                 _fn("engine.interpretation.application.apply_sourced", "AA_sourced_rule_application"),
                 _fn("engine.interpretation.application.apply_sourced_from", "AA_sourced_rule_application"),
                 _fn("engine.interpretation.application.admit_sourced", "AA_sourced_rule_application"),
                 _fn("engine.interpretation.application.require_activated_snapshot", "AA_sourced_rule_application"),
                 _fn("engine.interpretation.application.require_activated_record", "AA_sourced_rule_application"),
                 _fn("engine.interpretation.application.require_complete_activation", "AA_sourced_rule_application"),
                 _fn("engine.interpretation.application.is_sourced", "AA_sourced_rule_application"),
                 _fn("engine.interpretation.explanation.render", "AA_sourced_rule_application"),
                 _fn("engine.interpretation.explanation.render_application", "AA_sourced_rule_application")),
            # ADR-0139 WP-K1 stage S1: KP as the second analytical system, on two synthetic KP fixtures, isolated.
            _cap("interpretation.kp_second_system",
                 _fn("engine.kp_interpretation.conditions.evaluate", "AD_kp_second_system"),
                 _fn("engine.kp_interpretation.conditions.require_kp_chart", "AD_kp_second_system"),
                 _fn("engine.kp_interpretation.conditions.require_certified_condition", "AD_kp_second_system"),
                 _fn("engine.kp_interpretation.application.KpOrigin.birth_data", "AD_kp_second_system"),
                 _fn("engine.kp_interpretation.application.KpOrigin.digest", "AD_kp_second_system"),
                 _fn("engine.kp_interpretation.application.KpSyntheticChart.chart", "AD_kp_second_system"),
                 _fn("engine.kp_interpretation.application.require_fixture_publication", "AD_kp_second_system"),
                 _fn("engine.kp_interpretation.application.require_published_fixture", "AD_kp_second_system"),
                 _fn("engine.kp_interpretation.application.require_complete_fixture", "AD_kp_second_system"),
                 _fn("engine.kp_interpretation.application.require_content", "AD_kp_second_system"),
                 _fn("engine.kp_interpretation.application.admit", "AD_kp_second_system"),
                 _fn("engine.kp_interpretation.application.apply_kp_from", "AD_kp_second_system"),
                 _fn("engine.kp_interpretation.application.apply_kp_rule", "AD_kp_second_system"),
                 _fn("engine.kp_interpretation.application.verify", "AD_kp_second_system"),
                 _fn("engine.kp_interpretation.application.canonical", "AD_kp_second_system"),
                 _fn("engine.kp_interpretation.application.record_hash", "AD_kp_second_system"),
                 _fn("engine.kp_interpretation.application.claims_of", "AD_kp_second_system"),
                 _fn("engine.kp_interpretation.application.dataclasses_replace_hash", "AD_kp_second_system"),
                 _fn("engine.projection.kp_natal.kp_origin", "AD_kp_second_system"),
                 _fn("engine.projection.kp_natal.kernel_chart", "AD_kp_second_system"),
                 _fn("engine.projection.kp_natal.fact_text", "AD_kp_second_system"),
                 _fn("engine.projection.kp_natal.expected_kp_item", "AD_kp_second_system"),
                 _fn("engine.projection.kp_natal.verify_kp_item", "AD_kp_second_system"),
                 _fn("engine.projection.kp_natal.kp_store", "AD_kp_second_system"),
                 _fn("engine.projection.kp_natal.entity_chart", "AD_kp_second_system"),
                 _fn("engine.projection.kp_natal.require_entity_origin", "AD_kp_second_system"),
                 _fn("engine.projection.kp_natal.project_kp", "AD_kp_second_system"),
                 _fn("engine.evidence.evidence_store.require_governed_kp_verifier", "AD_kp_second_system"),
                 _fn("engine.evidence.evidence_store.EvidenceStore._require_kp_untimed", "AD_kp_second_system"),
                 _fn("engine.evidence.evidence_store.EvidenceStore._require_kp_identity_untimed", "AD_kp_second_system"),
                 _fn("engine.evidence.evidence_store.EvidenceStore.kp_verifier", "AD_kp_second_system"),
                 _fn("engine.evidence.rule_registry.kp_fixtures", "AD_kp_second_system"),
                 _fn("engine.evidence.rule_registry.kp_fixture_identity", "AD_kp_second_system"),
                 _fn("engine.evidence.rule_registry.require_locator", "AD_kp_second_system"),
                 _fn("engine.evidence.rule_registry.require_kp_fixtures", "AD_kp_second_system")),
            # ADR-0139 WP-K1 stage S2 (s14): KP-P, the genuine KP record, published, attested, admitted, applied and projected.
            _cap("interpretation.kp_genuine_promise",
                 _fn("engine.evidence.rule_registry.require_kp_witness", "AE_kp_genuine_promise"),
                 _fn("engine.evidence.rule_registry.require_kp_verified_record", "AE_kp_genuine_promise"),
                 _fn("engine.evidence.rule_registry.require_kp_genuine", "AE_kp_genuine_promise"),
                 _fn("engine.evidence.rule_registry.require_kp_verified_history", "AE_kp_genuine_promise"),
                 _fn("engine.evidence.rule_registry.kp_sourced", "AE_kp_genuine_promise"),
                 _fn("engine.evidence.rule_registry.kp_verified", "AE_kp_genuine_promise"),
                 _fn("engine.evidence.rule_registry.kp_genuine_identity", "AE_kp_genuine_promise"),
                 _fn("engine.evidence.rule_registry.kp_admitted", "AE_kp_genuine_promise"),
                 _fn("engine.kp_interpretation.application.require_kp_verified_publication", "AE_kp_genuine_promise"),
                 _fn("engine.kp_interpretation.application.require_kp_admitted_record", "AE_kp_genuine_promise"),
                 _fn("engine.kp_interpretation.application.require_complete_kp_admission", "AE_kp_genuine_promise"),
                 _fn("engine.kp_interpretation.application.admit_kp_verified", "AE_kp_genuine_promise"),
                 _fn("engine.kp_interpretation.application.admit_published", "AE_kp_genuine_promise"),
                 _fn("engine.kp_interpretation.application.apply_kp_verified_from", "AE_kp_genuine_promise"),
                 _fn("engine.kp_interpretation.application.apply_kp_verified", "AE_kp_genuine_promise"),
                 _fn("engine.kp_interpretation.application.publication_of", "AE_kp_genuine_promise"),
                 _fn("engine.evidence.evidence_store.EvidenceStore._require_kp_verified_pin", "AE_kp_genuine_promise")),
            # ADR-0142 WP-C1: factor dependencies, graph version 2 (CONVERGENCE).
            _cap("convergence.factor_dependencies",
                 _fn("engine.evidence.factors.load_vocabulary", "AF_factor_dependencies"),
                 _fn("engine.evidence.factors.vocabulary", "AF_factor_dependencies"),
                 _fn("engine.evidence.factors.derives_from", "AF_factor_dependencies"),
                 _fn("engine.evidence.factors.underlying_of", "AF_factor_dependencies"),
                 _fn("engine.evidence.factors.factor_set", "AF_factor_dependencies"),
                 _fn("engine.evidence.factors.factor_set_record", "AF_factor_dependencies"),
                 _fn("engine.evidence.factors.factor_set_from_record", "AF_factor_dependencies"),
                 _fn("engine.evidence.factor_graph.layer", "AF_factor_dependencies"),
                 _fn("engine.evidence.factor_graph.underlying_key", "AF_factor_dependencies"),
                 _fn("engine.interpretation.conditions.read_set", "AF_factor_dependencies"),
                 _fn("engine.kp_interpretation.conditions.read_set", "AF_factor_dependencies"),
                 _fn("engine.projection.natal.expected_factor_set", "AF_factor_dependencies"),
                 _fn("engine.projection.kp_natal.expected_factor_set", "AF_factor_dependencies"),
                 _fn("engine.evidence.evidence_store.EvidenceStore._factor_function", "AF_factor_dependencies"),
                 _fn("engine.evidence.evidence_store.EvidenceStore._expected_factors", "AF_factor_dependencies"),
                 _fn("engine.evidence.evidence_store.EvidenceStore._write_factors", "AF_factor_dependencies"),
                 _fn("engine.evidence.evidence_store.EvidenceStore._require_factors", "AF_factor_dependencies"),
                 _fn("engine.evidence.evidence_store.EvidenceStore.factor_status", "AF_factor_dependencies"),
                 _fn("engine.evidence.evidence_store.EvidenceStore.factor_layer", "AF_factor_dependencies")),
            # ADR-0143 WP-C2: the independence computation (CONVERGENCE).
            _cap("convergence.independence_computation",
                 _fn("engine.convergence.independence.independent", "AG_independence_computation"),
                 _fn("engine.convergence.independence.pair_class", "AG_independence_computation"),
                 _fn("engine.convergence.independence.maximum_packing", "AG_independence_computation"),
                 _fn("engine.convergence.independence.maximum_independent", "AG_independence_computation"),
                 _fn("engine.convergence.independence.minimum_hitting_set", "AG_independence_computation"),
                 _fn("engine.convergence.independence.require_structural", "AG_independence_computation"),
                 _fn("engine.convergence.independence.require_side", "AG_independence_computation"),
                 _fn("engine.convergence.independence.require_one_polarity", "AG_independence_computation"),
                 _fn("engine.convergence.independence.require_bounds", "AG_independence_computation"),
                 _fn("engine.convergence.independence.compute", "AG_independence_computation"),
                 _fn("engine.convergence.dependencies.item_dependencies", "AG_independence_computation"),
                 _fn("engine.convergence.dependencies.support_units", "AG_independence_computation")),
            # ADR-0146 WP-C3: claims, the result, its vocabulary and its explanation (CONVERGENCE).
            _cap("convergence.result",
                 _fn("engine.convergence.claims.require_vocabulary", "AH_convergence_result"),
                 _fn("engine.convergence.claims.require_bound", "AH_convergence_result"),
                 _fn("engine.convergence.claims.require_approved", "AH_convergence_result"),
                 _fn("engine.convergence.claims.load_claims", "AH_convergence_result"),
                 _fn("engine.convergence.claims.claims", "AH_convergence_result"),
                 _fn("engine.convergence.claims.claim_of", "AH_convergence_result"),
                 _fn("engine.convergence.result.require_scope", "AH_convergence_result"),
                 _fn("engine.convergence.result.require_no_correlation", "AH_convergence_result"),
                 _fn("engine.convergence.result.require_decomposed", "AH_convergence_result"),
                 _fn("engine.convergence.result.pair_sharing", "AH_convergence_result"),
                 _fn("engine.convergence.dependencies.dependency_catalogue", "AH_convergence_result"),
                 _fn("engine.convergence.result.require_not_strong", "AH_convergence_result"),
                 _fn("engine.convergence.result.mode_exclusion", "AH_convergence_result"),
                 _fn("engine.convergence.result.label_of", "AH_convergence_result"),
                 _fn("engine.convergence.result.disagreement_answers", "AH_convergence_result"),
                 _fn("engine.convergence.result.result_record", "AH_convergence_result"),
                 _fn("engine.convergence.result.converge", "AH_convergence_result"),
                 _fn("engine.convergence.explanation.render", "AH_convergence_result")),
            # ADR-0137 WP-I5: the explanation boundary over the publication bound to checked evidence.
            _cap("evidence.explanation_boundary_authoritative",
                 _fn("engine.evidence.explanation_boundary._authoritative", "AC_explanation_boundary_verified"),
                 _fn("engine.evidence.explanation_boundary.require_unsubstituted", "AC_explanation_boundary_verified"),
                 _fn("engine.evidence.explanation_boundary.require_claims_disclosed", "AC_explanation_boundary_verified"),
                 _fn("engine.evidence.explanation_boundary._source_of", "AC_explanation_boundary_verified"),
                 _fn("engine.evidence.explanation_boundary._claims", "AC_explanation_boundary_verified"),
                 _fn("engine.evidence.explanation_boundary.layer_of", "AC_explanation_boundary_verified"),
                 _fn("engine.evidence.explanation_boundary.render_layers", "AC_explanation_boundary_verified"),
                 _fn("engine.evidence.explanation_boundary._rule_sentence", "AC_explanation_boundary_verified"),
                 _fn("engine.evidence.explanation_boundary._render_admitted", "AC_explanation_boundary_verified"),
                 _fn("engine.evidence.explanation_boundary.require_admitted_path", "AC_explanation_boundary_verified")),
            # ADR-0136 WP-I4: the twelve attested version-2 records of RUL 5 to 10 in untimed natal evidence, synthetic only.
            _cap("evidence.verified_rule_evidence",
                 _fn("engine.evidence.rule_registry.verified", "AB_verified_rule_evidence"),
                 _fn("engine.evidence.rule_registry.admitted_identity", "AB_verified_rule_evidence"),
                 _fn("engine.evidence.rule_registry.admitted", "AB_verified_rule_evidence"),
                 _fn("engine.evidence.evidence_store.EvidenceStore._require_genuine_untimed", "AB_verified_rule_evidence"),
                 _fn("engine.evidence.evidence_store.EvidenceStore._require_verified_pin", "AB_verified_rule_evidence"),
                 _fn("engine.evidence.rule_registry.for_evidence", "AB_verified_rule_evidence"),
                 _fn("engine.evidence.rule_registry.publishes", "AB_verified_rule_evidence"),
                 _fn("engine.evidence.rule_registry.load_attestations", "AB_verified_rule_evidence"),
                 _fn("engine.evidence.rule_registry.attestation_from_record", "AB_verified_rule_evidence"),
                 _fn("engine.evidence.rule_registry.require_unassisted", "AB_verified_rule_evidence"),
                 _fn("engine.evidence.rule_registry.require_confirmation", "AB_verified_rule_evidence"),
                 _fn("engine.evidence.rule_registry.require_single_check", "AB_verified_rule_evidence"),
                 _fn("engine.evidence.rule_registry.require_attested", "AB_verified_rule_evidence"),
                 _fn("engine.evidence.rule_registry.require_verified_history", "AB_verified_rule_evidence"),
                 _fn("engine.evidence.rule_registry.require_verified_record", "AB_verified_rule_evidence"),
                 _fn("engine.evidence.rule_registry.RuleRegistry.attestations", "AB_verified_rule_evidence"),
                 _fn("engine.evidence.rule_registry.RuleRegistry._admitted_genuine", "AB_verified_rule_evidence"),
                 _fn("engine.evidence.evidence.require_structural_reference", "AB_verified_rule_evidence"),
                 _fn("engine.interpretation.application.apply_verified", "AB_verified_rule_evidence"),
                 _fn("engine.interpretation.application.apply_verified_from", "AB_verified_rule_evidence"),
                 _fn("engine.interpretation.application.admit_verified", "AB_verified_rule_evidence"),
                 _fn("engine.interpretation.application.require_admitted_snapshot", "AB_verified_rule_evidence"),
                 _fn("engine.interpretation.application.require_admitted_record", "AB_verified_rule_evidence"),
                 _fn("engine.interpretation.application.require_complete_admission", "AB_verified_rule_evidence"),
                 _fn("engine.interpretation.application.is_verified", "AB_verified_rule_evidence"),
                 _fn("engine.interpretation.application.publication_of", "AB_verified_rule_evidence")),
        ],
        "empty_exercises": {
            "F_negative_controls": "runs the other gates' comparators against planted wrong functions, so no "
                                   "production callable is the thing under test",
        },
    },
    "VARGA_D2_V1_certification.json": _varga_five(2, "engine.astrology.varga_d2.D2_PARASHARA"),
    "VARGA_D3_V1_certification.json": _varga_five(3, "engine.astrology.varga_d3.D3_PARASHARA"),
    "VARGA_D4_V1_certification.json": _varga_nine_standalone(4),
    "VARGA_D7_V1_certification.json": _varga_five(7, "engine.astrology.varga_d7.D7_PARASHARA"),
    "VARGA_D12_V1_certification.json": _varga_five(12, "engine.astrology.varga_d12.D12_PARASHARA"),
    "VARGA_D16_V1_certification.json": _varga_nine_standalone(16),
    "VARGA_D20_V1_certification.json": _varga_nine_registered(20, "engine.astrology.varga_d20.D20_VIMSAMSA",
                                                              composed=False),
    "VARGA_D24_V1_certification.json": _varga_nine_registered(24, "engine.astrology.varga_d24.D24_SIDDHAMSA"),
    "VARGA_D30_V1_certification.json": _varga_five(30, "engine.astrology.varga_d30.D30_PARASHARA"),
    "VARGA_D40_V1_certification.json": _varga_nine_registered(40, "engine.astrology.varga_d40.D40_KHAVEDAMSA"),
    "VARGA_D45_V1_certification.json": _D45,
    "VIMSHOTTARI_V1_certification.json": {
        "capabilities": [_cap(
            "dasha.vimshottari",
            _fn(f"{_DASHA}.vimshottari_from_moon", *_DASHA_GATES),
            _fn(CALCULATE, "oracle_pratyantar_rows_compared", "cases", "near_boundary_coverage"),
            _fn(f"{_DASHA}.vimshottari_from_snapshot", "snapshot_wrapper_neutrality"),
            _ungated(f"{_DASHA}.vimshottari_parashari", _DASHA_WRAPPER_REASON),
            _ungated(f"{_DASHA}.vimshottari_kp", _DASHA_WRAPPER_REASON),
        )],
        "empty_exercises": {"start_tolerance_days": "a declared tolerance value, not an execution of any callable"},
    },
}


class DeclarationError(RuntimeError):
    """A certifier's report and its declaration disagree. Certification must stop."""


def _gate_exercises(declaration: dict) -> dict:
    exercises: dict = {}
    for capability in declaration["capabilities"]:
        for member in capability["members"]:
            for gate in member["exercised_by"]:
                exercises.setdefault(gate, set()).add(capability["id"])
    return {gate: sorted(ids) for gate, ids in exercises.items()}


def apply(report: dict, artifact_name: str) -> None:
    """Write the declarations into `report`, failing closed on any disagreement."""

    if artifact_name not in ARTIFACT_DECLARATIONS:
        raise DeclarationError(
            f"{artifact_name} has no capability declaration, so ADR-0101 s2-s3 cannot be met; "
            f"add it to scripts/capability_declarations.py")
    declaration = ARTIFACT_DECLARATIONS[artifact_name]
    gates = report.get("gates")
    if not isinstance(gates, dict) or not gates:
        raise DeclarationError(f"{artifact_name}: the report has no gates to attach `exercises` to")
    exercises = _gate_exercises(declaration)
    empty = declaration.get("empty_exercises", {})
    declared = set(exercises) | set(empty)
    missing = sorted(set(gates) - declared)
    unknown = sorted(declared - set(gates))
    if missing:
        raise DeclarationError(f"{artifact_name}: gates with no declaration: {missing}")
    if unknown:
        raise DeclarationError(f"{artifact_name}: declarations for gates the report lacks: {unknown}")

    scalar_gates = {}
    for name, block in gates.items():
        ids = exercises.get(name, [])
        if isinstance(block, dict):
            # A copy: some certifiers also publish a gate's dict under another key
            # (`oracle`), and that record must not change.
            gates[name] = dict(block, exercises=ids)
            if name in empty:
                gates[name]["exercises_note"] = empty[name]
        else:
            scalar_gates[name] = {"exercises": ids}
            if name in empty:
                scalar_gates[name]["exercises_note"] = empty[name]

    report["capability_schema"] = CAPABILITY_SCHEMA
    report["capabilities"] = [
        {"id": capability["id"], "members": [dict(member) for member in capability["members"]]}
        for capability in declaration["capabilities"]
    ]
    report["scope_not_gated"] = [
        {"id": member["callable"], "capability": capability["id"], "reason": member["reason"]}
        for capability in declaration["capabilities"]
        for member in capability["members"]
        if member["disposition"] == SCOPE_NOT_GATED
    ]
    if scalar_gates:
        report["scalar_gate_exercises"] = scalar_gates
