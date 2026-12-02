"""Export English few-shot test evidence, excluding raw transport envelopes and credentials."""
import gzip
import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from coding.io_utils import file_hash,write_json
from tools.run_luna_fewshot_test import ROOT,EXPERIMENT,ARMS,design,read
from tools.summarize_luna_fewshot_test import PREFIX


def source_snapshot(bundle,d):
    entries={p:h for p,h in d['source_hashes'].items() if p.endswith('.py') and p.startswith(('coding/','tools/'))}
    raw=io.BytesIO()
    with tarfile.open(fileobj=raw,mode='w') as archive:
        for name,h in sorted(entries.items()):
            content=(ROOT/name).read_bytes()
            if hashlib.sha256(content).hexdigest()!=h:raise ValueError('Frozen inference source differs: '+name)
            member=tarfile.TarInfo(name);member.size=len(content);member.mtime=0;member.mode=0o644;archive.addfile(member,io.BytesIO(content))
    p=bundle/'inference_source_snapshot.tar.gz';p.write_bytes(gzip.compress(raw.getvalue(),mtime=0))
    write_json(str(bundle/'inference_source_snapshot.json'),{'archive_sha256':file_hash(p),'files':entries,'scope':'Frozen Python inference sources; source-data/base/profile hashes remain in design. No credentials or raw transport envelopes.'})


def fmt(v,digits=4):return 'undefined' if v is None else f'{v:.{digits}f}'


