"""
Tests for FeatureIDE FM semantics in FMResolver.
"""
from pathlib import Path
from typing import List, Optional

import pytest

from synthline.core.fm_parser import FM
from synthline.core.fm_resolver import FMResolver

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures"
FM_FIXTURE = str(FIXTURE_DIR / "fm.xml")


# ─── Helpers ───────────────────────────────────────────────────────────────
def _resolver(fm_path: str = FM_FIXTURE) -> FMResolver:
    return FMResolver(FM(fm_path))


def _resolve(coverage_selection: dict, fm_path: str = FM_FIXTURE) -> list:
    return _resolver(fm_path).resolve(coverage_selection)


def _base_selection(**overrides) -> dict:
    selection = {
        "selected_values": {
            "Artefact.Requirement.Description.DescriptionType": ["ProseNL"],
        },
        "free_entry_values": {
            "Artefact.Requirement.Description.Language": ["EN"],
        },
        "selected_features": [],
        "or_group_mode": {},
    }

    selected_values = overrides.pop("selected_values", None)
    if selected_values:
        selection["selected_values"].update(selected_values)

    free_entry_values = overrides.pop("free_entry_values", None)
    if free_entry_values:
        selection["free_entry_values"].update(free_entry_values)

    or_group_mode = overrides.pop("or_group_mode", None)
    if or_group_mode:
        selection["or_group_mode"].update(or_group_mode)

    selection.update(overrides)
    return selection


def _constraint_selection(
    description_type: str,
    quality_profile: str,
    ears: str = "Ubiquitous",
    defect_children: Optional[List[str]] = None,
) -> dict:
    """Build the common coverage selection used by constraint-focused tests."""
    desc_path = "Artefact.Requirement.Description.DescriptionType"
    qp_path = "Artefact.Requirement.QualityProfile"
    ears_path = "Artefact.Requirement.Description.DescriptionType.ControlledNL.EARS"

    selected_values = {
        desc_path: [description_type],
        qp_path: [quality_profile],
    }
    if description_type == "ControlledNL":
        selected_values[ears_path] = [ears]
    if quality_profile == "DefectInjection" and defect_children:
        selected_values[f"{qp_path}.{quality_profile}"] = defect_children

    return _base_selection(selected_values=selected_values)


# ─── ALT group semantics — each selected child produces a separate variant ───
class TestAltGroupSemantics:
    """XOR (alt) groups produce one configuration per selected child."""

    def test_single_selection(self):
        """Selecting one child in an alt group → one variant."""
        selection = _base_selection(selected_values={
            "Artefact.Requirement.RequirementType": [
                "Artefact.Requirement.RequirementType.Functional",
            ],
        })
        configurations = _resolve(selection)
        rt_values = [c.get("Artefact.Requirement.RequirementType") for c in configurations]
        assert rt_values.count("Functional") == 1

    def test_multiple_selections_split_into_variants(self):
        """Selecting multiple children → one separate variant per child."""
        selection = _base_selection(selected_values={
            "Artefact.Requirement.RequirementType": [
                "Artefact.Requirement.RequirementType.Functional",
                "Artefact.Requirement.RequirementType.Quality",
            ],
        })
        configurations = _resolve(selection)
        rt_values = {c.get("Artefact.Requirement.RequirementType") for c in configurations}
        assert "Functional" in rt_values
        assert "Quality" in rt_values

    def test_nested_alt_multiplies_variants(self):
        """Alt inside alt → cross-product of variants."""
        selection = _base_selection(selected_values={
            "Artefact.Requirement.RequirementType": [
                "Artefact.Requirement.RequirementType.Functional",
            ],
            "Artefact.Requirement.AbstractionLevel": [
                "Artefact.Requirement.AbstractionLevel.HighLevel",
                "Artefact.Requirement.AbstractionLevel.DetailedLevel",
            ],
        })
        configurations = _resolve(selection)
        # Functional × (HighLevel, DetailedLevel) = 2 variants
        assert len(configurations) == 2


