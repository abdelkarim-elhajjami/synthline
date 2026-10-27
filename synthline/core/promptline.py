"""
Promptline: instantiates the initial prompt of each generation request.
A request pairs a label with a valid configuration of FM-derived attributes.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from synthline.core.constants import LABEL_FIELDS, OPERATING_FIELDS, configuration_values
from synthline.core.fm_resolver import FMResolver
from synthline.core.fm_parser import FM


class Promptline:
    """Instantiates attributed prompts from generation requests."""

    def __init__(
        self,
        fm: FM,
        glossary: Optional[Dict[str, str]] = None,
    ):
        self._fm = fm
        self._resolver = FMResolver(fm=fm)
        self._glossary = glossary or {}
        self._glossary_lookup = {str(key).lower(): str(value) for key, value in self._glossary.items()}

    def build_requests(self, parameters: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Pair the label with each valid configuration of the coverage selection."""
        coverage_selection = parameters.get("coverage_selection")
        if not isinstance(coverage_selection, dict):
            raise ValueError("coverage_selection is required and must be a dict")

        base = {
            key: value
            for key, value in parameters.items()
            if (key not in OPERATING_FIELDS or key in LABEL_FIELDS)
            and not str(key).startswith("__")
        }
        configurations = self._resolver.resolve(coverage_selection)
        requests = []
        for configuration in configurations:
            request = dict(base)
            request.update(configuration)
            requests.append(self._clean_request(request))
        return requests or [self._clean_request(dict(base))]

    def instantiate(self, request: Dict[str, Any], *, samples_per_prompt: Optional[int] = None) -> str:
        """Instantiate the initial prompt of a request."""
        if samples_per_prompt is None:
            samples_per_prompt = max(1, int(request.get("samples_per_prompt") or 1))
        plural = samples_per_prompt > 1

        data_type_singular = self._fm.data_type.strip() or "artefact"
        data_type_plural = self._pluralize(data_type_singular)

        if plural:
            lines = [
                f"Generate {samples_per_prompt} diverse {data_type_plural.lower()} satisfying the following constraints:"
            ]
        else:
            lines = [f"Generate one {data_type_singular.lower()} satisfying the following constraints:"]

        label = str(request.get("classification_label", "")).strip()
        label_def = str(request.get("classification_label_def", "")).strip()

        attribute_lines = self._configuration_lines(request)

        all_lines: List[Dict[str, Any]] = []
        if label:
            label_text = label
            if label_def:
                label_text += f" — {label_def}"
            all_lines.append({"name": "ClassificationLabel", "value": label_text, "raw_values": [label]})

        all_lines.extend(attribute_lines)

        if all_lines:
            for idx, line in enumerate(all_lines, start=1):
                name = line["name"]
                value = line["value"]
                definitions = self._lookup_definitions(line["raw_values"])
                if definitions:
                    defs_text = "; ".join(definitions)
                    lines.append(f"{idx}. {name}: {value} ({defs_text}).")
                else:
                    lines.append(f"{idx}. {name}: {value}.")

        return "\n".join(lines)

    def _configuration_lines(self, request: Dict[str, Any]) -> List[Dict[str, Any]]:
        formatted = []
        for feature, raw_value in configuration_values(request):
            value = self._format_value(raw_value)
            if value:
                raw_values = self._raw_values(raw_value)
                formatted.append({"name": feature, "value": value, "raw_values": raw_values})
        return formatted

    def _format_value(self, value: Any) -> str:
        if isinstance(value, list):
            return ", ".join(str(v) for v in value if str(v).strip())
        if isinstance(value, bool):
            return "enabled" if value else ""
        return str(value).strip()

    def _raw_values(self, value: Any) -> List[str]:
        if isinstance(value, list):
            return [s for v in value if (s := str(v).strip())]
        if value in (None, ""):
            return []
        return [str(value).strip()]

    def _lookup_definitions(self, raw_values: List[str]) -> List[str]:
        if not self._glossary_lookup:
            return []

        definitions: List[str] = []
        seen = set()
        for raw in raw_values:
            definition = self._glossary_lookup.get(raw.lower())
            if definition and definition not in seen:
                definitions.append(definition)
                seen.add(definition)
        return definitions

    @staticmethod
    def _pluralize(noun: str) -> str:
        clean = noun.strip()
        if not clean:
            return "artefacts"
        lower = clean.lower()
        if lower.endswith(("s", "x", "z")):
            return f"{clean}es"
        if lower.endswith(("sh", "ch")):
            return f"{clean}es"
        if lower.endswith("y") and len(lower) > 1 and lower[-2] not in "aeiou":
            return f"{clean[:-1]}ies"
        return f"{clean}s"

    def _clean_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        return {
            key: value
            for key, value in request.items()
            if value not in (None, "", [])
        }

    def instantiate_prompts(self, parameters: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Instantiate one initial prompt per request: ``[{"request": ..., "prompt": ...}]``."""
        requests = self.build_requests(parameters)
        samples_per_prompt = max(1, int(parameters.get("samples_per_prompt") or 1))
        prompts = []
        for request in requests:
            prompt = self.instantiate(request, samples_per_prompt=samples_per_prompt)
            prompts.append({"request": request, "prompt": prompt})
        return prompts
