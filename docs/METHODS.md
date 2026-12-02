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

## Few-shot scope and inherited predictions

The earlier full-codebook reviewed profile uses few-shot in-context learning: 72 released fitting snippets from 68 calls, with eight retrieved examples per target request. These are fitting annotations, not test cases, target labels or independent human qualification answers. Saved reviewed requests confirm that eight examples were actually sent. Model weights are not fine-tuned.

The Versions 1-4 bounded architecture comparisons (GPT-4.1, Luna and Sol) do not append those fitting examples to their new eight-field prompts. They use the codebook, reviewed operational conventions and role instructions. Judge peer hypotheses are generated proposals, not labeled human demonstrations. Locked fields inherit the earlier adopted predictions and therefore retain the influence of that earlier few-shot pipeline. This is neither an end-to-end zero-shot system nor an experiment isolating the effect of few-shot prompting.

The Version 4 medium-only test froze that same no-new-example bounded prompt. The separately designed Version 5 experiment below adds a fixed call-level bank; Version 6 retains that bank unchanged for the authorized test extension.

## Version 4 medium-only test

After the development effort comparisons, the user fixed medium and authorized full test evaluation. Both Luna and Sol use all 583 existing test IDs, with fixed single/MAS/vote controls and unchanged development codebook, role prompts, schema, evidence policy, 32768 output bound, merge and one-contract-repair limit. Conditions are interleaved through one model-priced project quota guard. High is not rerun. The design was frozen before new inference; the explicit analysis plan was frozen before any new test performance inspection. No test-stage prompt tuning or performance-guided retries are performed.

The analysis reports every prespecified field, paired whole-call contrasts, finalized 50-call human outcome scores, technical failures, fallback/parent counts, descriptive subgroups and actual recorded usage. Preserved fields remain inherited base output. Human abstentions stay errors in full-denominator scores; answered-only results are conditional. The prior test exposure remains: selecting medium on development does not restore an independent holdout. Historical GPT-4.1 comparisons have different endpoint/temperature and contract-failure behavior. Model-specific judge hypotheses and validation-repair content derive from each model and can differ.

One shared guard pools TPM and monthly costs across Luna and Sol while reserving each model's actual catalog price. Checkpoints retain request/response receipts; unresolved transmissions stop rather than silently incur duplicate requests. Per-response provider time and the shared interleaved wall clock are not independent-arm runtimes or measured human labor. Whole-call bootstrap uses 1000 rounds and seed 598; field comparisons are unadjusted for multiplicity. See the current result bundle and CSVs for exact denominators and all contrasts.

## Versions 5-6 fixed category/consent demonstrations

Version 5 uses the existing 80 development calls and one fixed eight-example bank selected from the 1,018-call fitting pool, excluding unresolved policy cases and all evaluation/test calls. Seed 5981202 samples full 6-28-turn, 50-300-word calls with label-coverage quotas: telemarketing/no 2, telemarketing/yes 2, vishing_gov/no 2, vishing_gov/yes 1, vishing_co/no 1. Only normalized released category/consent labels are attached. Selection is fixed before model outcomes; no new annotations, synthetic labels or teacher rationales are introduced. Every target, specialist, independent voter and judge receives the same bank/order. Source text is untrusted and demonstration evidence cannot substitute for target evidence.

Fresh no-example and eight-example development conditions match Luna medium, common explanation, schema/evidence/merge rules and one contract repair; only the example list differs. All 80 calls complete before scoring. Rare-class recall, precision, raw errors and balanced accuracy accompany kappa/accuracy. Only three consent-positive references limit development conclusions.

Version 6 copies the exact development example file byte-for-byte and freezes its design/analysis before new inference on all 583 existing test calls. It reuses historical Version 4 Luna medium no-example outputs as controls, without charging or rerunning those outputs. Different service windows and the newer common example-contract wording prevent interpreting that historical contrast as a pure contemporaneous few-shot effect. It also reports all three within-few-shot architecture pairs, every bounded secondary score, and the unchanged finalized 50-call human outcome reference. No outcome-guided prompt/bank edits or selective reruns occur.