# ─── OR group semantics — split vs combine modes ────────────────────────────
class TestOrGroupSemantics:
    """Or groups support split (one per child) and combine (all together)."""

    def test_or_split_mode(self):
        """Or split → one variant per selected child."""
        selection = _base_selection(
            selected_values={
                "Artefact.Requirement.QualityProfile": [
                    "Artefact.Requirement.QualityProfile.DefectInjection",
                ],
                "Artefact.Requirement.QualityProfile.DefectInjection": [
                    "Artefact.Requirement.QualityProfile.DefectInjection.Ambiguous",
                    "Artefact.Requirement.QualityProfile.DefectInjection.Incomplete",
                ],
            },
            or_group_mode={
                "Artefact.Requirement.QualityProfile.DefectInjection": "split",
            },
        )
        configurations = _resolve(selection)
        di_values = [
            c.get("Artefact.Requirement.QualityProfile.DefectInjection")
            for c in configurations
        ]
        # Each defect child is a separate string variant
        assert "Ambiguous" in di_values
        assert "Incomplete" in di_values
        assert all(isinstance(v, str) for v in di_values if v is not None)

    def test_or_combine_mode(self):
        """Or combine → all selected children in a single list value."""
        selection = _base_selection(
            selected_values={
                "Artefact.Requirement.QualityProfile": [
                    "Artefact.Requirement.QualityProfile.DefectInjection",
                ],
                "Artefact.Requirement.QualityProfile.DefectInjection": [
                    "Artefact.Requirement.QualityProfile.DefectInjection.Ambiguous",
                    "Artefact.Requirement.QualityProfile.DefectInjection.Incomplete",
                ],
            },
            or_group_mode={
                "Artefact.Requirement.QualityProfile.DefectInjection": "combine",
            },
        )
        configurations = _resolve(selection)
        # Should be a single configuration with a list value
        di_values = [
            c.get("Artefact.Requirement.QualityProfile.DefectInjection")
            for c in configurations
            if c.get("Artefact.Requirement.QualityProfile.DefectInjection") is not None
        ]
        assert len(di_values) >= 1
        assert isinstance(di_values[0], list)
        assert "Ambiguous" in di_values[0]
        assert "Incomplete" in di_values[0]

    def test_selected_or_group_without_children_is_invalid(self):
        """Selecting DefectInjection without picking any child is invalid."""
        selection = _base_selection(
            selected_values={
                "Artefact.Requirement.QualityProfile": [
                    "Artefact.Requirement.QualityProfile.DefectInjection",
                ],
            },
        )
        with pytest.raises(ValueError, match="No valid FM configurations"):
            _resolve(selection)


