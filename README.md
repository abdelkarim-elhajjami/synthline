<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/abdelkarim-elhajjami/synthline/main/docs/logo-dark.png">
    <img src="https://raw.githubusercontent.com/abdelkarim-elhajjami/synthline/main/docs/logo-light.png" alt="Synthline" height="44">
  </picture>
</h1>

Generates synthetic data from expert knowledge, so companies can build specialized models of their own.

[![PyPI](https://img.shields.io/pypi/v/synthline?color=00386E)](https://pypi.org/project/synthline/) [![Python](https://img.shields.io/pypi/pyversions/synthline?color=00386E)](https://pypi.org/project/synthline/) [![License](https://img.shields.io/badge/license-Apache%202.0-00386E)](https://github.com/abdelkarim-elhajjami/synthline/blob/main/LICENSE)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/abdelkarim-elhajjami/synthline/main/docs/process-dark.webp">
  <img src="https://raw.githubusercontent.com/abdelkarim-elhajjami/synthline/main/docs/process-light.webp" alt="Values selected in a feature model become the key words of a prompt, which is edited in a loop. The prompt opens into several labeled texts. A verifier lets through only those that match the request.">
</picture>

An expert describes a domain once. You choose what the data should cover. Synthline writes the prompts, generates the texts with the LLM of your choice, and keeps those that match what was asked. You get a labeled dataset to train a text classifier.

**[Explore a recorded example](https://huggingface.co/spaces/abdelkarim-elhajjami/synthline)** in your browser, without an API key.

## A small example

The domain is Requirements Engineering: before a system is built, requirements state what it must do and how well it must do it.

### 1. Describe the domain

The expert writes the attributes of the data, their values and the rules between them in a **feature model**. This one says how a requirement is written and how good it is, with one rule: controlled language is only for well-formed requirements.

<table>
<tr>
<th>The model</th>
<th>The same model in XML, <code>fm.xml</code></th>
</tr>
<tr>
<td width="46%">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/abdelkarim-elhajjami/synthline/main/docs/feature-model-dark.svg">
  <img src="https://raw.githubusercontent.com/abdelkarim-elhajjami/synthline/main/docs/feature-model-light.svg" alt="Feature model of a requirement. DescriptionType, mandatory, is ProseNL or ControlledNL. QualityProfile, optional, is WellFormed or Defective. ControlledNL requires WellFormed." width="400">
</picture>
</td>
<td>

```xml
<extendedFeatureModel>
  <struct>
    <and name="Artefact" mandatory="true">
      <and name="Requirement" mandatory="true">
        <alt name="DescriptionType" mandatory="true">
          <feature name="ProseNL"/>
          <feature name="ControlledNL"/>
        </alt>
        <alt name="QualityProfile">
          <feature name="WellFormed"/>
          <feature name="Defective"/>
        </alt>
      </and>
    </and>
  </struct>
  <constraints>
    <rule>
      <imp>
        <var>ControlledNL</var>
        <var>WellFormed</var>
      </imp>
    </rule>
  </constraints>
</extendedFeatureModel>
```

</td>
</tr>
</table>

You can draw the model with [FeatureIDE](https://featureide.github.io/), which saves it in this format. Synthline reads the type of data, here `Requirement`, just under the root.

A **glossary**, optional, defines the values in `glossary.yaml`:

```yaml
ProseNL: "Free natural language"
ControlledNL: "EARS template: When <trigger>, the <system> shall <response>"
WellFormed: "Atomic, complete, consistent, unambiguous and verifiable"
Defective: "Ambiguous, incomplete, inconsistent or not verifiable"
```

### 2. Choose what to cover

```bash
pip install synthline
export OPENROUTER_API_KEY=sk-or-...
```

```python
import asyncio
from synthline import Synthline

synthline = Synthline(
    fm="fm.xml",
    glossary="glossary.yaml",
    llm="openrouter/mistralai/mistral-large-2512",
)


async def main():
    prompts = synthline.instantiate_prompts(
        label="Usability",
        label_definition="Ease of use, learnability and accessibility",
        samples_per_prompt=10,
        coverage_selection={
            "DescriptionType": ["ProseNL", "ControlledNL"],
            "QualityProfile": ["WellFormed", "Defective"],
        },
    )
    dataset = await synthline.generate_texts(prompts, target_texts=30, verify=True)
    dataset.save("output/")  # data.csv and metadata.json


asyncio.run(main())
```

Two values for each attribute make four combinations. Synthline writes a prompt for three of them, because the fourth breaks the rule:

| DescriptionType | QualityProfile | Combination |
| --- | --- | --- |
| ProseNL | WellFormed | Valid |
| ProseNL | Defective | Valid |
| ControlledNL | WellFormed | Valid |
| ControlledNL | Defective | Breaks the rule, never sent to the LLM |

This is the third prompt:

```text
Generate 10 diverse requirements satisfying the following constraints:
1. ClassificationLabel: Usability — Ease of use, learnability and accessibility.
2. DescriptionType: ControlledNL (EARS template: When <trigger>, the <system> shall <response>).
3. QualityProfile: WellFormed (Atomic, complete, consistent, unambiguous and verifiable).
```

### 3. Get labeled texts

Each text is saved with its label and the values it was generated from. `verify=True` keeps only the texts that match their request; it downloads a verification model the first time.

The [recorded example](https://huggingface.co/spaces/abdelkarim-elhajjami/synthline) uses the complete model of the thesis. Of its 147 generated texts, 68 were rejected and 79 kept, such as this one:

> The system shall allow nurses to customize the layout of patient vitals dashboards within 3 clicks to reduce cognitive load during high-pressure shifts in the emergency department.
>
> **Usability** · End User · Usage · Detailed Level

Its [feature model](https://github.com/abdelkarim-elhajjami/synthline/blob/main/server/example/fm.xml) and its [glossary](https://github.com/abdelkarim-elhajjami/synthline/blob/main/server/example/glossary.yaml) are in the repository, ready to adapt.

## How it works

1. **Resolve.** Your choices are expanded into every combination the feature model allows.
2. **Write the prompts.** Each combination becomes a prompt with the label, the values and their definitions.
3. **Optimize the prompts** *(optional)*. PACE, an actor-critic loop, rewrites each prompt and keeps the version whose texts are the best aligned and the most diverse.
4. **Generate.** Each call asks for several texts at once, which encourages the LLM to vary them.
5. **Verify** *(optional)*. A natural language inference model checks each text against its request. Rejected texts are generated again, up to three times.

The requests always follow the rules of the feature model. The texts are checked, not guaranteed: review a sample before you train on them.

To optimize the prompts, add this line to `main()` before generating:

```python
prompts = await synthline.optimize_prompts(prompts)
```

<details>
<summary>All the options</summary>

| Option | Where | Default | Role |
| --- | --- | --- | --- |
| `samples_per_prompt` | `instantiate_prompts` | required | Texts requested in one call |
| `verify_threshold` | `generate_texts` | `0.5` | Score a text needs to be kept, from 0 to 1 |
| `alpha` | `optimize_prompts` | `0.5` | Weight of alignment against diversity |
| `iterations` | `optimize_prompts` | `1` | Rounds of rewriting |
| `actor_critic_calls` | `optimize_prompts` | `4` | Actor and critic calls per round |
| `candidates` | `optimize_prompts` | `2` | Prompts compared per round |

</details>

## Choose an LLM

| Provider | Model name | Environment variable |
| --- | --- | --- |
| OpenRouter | `openrouter/...` | `OPENROUTER_API_KEY` |
| OpenAI | `openai/...` | `OPENAI_API_KEY` |
| Ollama, on your machine | `ollama/...` | `OLLAMA_BASE_URL`, such as `http://localhost:11434` |

The model must support **structured outputs with a JSON Schema**; JSON mode is not enough. Support depends on the provider as well as the model: see [OpenRouter](https://openrouter.ai/docs/guides/features/structured-outputs), [OpenAI](https://platform.openai.com/docs/guides/structured-outputs) and [Ollama](https://docs.ollama.com/capabilities/structured-outputs). Reasoning models are not supported.

## Command line

The same example, with its parameters in `run.yaml`:

```yaml
fm: fm.xml
glossary: glossary.yaml
llm: openrouter/mistralai/mistral-large-2512
label: Usability
label_definition: Ease of use, learnability and accessibility
samples_per_prompt: 10
target_texts: 30
verify: true
coverage_selection:
  DescriptionType: [ProseNL, ControlledNL]
  QualityProfile: [WellFormed, Defective]
```

```bash
synthline check --fm fm.xml
synthline generate-texts --parameters run.yaml --output output/
```

`synthline --help` lists the other commands.

## Web interface

Use it on [Hugging Face](https://huggingface.co/spaces/abdelkarim-elhajjami/synthline), or run it on your machine with Docker:

```bash
git clone https://github.com/abdelkarim-elhajjami/synthline.git
cd synthline
cp .env.example .env  # then add your keys
./dev.sh              # http://localhost:3000
```

## Research

Synthline comes from my doctoral research at Université Paris 1 Panthéon-Sorbonne, with Camille Salinesi. Each paper used its own version of the code.

| Paper | Code |
| --- | --- |
| Multi-sample Prompting and Actor-Critic Prompt Optimization for Diverse Synthetic Data Generation, RCIS 2026 ([arXiv](https://arxiv.org/abs/2506.21138), [DOI](https://doi.org/10.1007/978-3-032-26836-5_20)) | [`v0.1.0`](https://github.com/abdelkarim-elhajjami/synthline/tree/v0.1.0) |
| Synthline: A Product Line Approach for Synthetic Requirements Engineering Data Generation Using Large Language Models, RCIS 2025 ([arXiv](https://arxiv.org/abs/2505.03265), [DOI](https://doi.org/10.1007/978-3-031-92474-3_13)) | [`v0.0.0`](https://github.com/abdelkarim-elhajjami/synthline/tree/v0.0.0) |

<details>
<summary>BibTeX</summary>

```bibtex
@inproceedings{elhajjami2026rcis,
  author    = {El-Hajjami, Abdelkarim and Salinesi, Camille},
  title     = {Multi-sample Prompting and Actor-Critic Prompt Optimization for Diverse Synthetic Data Generation},
  booktitle = {Research Challenges in Information Science (RCIS 2026)},
  series    = {Lecture Notes in Business Information Processing},
  volume    = {585},
  pages     = {322--337},
  publisher = {Springer},
  year      = {2026},
  doi       = {10.1007/978-3-032-26836-5_20}
}

@inproceedings{elhajjami2025rcis,
  author    = {El-Hajjami, Abdelkarim and Salinesi, Camille},
  title     = {Synthline: A Product Line Approach for Synthetic Requirements Engineering Data Generation Using Large Language Models},
  booktitle = {Research Challenges in Information Science (RCIS 2025)},
  series    = {Lecture Notes in Business Information Processing},
  volume    = {547},
  pages     = {208--225},
  publisher = {Springer},
  year      = {2025},
  doi       = {10.1007/978-3-031-92474-3_13}
}
```

</details>

## License

[Apache License 2.0](https://github.com/abdelkarim-elhajjami/synthline/blob/main/LICENSE)
