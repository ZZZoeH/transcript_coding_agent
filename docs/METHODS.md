# Measurement and interpretation

## Frozen inputs and chronology

The release has 2,429 calls, of which 1,941 are coded, with fixed development/test partitions of 1,358/583. Existing reference fitting uses 1,018 development calls, calibration uses 240 disjoint development calls, and 100 development `accident_claim` calls are excluded. No test labels or final human outcomes enter fitting examples. The existing test was inspected before later development revisions; subsequent test results are exploratory.

## Adopted pipeline and human reference

The adopted pipeline combines reviewed profile v4 and the qualification gap-filling-only variant. Earlier reviewed-only results are historical. Keypad continuation is `interaction_bot`; unavailable audio properties remain unobservable. Original release labels and a symmetric coarser reviewed projection are distinct scoring contracts; source labels are never rewritten.

The independent human qualification study is complete: A/B agreed on 37/50 calls, kappa 0.490 (95% interval [0.254, 0.698]); C adjudicated 13 disagreements. Final labels are 35 matches, one mismatch-with-continuation, and 14 termination outcomes. The guide maps some insufficient-evidence cases to termination; that label does not prove a physical hang-up. This is a qualification-content sample, not full-codebook reliability or a reproduction of the source paper's separate 337-call reliability study.

## Version 1 architecture comparison

The frozen GPT-4.1 comparison uses the same eight bounded call-level fields, full two-speaker transcript, codebook, output schema and evidence rules across arms. All roles use temperature 0.3 with no reasoning-effort parameter. Agents are contextual interpretation, dialogue sequence and source-evidence verification; the judge sees independent context/sequence proposals and may reject both. Three-vote and fresh-single controls reuse identical proposal stages. Development also compares one simultaneous debate round and self-refinement.

Six prespecified categorical kappas on 80 reused development calls select the specialist/judge MAS and vote control before new test inference. Their mean is an architecture-selection statistic, not accuracy. The selected comparison includes all 583 existing test calls. Turn labels, execution, greeting, hook existence and organization disclosure remain locked to adopted outputs. Failure reason changes only through the declared consistency clearing rule. This is a bounded MAS adaptation, not a full recoding architecture comparison.

## Version 2 matched reasoning-effort pilot

Thirty calls were fixed before inference from the existing 80-call development pool (seed 5981201), covering six duration strata: at most one minute 11, one to three minutes 11, three to five minutes 3, five to ten minutes 3, ten to twenty minutes 1, over twenty minutes 1. The sample modestly oversamples longer strata and is not a population performance estimate. It is disjoint from test.

Each call receives medium/high `openai/gpt6_luna` with identical model, source, role prompts, schema, merge, maximum 32768 output tokens and at most one contract repair. Temperature is omitted. Returned effort was verified and the runner stops on a mismatch. Two arithmetic probes confirmed parameter/usage behavior before study requests. No output-guided change of the frozen comparison was made. Conditions are interleaved with alternating first-condition order.

Four unique stages per effort/call support the same single, three-agent MAS and three-vote controls; A/B stages are reused. The bounded field contract remains identical across efforts. All other fields remain anchored; their identical scores are not independent MAS improvements. Bootstrap comparisons are paired within these same calls. Human qualification-outcome accuracy is unavailable on this development sample; final human test labels were not borrowed. No Luna test inference or scoring occurred.

The ASU Responses API supplies native thinking-token/cost metadata; its OpenAI-compatibility reasoning-token field reports zero and is not used for reasoning accounting. Output counts already include thinking and must not have thinking added again. Recorded shared request cost is the actual study total; standalone logical arm costs overlap. Provider mean response time and observed shared wall time have different meanings. Implementation/probes/offline analysis are outside the reported study wall time.

## Scores, missingness and uncertainty

Call-level categorical measures use unweighted Cohen's kappa. Turn-label sets use pooled micro-F1; qualification-question summaries use pooled set F1. Missing reference values are excluded only according to the original scorer. Human qualification accuracy uses all 50 finalized reference calls and counts abstentions as errors; coverage and answered-only accuracy are separately reported. Different metric/reference types are not interchangeable.

Bootstrap intervals resample whole calls, not individual turns, with 1,000 rounds and seed 598. Paired contrasts resample the same calls for both systems. Undefined kappa remains undefined. Small, rare-class or single-class slices can yield unstable or degenerate intervals. Report every prespecified field and avoid treating multiple unadjusted comparisons as universal superiority.

Technical/contract failures remain visible. Invalid stages may retain saved base values under declared merge policies; such outputs are not independent successful model proposals. The requested-call denominator is preserved. Logical arm costs share requests; actual study spend deduplicates by provider query ID and counts returned failed/repair attempts when usage is available. Missing provider usage can leave expense unaccounted for. Summed stage seconds are not end-to-end wall time.

## Generalizability and stakeholders

Primary users are researchers and human coders/adjudicators; downstream analysts may use verified aggregates. The evaluated system assists transcript research, not live enforcement or blocking. Source-preserving codebook workflows are portable as a design, but predictive transfer needs new labeled evaluation.

CallTrap is an LLM-driven telephone honeypot. This release does not establish transfer to human victims, other collection systems, languages, future periods or new campaigns. Call-disjoint splitting can retain shared scripts and collection dates. Duration/category/turn-count slices describe within-release variation. Reference-withheld topic novelty does not remove a topic from pretraining or public codebook knowledge. Organization names are redacted; text omits accent, noise and some actual handoff evidence.

## Review and human work

Review flags route possible issues; an unflagged field is not certified correct. Evidence pointers show what to inspect, not semantic truth. Automating a first pass reduces manual generation work in principle, but net human savings depend on verification, corrections and audit work and have not been measured here. The source paper's audio duration is not annotation labor. Contributions and integrity signatures must come from the actual members.