# ─── AND group semantics — combine via selected_values ───────────────────────
class TestAndGroupSemantics:
    """And groups with selected_values use combine semantics."""

    def test_and_group_single_selection(self):
        """Selecting one child in an and group → value is a list with one name."""
        ctx_path = "Artefact.Requirement.Context"
        selection = _base_selection(selected_values={
            ctx_path: [f"{ctx_path}.Usage"],
        })
        configurations = _resolve(selection, FM_FIXTURE)
        ctx_values = [c.get(ctx_path) for c in configurations if c.get(ctx_path) is not None]
        assert len(ctx_values) >= 1
        assert ctx_values[0] == ["Usage"]

    def test_and_group_multiple_selections_combine(self):
        """Selecting multiple children → all appear together in every variant."""
        ctx_path = "Artefact.Requirement.Context"
        selection = _base_selection(selected_values={
            ctx_path: [
                f"{ctx_path}.Usage",
                f"{ctx_path}.Business",
                f"{ctx_path}.Technical",
            ],
        })
        configurations = _resolve(selection, FM_FIXTURE)
        ctx_values = [c.get(ctx_path) for c in configurations if c.get(ctx_path) is not None]
        assert len(ctx_values) >= 1
        # All three appear together (combine, not split)
        assert set(ctx_values[0]) == {"Usage", "Business", "Technical"}

    def test_and_group_does_not_split(self):
        """And group with 3 selections → does NOT produce 3 separate variants."""
        ctx_path = "Artefact.Requirement.Context"
        selection = _base_selection(selected_values={
            ctx_path: [
                f"{ctx_path}.Usage",
                f"{ctx_path}.Business",
            ],
        })
        configurations = _resolve(selection, FM_FIXTURE)
        # Only 1 variant (combined), not 2 (split)
        ctx_variants = [c for c in configurations if c.get(ctx_path)]
        assert len(ctx_variants) == 1

    def test_and_group_empty_selection_is_valid_with_minimum_mandatory_defaults(self):
        """Baseline selection with mandatory defaults yields a valid configuration."""
        selection = _base_selection()
        configurations = _resolve(selection, FM_FIXTURE)
        assert len(configurations) >= 1

    def test_and_group_with_other_selections(self):
        """And group selections combine correctly with alt group selections."""
        ctx_path = "Artefact.Requirement.Context"
        abs_path = "Artefact.Requirement.AbstractionLevel"
        selection = _base_selection(selected_values={
            ctx_path: [f"{ctx_path}.Business"],
            abs_path: [
                f"{abs_path}.HighLevel",
                f"{abs_path}.DetailedLevel",
            ],
        })
        configurations = _resolve(selection, FM_FIXTURE)
        # Business context × (HighLevel, DetailedLevel) = 2 variants
        configurations_with_context = [c for c in configurations if c.get(ctx_path)]
        assert len(configurations_with_context) == 2
        for c in configurations_with_context:
            assert c[ctx_path] == ["Business"]


# ─── AND group with mandatory children ───────────────────────────────────────
class TestAndGroupMandatoryChildren:
    """And groups must include mandatory children alongside explicit selections."""

    def test_mandatory_children_included_in_and_resolution(self):
        """Build a minimal in-memory FM with an and group that has a
        mandatory child + optional children selected via selected_values.
        The mandatory child must appear in the resolved variant."""
        import os
        import tempfile

        # Build a tiny FM: Root(and) → Group(and) → [A(feature, mandatory), B(feature), C(feature)]
        xml = """<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<extendedFeatureModel>
  <struct>
    <and mandatory="true" name="Root">
      <and name="Group">
        <feature mandatory="true" name="AlwaysOn"/>
        <feature name="OptionalA"/>
        <feature name="OptionalB"/>
      </and>
    </and>
  </struct>
  <constraints/>
</extendedFeatureModel>"""

        fd, path = tempfile.mkstemp(suffix=".xml")
        try:
            with os.fdopen(fd, "w") as f:
                f.write(xml)
            fm = FM(path)
            resolver = FMResolver(fm)

            selection = {
                "selected_values": {
                    "Root.Group": ["Root.Group.OptionalA"],
                },
                "free_entry_values": {},
                "selected_features": [],
                "or_group_mode": {},
            }
            configurations = resolver.resolve(selection)
            group_values = [c.get("Root.Group") for c in configurations if c.get("Root.Group")]
            assert len(group_values) >= 1
            # Mandatory child must be included alongside selected optional
            assert "AlwaysOn" in group_values[0]
            assert "OptionalA" in group_values[0]
            # OptionalB was not selected → should NOT appear
            assert "OptionalB" not in group_values[0]
        finally:
            os.unlink(path)


