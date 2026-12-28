---
name: paper-model-generation
description: Convert an authorized motor-control paper or explicitly identified transcription into a source-bound discrete control algorithm model using OEAL. Use for paper reproduction, equation-to-model extraction, state/update and signal graph generation, and independent numerical comparison. The model compiler does not infer equations or claim scientific acceptance.
---

# Paper to control model

Work in the OEAL source checkout. Read its constitution and
`docs/paper-model-contract.md`. Check the runtime with `oeal --help`.
Only use authorized source files; keep private originals and extracted text outside
the repository and do not fetch or publish them merely to run the example.

1. Run `oeal paper-ingest` to retain the source hash, page text and extraction method.
   PDF text is not equation recognition. If an equation or symbol is unreadable,
   record the missing evidence; do not guess.
2. Identify the equation numbers, assumptions, operating domain, reference frames,
   units, actual vs nominal parameters, sample periods and old/new state semantics.
   Write a structured `oeal.algorithm-spec/1` proposal. Anchor each equation to the
   exact page span; use the included examples to understand the schema. Distinguish
   author statements, your own derivation and synthetic parameter selections.
3. Run `oeal generate-algorithm` and `oeal run-algorithm` using the same original and
   source manifest. Do not emit executable source supplied by a paper. This
   deterministic compiler accepts only a bounded scalar arithmetic dependency graph.
   Unsupported algebra, implicit equations, missing units or clocks remain blocked.
4. Compare the generated algorithm against the independent paper benchmark or
   repository implementation under identical inputs and update order. Preserve
   failed cases, exact samples, reference revision, tolerances and raw receipts.
   A generated model, a successful execution and a scientifically verified
   reproduction are three distinct outcomes.

Report which equations and steps were automated, which decisions required
transcription, and which model and evidence are still unavailable. Do not present
a controller-only replay as a closed-loop plant simulation or hardware result.