def main():
    d=design();m=read(EXPERIMENT/'manifest.json')
    if m['status']!='complete':raise ValueError('Do not export an incomplete test experiment')
    s=read(ROOT/'deliverables'/(PREFIX+'.json'));bundle=ROOT/'deliverables/luna_fewshot_test_v6';bundle.mkdir(exist_ok=True)
    for name in ['design.json','manifest.json','examples.json','analysis_plan.json']:(bundle/name).write_bytes((EXPERIMENT/name).read_bytes())
    write_json(str(bundle/'text_overlap_audit.json'),s['demonstration_text_overlap_audit'])
    publication={'scope':'Three fixed-example Luna medium test arms; historical no-example controls remain in medium_test_v4/luna. No raw HTTP data or credentials.','files':{}}
    for arm in ARMS:
        raw=(EXPERIMENT/'conditions/shared_8_examples'/(arm+'_predictions.json')).read_bytes();p=bundle/(arm+'_predictions.json.gz');p.write_bytes(gzip.compress(raw,mtime=0))
        publication['files'][p.name]={'sha256':file_hash(p),'uncompressed_sha256':hashlib.sha256(raw).hexdigest(),'calls':583}
    write_json(str(bundle/'publication_manifest.json'),publication);source_snapshot(bundle,d)
    lines=['LUNA MEDIUM: FIXED EIGHT-EXAMPLE TEST COMPARISON','Completed December 1, 2026 (America/Phoenix)','','PROTOCOL',
        'The exact eight full fitting transcripts and released category/consent labels selected before the completed 80-call development comparison are reused without modification. Every role and target, including the evidence judge, receives the same examples in the same order. No new human annotations or synthetic teacher labels.',
        'One new eight-example condition on all 583 existing test calls, using medium reasoning, max_output_tokens=32768, no temperature, the same bounded schema/merge/evidence policy, and at most one contract repair. Single uses context A; MAS uses context A plus sequence B and an evidence judge; vote3 uses context A, sequence B and independent evidence C. A/B are shared, so four unique logical stages serve all arms.',
        'Controls reuse the prior Version 4 Luna medium no-example predictions on the same test calls. They ran in a different service window and predate the common demonstration-contract explanation introduced in Version 5. Thus few-shot-minus-historical comparisons are exploratory version contrasts, not a contemporaneous isolated few-shot causal estimate. The development comparison used a fresh matched empty-list control.',
        'The test was previously inspected in project development. This is not an untouched confirmatory holdout. No results-guided bank/prompt changes, selective reruns or per-field pipeline adoption were performed. Locked turn labels and excluded call fields inherit the same adopted base.',
        '', 'PRIMARY OUTCOMES','System | Category kappa | Category accuracy | Category balanced accuracy | Consent kappa | Consent accuracy | Consent balanced accuracy | Consent FP | Consent FN | Consent yes precision | Consent yes recall']
    for system in s['primary']:
        cat=s['primary'][system]['category'];con=s['primary'][system]['hook_phase.consent'];cm=cat['metrics'];ym=con['metrics'];dist=con['distribution']
        lines.append(system+' | '+' | '.join([fmt(cm[k]['value']) for k in ['kappa','accuracy','balanced_accuracy']]+[fmt(ym[k]['value']) for k in ['kappa','accuracy','balanced_accuracy']]+[str(dist['false_positives']),str(dist['false_negatives']),fmt(ym['precision:yes']['value']),fmt(ym['recall:yes']['value'])]))
    lines += ['', 'MAIN FINDINGS AND TRADEOFFS',
        'The large development gains do not carry over in magnitude. Category kappa rises from 0.4262 to 0.5376 for single, 0.4667 to 0.5408 for MAS, and 0.5304 to 0.5402 for vote3. Paired differences are +0.1113 [0.0394, 0.1890], +0.0741 [0.0047, 0.1489], and +0.0098 [-0.0535, 0.0806]. These are unadjusted exploratory version contrasts, not confirmatory causal effects.',
        'Category correct counts are 477 to 478 (single), 483 to 478 (MAS), and 494 to 479 (vote3), out of 583. Higher kappa therefore does not imply fewer errors for every arm. Reference classes are 463 telemarketing, 95 vishing_gov and 25 vishing_co, with no nuisance/others references. Balanced accuracy rises from 0.524 to 0.678, 0.552 to 0.681, and 0.592 to 0.669: government/company-vishing recall improves at the expense of telemarketing recall and government-vishing precision. Single government-vishing recall rises from 42/95 to 70/95, while telemarketing correct calls fall from 430/463 to 397/463.',
        'Consent has 580 annotated references: 26 yes and 554 no; three missing references are excluded consistently. False positives fall 130 to 102 (single), 141 to 105 (MAS), and 128 to 102 (vote3). All arms gain one false negative, 5 to 6, reducing positive recall from 21/26 (80.8%) to 20/26 (76.9%). Few-shot positive precision remains only 16.4%, 16.0% and 16.4%. Consent kappa improves modestly but remains weak; fewer false alarms does not establish reliable consent detection.',
        'Secondary results are mixed. Single question-set F1 falls 0.6846 to 0.6696 and name-disclosure kappa falls 0.7691 to 0.7402, while topic and transfer-success kappa rise. MAS question F1 slips 0.6840 to 0.6812; vote3 question F1 rises 0.6777 to 0.6827. All three few-shot arms score 48/50 (96%) on the existing human qualification outcomes, versus historical 49/50, 48/50 and 49/50. Every few-shot arm misses the sole mismatch reference.',
        'Within few-shot, category kappa is nearly identical across architectures (0.538, 0.541, 0.540), and paired architecture differences include zero. Human accuracy is identical. MAS and vote3 logical costs are about three times single (USD 4.6419088 and 4.6811086 versus 1.5606196). This study does not establish an MAS advantage over the simpler single pass.',
        'Recommendation: preserve the fixed-bank experiment as an exploratory tradeoff result, without wholesale pipeline replacement or a post-test per-field hybrid. Luna medium single remains the efficient comparison reference; few-shot helps minority-category recall and consent specificity but sacrifices other outcomes. An independently locked dataset and adequate minority references are needed for confirmatory claims.']
    lines += ['', 'ALL BOUNDED FIELD SCORES','Cohen kappa except qualification question-set F1. Missing references follow the existing scorer; primary precision/recall and confusion counts have explicit annotated denominators.','System | Category | Topic | Consent | Transfer intent | Transfer success | Name disclosure | Question-set F1']
    fields=['category','subcategory','hook_phase.consent','hook_phase.transfer.intent','hook_phase.transfer.success','hook_phase.caller_identification.name','hook_phase.qualification.question']
    for system,scores in s['scores'].items():lines.append(system+' | '+' | '.join(fmt(scores[f]) for f in fields))
    lines += ['', 'EXISTING HUMAN QUALIFICATION OUTCOMES','The same finalized 50 A/B/C labels are evaluated, without any new human annotation. Abstentions count as errors. These are qualification outcomes, not category/consent references or full-codebook reliability. References are 35 matches_profile, one mismatch_call_continues and 14 call_terminates; one mismatch case cannot establish reliable minority-class performance.','System | Correct / 50 | Accuracy | Kappa | Coverage']
    for system,q in s['human_qualification'].items():lines.append(f'{system} | {round(q["accuracy"]*q["calls"])}/{q["calls"]} | {q["accuracy"]:.1%} | {fmt(q["kappa"])} | {q["coverage"]:.1%}')
    lines += ['', 'PAIRED UNCERTAINTY','Six prespecified comparisons: each few-shot arm versus its historical same-architecture control, plus all three within-few-shot architecture pairs. Primary metrics, five secondary bounded scores and human outcome accuracy are all reported. Whole calls are resampled together (1000 draws, seed 598); undefined draws are skipped and counted. Balanced accuracy requires all nonempty full-sample reference classes. Intervals are exploratory and unadjusted for multiple comparisons.','Comparison | Field | Metric | Difference | CI95 | Defined draws']
    for key,fields_data in s['paired_contrasts'].items():
        for field,metrics in fields_data.items():
            for metric,r in metrics.items():
                if metric in ['kappa','accuracy','existing_contract_score']:lines.append(f'{key} | {field} | {metric} | {fmt(r["value"])} | {r["ci95"]} | {r["bootstrap_valid_rounds"]}/1000')
    u=s['usage']['study'];g=s['guard']
    lines += ['', 'COST, TIME AND TECHNICAL OUTCOMES',f'New unique study USD {u["recorded_usd"]:.7f}; quota probe USD {s["preflight_usd"]:.7f}; total new recorded USD {s["total_new_recorded_usd"]:.7f}. Historical inference costs are not charged again or included.',f'Shared inference/admission wall time {s["shared_wall_seconds"]:.2f} seconds; setup/probe/offline analysis excluded. This is shared study wall time, not independent-arm end-to-end time or human review time.',f'Unique responses {u["unique_model_responses"]}; logical stages {u["logical_stages"]}; contract repairs {u["repair_requests"]}; failed stages {u["failed_stages"]}. Input tokens {u["input_tokens"]}; output including thinking {u["output_tokens"]}; native thinking {u["native_thinking_tokens"]}.',f'Peak provider TPM {g["peak_provider_tokens"]:,}/{g["tpm"]:,}; peak conservative admitted tokens {g["peak_admitted_tokens"]:,}; peak in flight {g["peak_inflight"]}; HTTP errors {g["HTTP_errors"]}.', 'Logical-arm charges overlap because stages are shared; do not sum them as unique experiment cost. Native recorded charges are not a provider invoice.','Arm | Recorded logical USD | Responses | Repairs | Mean provider seconds/response']
    for arm,v in s['usage']['arms'].items():lines.append(f'{arm} | {v["recorded_usd"]:.7f} | {v["unique_model_responses"]} | {v["repair_requests"]} | {v["mean_provider_seconds_per_response"]:.2f}')
    lines += ['', 'AUDIT AND LIMITS',f'Whole-record base fallbacks: {s["merge_fallback_calls"]}; vote no-majority base retention: {s["vote_no_majority_base_retention_counts"]}.',f'Exact demonstration/test text overlap: {s["demonstration_text_overlap_audit"]}. Absence of exact overlap does not establish campaign independence.',f'Completed audit: {s["audit"]}.',s['limits'],
        'API keys remain local ignored files, reopened immediately before each authenticated transmission. No key value, authorization header, raw request/response archive, report draft or private handoff file belongs in this publication. Selected English evidence is published only to the authorized personal branch/PR, never directly to main.',
        'Offline point-score/confusion/paired-difference verification: python3 tools/verify_luna_fewshot_test.py. Figure generation: python3 tools/plot_luna_fewshot_test.py. Both require no API access; the plot requires Matplotlib/NumPy.']
    (ROOT/'deliverables'/(PREFIX+'_FINDINGS.txt')).write_text('\n'.join(lines)+'\n')
    print('FEWSHOT_TEST_EXPORTED',len(publication['files']),'prediction archives',flush=True)


if __name__=='__main__':main()