# ─── AND wrapper nodes inside ALT groups ─────────────────────────────────────
class TestAndWrapperInAlt:
    """And nodes used as wrappers inside alt groups (e.g., Functional(and) → FunctionalSubtype(alt))."""

    def test_and_wrapper_resolves_inner_alt(self):
        """Selecting an and-wrapper child in an alt group → resolves its inner alt group."""
        rt_path = "Artefact.Requirement.RequirementType"
        func_path = f"{rt_path}.Functional"
        subtype_path = f"{func_path}.FunctionalSubtype"

        selection = _base_selection(selected_values={
            rt_path: [func_path],
            subtype_path: [f"{subtype_path}.DataPerspective"],
        })
        configurations = _resolve(selection, FM_FIXTURE)
        rt_values = [c.get(rt_path) for c in configurations if c.get(rt_path)]
        assert "Functional" in rt_values
        sub_values = [c.get(subtype_path) for c in configurations if c.get(subtype_path)]
        assert "DataPerspective" in sub_values

    def test_and_wrapper_multiple_subtypes_split(self):
        """Inner alt inside and-wrapper splits into separate variants."""
        rt_path = "Artefact.Requirement.RequirementType"
        func_path = f"{rt_path}.Functional"
        subtype_path = f"{func_path}.FunctionalSubtype"

        selection = _base_selection(selected_values={
            rt_path: [func_path],
            subtype_path: [
                f"{subtype_path}.DataPerspective",
                f"{subtype_path}.BehavioralPerspective",
            ],
        })
        configurations = _resolve(selection, FM_FIXTURE)
        sub_values = [c.get(subtype_path) for c in configurations if c.get(subtype_path)]
        assert "DataPerspective" in sub_values
        assert "BehavioralPerspective" in sub_values
        # Alt inside and → split = 2 variants
        assert len(sub_values) == 2


# ─── Constraint enforcement — works across all group types ───────────────────
class TestConstraintEnforcementAcrossGroups:
    """Cross-tree constraints are enforced regardless of group type."""

    def test_constraint_valid_with_and_groups(self):
        """ControlledNL → WellFormed holds even with the and-group FM."""
        desc_path = "Artefact.Requirement.Description.DescriptionType"
        qp_path = "Artefact.Requirement.QualityProfile"
        ears_path = f"{desc_path}.ControlledNL.EARS"

        selection = _base_selection(selected_values={
            desc_path: ["ControlledNL"],
            ears_path: ["Ubiquitous"],
            qp_path: ["WellFormed"],
        })
        configurations = _resolve(selection, FM_FIXTURE)
        qp_values = [c.get(qp_path) for c in configurations if c.get(qp_path)]
        assert "WellFormed" in qp_values

    def test_constraint_violation_pruned_with_and_groups(self):
        """ControlledNL + DefectInjection violates ControlledNL→WellFormed → pruned."""
        desc_path = "Artefact.Requirement.Description.DescriptionType"
        qp_path = "Artefact.Requirement.QualityProfile"
        ears_path = f"{desc_path}.ControlledNL.EARS"
        defective_path = f"{qp_path}.DefectInjection"

        selection = _base_selection(selected_values={
            desc_path: ["ControlledNL"],
            ears_path: ["Ubiquitous"],
            qp_path: ["DefectInjection"],
            defective_path: ["Ambiguous"],
        })
        selection["allow_empty_fallback"] = False
        with pytest.raises(ValueError, match="No valid FM configurations"):
            _resolve(selection, FM_FIXTURE)

    def test_constraint_violation_can_opt_into_empty_fallback(self):
        """When requested, fully pruned variants return explicit empty fallback."""
        desc_path = "Artefact.Requirement.Description.DescriptionType"
        qp_path = "Artefact.Requirement.QualityProfile"
        ears_path = f"{desc_path}.ControlledNL.EARS"
        defective_path = f"{qp_path}.DefectInjection"

        selection = _base_selection(
            selected_values={
                desc_path: ["ControlledNL"],
                ears_path: ["Ubiquitous"],
                qp_path: ["DefectInjection"],
                defective_path: ["Ambiguous"],
            },
        )
        selection["allow_empty_fallback"] = True

        configurations = _resolve(selection, FM_FIXTURE)
        assert len(configurations) == 1
        assert set(configurations[0].keys()) == {"__configuration__"}