Both versions retain the common saved adopted base and declared locked fields. Vote ties without a strict majority and invalid final proposals can retain base values; these counts are reported. Four unique stages support the single, three-agent MAS and three-vote arms through shared A/B proposals. Whole-call bootstrap uses 1,000 paired draws, seed 598; undefined draws are skipped and counted. Balanced accuracy is undefined for draws lacking any nonempty full-sample reference class, and class precision is undefined with no predicted instances. All intervals are unadjusted and exploratory. Exact normalized-text overlap is audited, without claiming campaign independence. No new human work or independent confirmatory holdout is implied.

## Scores, missingness and uncertainty

Call-level categorical measures use unweighted Cohen's kappa. Turn-label sets use pooled micro-F1; qualification-question summaries use pooled set F1. Missing reference values are excluded only according to the original scorer. Human qualification accuracy uses all 50 finalized reference calls and counts abstentions as errors; coverage and answered-only accuracy are separately reported. Different metric/reference types are not interchangeable.

Bootstrap intervals resample whole calls, not individual turns, with 1,000 rounds and seed 598. Paired contrasts resample the same calls for both systems. Undefined kappa remains undefined. Small, rare-class or single-class slices can yield unstable or degenerate intervals. Report every prespecified field and avoid treating multiple unadjusted comparisons as universal superiority.

Technical/contract failures remain visible. Invalid stages may retain saved base values under declared merge policies; such outputs are not independent successful model proposals. The requested-call denominator is preserved. Logical arm costs share requests; actual study spend deduplicates by provider query ID and counts returned failed/repair attempts when usage is available. Missing provider usage can leave expense unaccounted for. Summed stage seconds are not end-to-end wall time.

## Generalizability and stakeholders

Primary users are researchers and human coders/adjudicators; downstream analysts may use verified aggregates. The evaluated system assists transcript research, not live enforcement or blocking. Source-preserving codebook workflows are portable as a design, but predictive transfer needs new labeled evaluation.

CallTrap is an LLM-driven telephone honeypot. This release does not establish transfer to human victims, other collection systems, languages, future periods or new campaigns. Call-disjoint splitting can retain shared scripts and collection dates. Duration/category/turn-count slices describe within-release variation. Reference-withheld topic novelty does not remove a topic from pretraining or public codebook knowledge. Organization names are redacted; text omits accent, noise and some actual handoff evidence.

## Review and human work

Review flags route possible issues; an unflagged field is not certified correct. Evidence pointers show what to inspect, not semantic truth. Automating a first pass reduces manual generation work in principle, but net human savings depend on verification, corrections and audit work and have not been measured here. The source paper's audio duration is not annotation labor. Contributions and integrity signatures must come from the actual members.

## Version 7: development-only prompt packages

All 240 existing nonfitting/non-accident calibration calls are included. A frozen 120-selection/120-validation split keeps heuristic caller-script groups (normalized trigram Jaccard >=0.8) together. Each half has 96 telemarketing, 20 government-vishing and four company-vishing calls, with five/six consent-positive references. These calls have historical development exposure; this is internal validation, not an independent confirmatory holdout.

Four core packages use Luna medium, one context-role proposal, max_output_tokens32768, no temperature, the same bounded fields and at most one repair: empty demonstrations, the original eight fitting calls, a new field-separated contrastive bank plus identity guidance, and evidence-first observations/checks. New banks exclude fitting scripts >=0.8 similar to any evaluation call and use at most1200 source words. Existing fitting labels are copied, with no new human or synthetic gold. Bank, guidance and schema constraints change together; these are package comparisons, not isolated causal effects.

Only selection120 freezes the new diagnostic parent. Eligibility requires no loss in category-correct count, no extra consent false negatives or failed stages relative to the empty control, and fewer false positives or higher mean primary balanced accuracy. Neither new package qualifies. Contrastive is the less harmful diagnostic parent; reversing example order and using a prespecified alternate bank are stability checks, never validation-based reselection. One stochastic draw per condition confounds pure order/bank attribution.

Failed proposals remain abstentions/errors without base-label fallbacks. Every primary and secondary field, all six conditions and failures are reported. Paired whole-call bootstrap uses1000 draws and seed598; validation additionally reports paired heuristic-script-group intervals. Undefined draws are counted. Full240 is descriptive after selection, and intervals are exploratory/unadjusted. No test calls are dispatched or scored, and no human50 outcome scores are computed. Frozen inference source and the exact completed analysis source are preserved for independent offline verification.
