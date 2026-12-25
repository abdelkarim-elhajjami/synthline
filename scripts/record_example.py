"""Record the example run shown on the first page of the web interface.

Runs Synthline once on server/example/ and writes web/data/example.json: the
feature model, the glossary, the prompts and the texts, as they came out.

    OPENROUTER_API_KEY=... PYTHONPATH=. python scripts/record_example.py
"""
import asyncio
import json
from pathlib import Path

import yaml

from synthline import Synthline

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "server" / "example"
OUTPUT = ROOT / "web" / "data" / "example.json"

LLM = "openrouter/mistralai/mistral-large-2512"
LABEL = "Usability"
LABEL_DEFINITION = "Ease of use, learnability and accessibility"
COVERAGE_SELECTION = {
    "Domain": ["Healthcare Information System"],
    "StakeholderViewpoint": ["End User", "Developer"],
    "Context": ["Usage", "ITSystem"],
    "DescriptionType": ["ProseNL"],
    "Language": ["English"],
    "AbstractionLevel": ["HighLevel", "DetailedLevel"],
}
SAMPLES_PER_PROMPT = 10
TARGET_TEXTS = 80
PACE = {"alpha": 0.5, "iterations": 1, "actor_critic_calls": 4, "candidates": 2}
VERIFY_THRESHOLD = 0.5


def interface_parameters(parameters: dict) -> dict:
    """Return the run parameters as the web interface stores them."""
    selection = parameters["coverage_selection"]
    selected_values = {
        group: [f"{group}.{value}" for value in values]
        for group, values in selection["selected_values"].items()
    }
    return {
        **parameters,
        "coverage_selection": {**selection, "selected_values": selected_values},
        "optimize_prompts": True,
        **{f"pace_{name}": value for name, value in PACE.items()},
        "verify_alignment": True,
        "verify_threshold": VERIFY_THRESHOLD,
        "target_texts": TARGET_TEXTS,
    }


async def main() -> None:
    synthline = Synthline(fm=str(EXAMPLE / "fm.xml"), glossary=str(EXAMPLE / "glossary.yaml"), llm=LLM)
    initial = synthline.instantiate_prompts(
        label=LABEL,
        label_definition=LABEL_DEFINITION,
        samples_per_prompt=SAMPLES_PER_PROMPT,
        coverage_selection=COVERAGE_SELECTION,
    )
    parameters = interface_parameters(initial.base_parameters)

    optimized = await synthline.optimize_prompts(initial, **PACE)
    dataset = await synthline.generate_texts(
        optimized, target_texts=TARGET_TEXTS, verify=True, verify_threshold=VERIFY_THRESHOLD
    )

    fm = synthline.fm.to_dict()
    example = {
        "fm": {"root": fm["root"], "constraints": fm["constraints"]},
        "glossary": yaml.safe_load((EXAMPLE / "glossary.yaml").read_text(encoding="utf-8")),
        "parameters": parameters,
        "initialPrompts": [entry.to_dict() for entry in initial],
        "optimizedPrompts": [entry.to_dict() for entry in optimized],
        "result": {
            "texts": dataset.texts,
            "output_content": dataset.to_csv(),
            "metadata": dataset.metadata,
        },
    }
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(example, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(initial)} prompts, {len(dataset.texts)} texts written to {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    asyncio.run(main())