class TestConstraintEnforcement:
    """Constraint pruning and implication behavior on the original FM fixture."""

    def test_controlled_nl_with_wellformed_is_valid(self):
        configurations = _resolve(_constraint_selection("ControlledNL", "WellFormed"), FM_FIXTURE)
        quality_values = [c.get("Artefact.Requirement.QualityProfile") for c in configurations]
        assert "WellFormed" in quality_values

    def test_controlled_nl_with_defect_injection_is_pruned(self):
        selection = _constraint_selection(
            "ControlledNL",
            "DefectInjection",
            defect_children=["Ambiguous"],
        )
        selection["allow_empty_fallback"] = False
        with pytest.raises(ValueError, match="No valid FM configurations"):
            _resolve(selection, FM_FIXTURE)

    def test_prose_nl_with_defect_injection_is_valid(self):
        selection = _constraint_selection(
            "ProseNL",
            "DefectInjection",
            defect_children=["Ambiguous"],
        )
        configurations = _resolve(selection, FM_FIXTURE)
        quality_values = [c.get("Artefact.Requirement.QualityProfile") for c in configurations]
        assert "DefectInjection" in quality_values

    def test_partial_pruning_mixed_description_types(self):
        desc_path = "Artefact.Requirement.Description.DescriptionType"
        qp_path = "Artefact.Requirement.QualityProfile"
        ears_path = "Artefact.Requirement.Description.DescriptionType.ControlledNL.EARS"
        di_path = "Artefact.Requirement.QualityProfile.DefectInjection"

        selection = _base_selection(
            selected_values={
                desc_path: ["ProseNL", "ControlledNL"],
                ears_path: ["Ubiquitous"],
                qp_path: ["WellFormed", "DefectInjection"],
                di_path: ["Ambiguous"],
            },
        )
        configurations = _resolve(selection, FM_FIXTURE)
        assert len(configurations) >= 1

        for c in configurations:
            desc = c.get(desc_path)
            qp = c.get(qp_path)
            if desc == "ControlledNL":
                assert qp != "DefectInjection"

        prose_qps = {c.get(qp_path) for c in configurations if c.get(desc_path) == "ProseNL"}
        assert "WellFormed" in prose_qps
        assert "DefectInjection" in prose_qps

        ctrl_wf = [
            c for c in configurations
            if c.get(desc_path) == "ControlledNL" and c.get(qp_path) == "WellFormed"
        ]
        assert len(ctrl_wf) >= 1


