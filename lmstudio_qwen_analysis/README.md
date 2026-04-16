# LM Studio Qwen Analysis Scaffold

This folder is a clean workspace for sending local analysis files to an LM Studio hosted model such as Qwen.

Purpose:
- keep LM Studio analysis separate from OpenClaw work
- store few-shot prompts for multiple analysis tasks
- store input JSON files to be analyzed
- store output reports returned by the hosted model

This workspace now includes a supply-chain triage prompt set and a repository-style structure with `SOUL.md`, `INPUT_SCHEMA.md`, and `OUTPUT_SCHEMA.md`.

Suggested flow:
1. Put source JSON files into `inputs/` or `data/issues/`
2. Refine prompt instructions in `prompts/`
3. Add few-shot examples into `examples/`
4. Configure LM Studio connection in `config/lmstudio_config.json`
5. Implement the request pipeline to generate files in `outputs/`
