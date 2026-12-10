# ATLAS Agent Rules

You are building ATLAS, an AI research navigator. Always read SPEC.md before coding and follow it exactly.

- Work one stage at a time. Do not build features from later stages.
- Never invent or fake data. If an API call fails, show a clear error.
- No hardcoded secrets. Read config from .env via pydantic-settings. Keep .env.example updated.
- Every backend function with real logic gets a pytest test. Run all tests before saying a stage is done.
- Python with type hints, TypeScript in strict mode. Small modules, no file over 400 lines.
- Never hardcode LLM model names in code; they come from env.
- After each stage, report: files changed, how to run it, and which 'Done when' checks you verified and how.
- If the spec is ambiguous, choose the simplest option, record it in DECISIONS.md, and continue.
- When an external API parameter name is uncertain, call the API once, inspect the real response, and write a test that locks it in.