class TestConstraintOperators:
    """Parser and resolver should support all implemented boolean operators."""

    @staticmethod
    def _run(xml: str, selection: dict):
        import os
        import tempfile

        fd, path = tempfile.mkstemp(suffix=".xml")
        try:
            with os.fdopen(fd, "w") as f:
                f.write(xml)
            return FMResolver(FM(path)).resolve(selection)
        finally:
            os.unlink(path)

    def test_not_operator(self):
        xml = """<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<extendedFeatureModel>
  <struct>
    <and mandatory="true" name="Root">
      <alt mandatory="true" name="Pick">
        <feature name="A"/>
        <feature name="B"/>
      </alt>
    </and>
  </struct>
  <constraints>
    <rule><not><var>A</var></not></rule>
  </constraints>
</extendedFeatureModel>"""
        selection = {
            "selected_values": {"Root.Pick": ["A", "B"]},
            "free_entry_values": {},
            "selected_features": [],
            "or_group_mode": {},
        }
        configurations = self._run(xml, selection)
        picked = {c.get("Root.Pick") for c in configurations}
        assert picked == {"B"}

    def test_and_operator(self):
        xml = """<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<extendedFeatureModel>
  <struct>
    <and mandatory="true" name="Root">
      <or mandatory="true" name="PickMany">
        <feature name="A"/>
        <feature name="B"/>
      </or>
    </and>
  </struct>
  <constraints>
    <rule><and><var>A</var><var>B</var></and></rule>
  </constraints>
</extendedFeatureModel>"""
        selection = {
            "selected_values": {"Root.PickMany": ["A", "B"]},
            "free_entry_values": {},
            "selected_features": [],
            "or_group_mode": {"Root.PickMany": "combine"},
        }
        configurations = self._run(xml, selection)
        assert len(configurations) == 1
        assert set(configurations[0]["Root.PickMany"]) == {"A", "B"}

    def test_or_operator(self):
        xml = """<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<extendedFeatureModel>
  <struct>
    <and mandatory="true" name="Root">
      <alt mandatory="true" name="PickOne">
        <feature name="A"/>
        <feature name="B"/>
      </alt>
    </and>
  </struct>
  <constraints>
    <rule><or><var>A</var><var>B</var></or></rule>
  </constraints>
</extendedFeatureModel>"""
        selection = {
            "selected_values": {"Root.PickOne": ["A"]},
            "free_entry_values": {},
            "selected_features": [],
            "or_group_mode": {},
        }
        configurations = self._run(xml, selection)
        assert len(configurations) == 1
        assert configurations[0]["Root.PickOne"] == "A"

    def test_eq_operator(self):
        xml = """<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<extendedFeatureModel>
  <struct>
    <and mandatory="true" name="Root">
      <or mandatory="true" name="PickMany">
        <feature name="A"/>
        <feature name="B"/>
      </or>
    </and>
  </struct>
  <constraints>
    <rule><eq><var>A</var><var>B</var></eq></rule>
  </constraints>
</extendedFeatureModel>"""
        selection = {
            "selected_values": {"Root.PickMany": ["A", "B"]},
            "free_entry_values": {},
            "selected_features": [],
            "or_group_mode": {"Root.PickMany": "combine"},
        }
        configurations = self._run(xml, selection)
        assert len(configurations) == 1
        assert set(configurations[0]["Root.PickMany"]) == {"A", "B"}

    def test_nested_constraint_expression(self):
        xml = """<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<extendedFeatureModel>
  <struct>
    <and mandatory="true" name="Root">
      <alt mandatory="true" name="Source">
        <feature name="A"/>
        <feature name="B"/>
      </alt>
      <alt mandatory="true" name="Target">
        <feature name="C"/>
        <feature name="D"/>
      </alt>
    </and>
  </struct>
  <constraints>
    <rule>
      <imp>
        <or><var>A</var><var>B</var></or>
        <and><var>C</var><var>D</var></and>
      </imp>
    </rule>
  </constraints>
</extendedFeatureModel>"""
        selection = {
            "selected_values": {
                "Root.Source": ["A", "B"],
                "Root.Target": ["C", "D"],
            },
            "free_entry_values": {},
            "selected_features": [],
            "or_group_mode": {},
            "allow_empty_fallback": False,
        }
        with pytest.raises(ValueError, match="No valid FM configurations"):
            self._run(xml, selection)


class TestMandatoryGroupEnforcement:
    """Mandatory group/string semantics should fail when unsatisfied."""

    def test_mandatory_alt_group_without_selection_is_invalid(self):
        selection = _base_selection(
            selected_values={
                "Artefact.Requirement.Description.DescriptionType": [],
            },
        )
        selection["allow_empty_fallback"] = False

        with pytest.raises(ValueError, match="No valid FM configurations"):
            _resolve(selection, FM_FIXTURE)

    def test_mandatory_or_group_without_selection_is_invalid(self):
        xml = """<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<extendedFeatureModel>
  <struct>
    <and mandatory="true" name="Root">
      <or mandatory="true" name="PickAny">
        <feature name="A"/>
        <feature name="B"/>
      </or>
    </and>
  </struct>
  <constraints/>
</extendedFeatureModel>"""

        import os
        import tempfile

        fd, path = tempfile.mkstemp(suffix=".xml")
        try:
            with os.fdopen(fd, "w") as f:
                f.write(xml)
            selection = _base_selection()
            selection["allow_empty_fallback"] = False
            with pytest.raises(ValueError, match="No valid FM configurations"):
                _resolve(selection, path)
        finally:
            os.unlink(path)

    def test_mandatory_string_feature_without_value_is_invalid(self):
        selection = _base_selection(
            selected_values={
                "Artefact.Requirement.Description.DescriptionType": ["ProseNL"],
            },
            free_entry_values={
                "Artefact.Requirement.Description.Language": [],
            },
        )
        selection["allow_empty_fallback"] = False
        with pytest.raises(ValueError, match="No valid FM configurations"):
            _resolve(selection, FM_FIXTURE)


