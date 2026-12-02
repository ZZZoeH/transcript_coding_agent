"""Frozen development-only groups, fitting demonstrations and evidence-first requests."""
import collections
import copy
import hashlib
import json
import math
import random
import re
from .fewshot_call_examples import add_demonstrations,bank_hash
from .labels import normalize_codes
from .mas import OUTPUT_SCHEMA,validate_proposal
from .schema import obj,array,enum,TEXT,schema_errors

SEED=5981203
CORE=['no_examples','legacy8','contrastive','evidence_first']
STABILITY=['selected_reordered','selected_bank2']
CANDIDATES=['contrastive','evidence_first']


def script_shingles(record):
    text=' '.join(t['content'] for t in record['conversation'] if t['role']=='user').lower()
    words=['NUM' if w.isdigit() else w for w in re.findall(r'[a-z]+|\d+',text)]
    return set(zip(words,words[1:],words[2:])) if len(words)>=10 else {('SHORT',' '.join(words))}


def similarity(a,b):return len(a&b)/len(a|b) if a or b else 1.


def split_groups(ids,records,gold):
    ids=sorted(ids);sh={c:script_shingles(records[c]) for c in ids};parents={c:c for c in ids}
    def find(c):
        while parents[c]!=c:parents[c]=parents[parents[c]];c=parents[c]
        return c
    edges=[]
    for i,a in enumerate(ids):
        for b in ids[i+1:]:
            if similarity(sh[a],sh[b])>=.8:parents[find(a)]=find(b);edges.append([a,b])
    groupmap=collections.defaultdict(list)
    for c in ids:groupmap[find(c)].append(c)
    groups=sorted(groupmap.values());random.Random(SEED).shuffle(groups)
    # Group-disjoint exact-size allocation, balancing rare category/consent counts.
    states={(0,0,0):()}
    for i,group in enumerate(groups):
        n=len(group);co=sum(gold[c]['category']=='vishing_co' for c in group);yes=sum(gold[c]['hook_phase']['consent']=='yes' for c in group)
        for (size,nco,nyes),path in list(states.items()):
            key=(size+n,nco+co,nyes+yes)
            if key[0]<=120 and key not in states:states[key]=path+(i,)
    options=[]
    for (n,co,yes),path in states.items():
        if n!=120:continue
        gov=sum(gold[c]['category']=='vishing_gov' for i in path for c in groups[i])
        options.append(((abs(co-4)*100+min(abs(yes-5),abs(yes-6))*20+abs(gov-20),path),path))
    if not options:raise ValueError('Cannot form an exact 120-call group-disjoint partition')
    selected=set(c for i in min(options)[1] for c in groups[i]);validation=set(ids)-selected
    if any((set(g)&selected) and (set(g)&validation) for g in groups):raise ValueError('Script-group leakage')
    if min(sum(gold[c]['category']=='vishing_co' for c in part) for part in [selected,validation])<3 or min(sum(gold[c]['hook_phase']['consent']=='yes' for c in part) for part in [selected,validation])<4:raise ValueError('Rare-class allocation inadequate')
    return {'selection':sorted(selected),'validation':sorted(validation),'script_groups':groups,'similarity_threshold':.8,'close_script_edges':edges,'seed':SEED,'limitation':'Heuristic normalized caller three-gram grouping, not verified campaign identities. Historical development exposure remains.'}


INTEREST=re.compile(r'would you like|are you interested|can i (?:go ahead and )?explain|would you consider|you consider it as an option|if you.{0,65}(?:interested|consider)|please say yes',re.I)
APPROVAL=re.compile(r'(?:connect|transfer|agent|call ?back).{0,130}(?:is that okay|would that be okay|that.d be okay|permission)|permission.{0,80}(?:connect|transfer)',re.I)
CONDITIONAL=re.compile(r'you consider it as an option|would you consider|if we.{0,120}(?:would|you)|if you.{0,65}(?:interested|consider)',re.I)
ELIGIBILITY=re.compile(r'how old|your age|are you (?:under|between)|do you (?:have|currently)|are you.{0,30}(?:medicare|coverage)|have (?:medicare|insurance)|homeowner',re.I)


def build_field_bank(records,profile,evaluation_ids,seed):
    fit=set(profile['fit_call_ids'])-set(profile.get('excluded_case_call_ids',[]));evaluation=set(evaluation_ids)
    if fit&evaluation:raise ValueError('Fitting/evaluation overlap')
    sh={c:script_shingles(records[c]) for c in fit|evaluation};near={c for c in fit if any(similarity(sh[c],sh[t])>=.8 for t in evaluation)}
    pool=[];gold={};text={};words={}
    for c in sorted(fit-near):
        g=normalize_codes(c,records[c]['codes']);source=' '.join(t['content'] for t in records[c]['conversation']);n=len(source.split())
        if not (40<=n<=180) or re.search('[\u3400-\u9fff\u0600-\u06ff\u0400-\u04ff]',source):continue
        pool.append(c);gold[c]=g;text[c]=' '.join(t['content'] for t in records[c]['conversation'] if t['role']=='user');words[c]=n
    def example(c,field):return {'demonstration_id':c,'input':{'call_id':c,'conversation':copy.deepcopy(records[c]['conversation'])},'released_labels':{field:gold[c]['hook_phase']['consent'] if field=='consent' else gold[c]['category']}}
    for attempt in range(200):
        rng=random.Random(seed+attempt*997);used=set();cats=[];pairs=[]
        for topic,left,right in [('medicare','telemarketing','vishing_gov'),('health_insurance','telemarketing','vishing_gov'),(None,'telemarketing','vishing_co')]:
            if topic is None:
                common=set(gold[c]['subcategory'] for c in pool if gold[c]['category']==left)&set(gold[c]['subcategory'] for c in pool if gold[c]['category']==right)
                topic=max(sorted(common),key=lambda t:sum(gold[c]['category']==left and gold[c]['subcategory']==t for c in pool)*sum(gold[c]['category']==right and gold[c]['subcategory']==t for c in pool))
            aa=[c for c in pool if gold[c]['subcategory']==topic and gold[c]['category']==left and c not in used];bb=[c for c in pool if gold[c]['subcategory']==topic and gold[c]['category']==right and c not in used]
            ranked=sorted([(similarity(sh[a],sh[b])-.001*(words[a]+words[b]),a,b) for a in aa for b in bb],reverse=True)
            if not ranked:raise ValueError('Missing contrastive topic/category pair: '+topic)
            _,a,b=rng.choice(ranked[:min(8,len(ranked))]);cats += [a,b];used.update([a,b]);pairs.append({'topic':topic,'call_ids':[a,b]})
        cons=[];strata=[]
        for name,pattern in [('interest_request_candidate',INTEREST),('transfer_approval_candidate',APPROVAL),('conditional_interest_candidate',CONDITIONAL)]:
            eligible=[c for c in pool if c not in used and gold[c]['hook_phase']['consent']=='yes' and pattern.search(text[c])]
            eligible=sorted(eligible,key=lambda c:(words[c],c));positive=rng.choice(eligible[:min(6,len(eligible))]) if eligible else None
            if positive is None:raise ValueError('Missing fitting consent stratum: '+name)
            negative=[c for c in pool if c not in used and c!=positive and gold[c]['hook_phase']['consent']=='no' and gold[c]['subcategory']==gold[positive]['subcategory'] and not (INTEREST.search(text[c]) or APPROVAL.search(text[c]) or CONDITIONAL.search(text[c])) and ELIGIBILITY.search(text[c])]
            ranked=sorted(negative,key=lambda c:similarity(sh[positive],sh[c])-.001*words[c],reverse=True)
            if not ranked:break
            n=rng.choice(ranked[:min(6,len(ranked))]);cons += [positive,n];used.update([positive,n]);strata.append({'automatic_screening_stratum':name,'call_ids':[positive,n]})
        total=sum(words[c] for c in cats+cons)
        if len(cons)==6 and total<=1200:
            bank={'category':[example(c,'category') for c in cats],'consent':[example(c,'consent') for c in cons]}
            return {'examples':bank,'examples_sha256':bank_hash(bank),'seed':seed,'availability_attempt':attempt,'source_words':total,'source_word_cap':1200,'call_ids':cats+cons,'category_pairs':pairs,'consent_pairs':strata,'near_evaluation_fit_calls_excluded':len(near),'selection':'Six category plus six consent full-call examples; released field labels only. Same-topic opposing-label fitting pairs, source-script exclusion at Jaccard >=0.8, English-script short-call screen, deterministic seeded top-ranked choices. Screening tags are not new speech-act gold. No target labels used to select demonstrations.','limits':'Released categories can remain underdetermined under identity redaction; no labels are corrected or synthetic teacher rationales added. The bank is not a population-frequency sample.'}
    raise ValueError('Cannot meet the fixed demonstration word budget')


OBSERVATIONS=obj({'category':array(obj({'turn_index':{'type':'integer','minimum':0},'quote':TEXT,'kind':enum(['identity_claim','program_or_authority_reference','offer','other'],False)})),
 'consent':array(obj({'turn_index':{'type':'integer','minimum':0},'quote':TEXT,'kind':enum(['interest_request','permission_request','transfer_approval_question','ambiguous_confirmation','eligibility_question','callee_agreement','other'],False)})),
 'possible_role_issue_indices':array({'type':'integer','minimum':0})})
EVIDENCE_SCHEMA=obj({'observations':OBSERVATIONS,**copy.deepcopy(OUTPUT_SCHEMA['properties'])})
FIELD_CONTRACT='''The following two banks carry released fitting labels for ONE FIELD ONLY.
Category examples do not label consent; consent examples do not label category.
Their label quotas are not population frequencies. Similar wording/topics alone do not establish category.
A reference to Medicare, subsidy, government benefits or state approval is not itself a claim that the caller is a government agency. Separate offer topic from the claimed identity/affiliation; redacted identities can leave uncertainty.
Examples can have incomplete evidence or imperfect released annotations; do not fabricate a claim to reproduce an example label. Target evidence must come only from the original target transcript.'''
EVIDENCE_CONTRACT='''Before emitting labels, fill observations with short EXACT source substrings and original turn indices (at most eight per list; quotes <=300 characters).
For category, separate self-identification/affiliation claims, program or authority mentions, and an offer. Use the complete call; a government-regulated product or benefit mention alone does not prove impersonation.
For consent, inspect all caller turns for requests for interest, permission to continue contact, conditional invitations, or approval to connect. Conditional invitations such as asking whether the recipient would consider an offer count as interest requests. Eligibility/data questions and a callee's agreement alone do not count as a caller request.
A transfer approval question can convey permission without the word permission. A bare transfer announcement or trailing okay? requires context, not an automatic yes or no rule. Preserve neighboring context; mark consent uncertain when the speech act is ambiguous. Do not change provided speaker roles; flag possible role contamination separately.
A yes consent finding must cite a caller interest/permission/transfer-approval observation. Ambiguous confirmation may support a tentative yes only with consent listed as uncertain. A no finding in the presence of ambiguous confirmation must also retain consent uncertainty. Quotes are observations, not new gold labels or hidden reasoning. Preserve all other task definitions and the original output/evidence bounds.'''


def request(record,reference,profile,condition,legacy,bank,selected=None):
    from tools.run_luna_effort_dev30 import native_request
    if condition not in CORE+STABILITY:raise ValueError('Unknown development condition')
    mode=selected if condition in STABILITY else condition
    if mode not in CORE:raise ValueError('Stability parent must be frozen first')
    wire=add_demonstrations(native_request(record,reference,profile,'context','medium'),record,legacy,'shared_8_examples' if mode=='legacy8' else 'no_examples')
    if mode in CANDIDATES:
        if record['call_id'] in bank['call_ids'] or bank_hash(bank['examples'])!=bank['examples_sha256']:raise ValueError('Demonstration boundary/hash violation')
        q=json.loads(wire['input']);q['field_demonstration_contract']=FIELD_CONTRACT;q['field_demonstrations']=copy.deepcopy(bank['examples'])
        if condition=='selected_reordered':
            for entries in q['field_demonstrations'].values():entries.reverse()
        if mode=='evidence_first':
            q['evidence_first_contract']=EVIDENCE_CONTRACT;wire['text']['format']['schema']=copy.deepcopy(EVIDENCE_SCHEMA)
        wire['input']=json.dumps(q,ensure_ascii=False)
    return wire


def validate(output,record,profile,evidence_first):
    raw=copy.deepcopy(output);observations=raw.pop('observations',None)
    if evidence_first:
        errors=schema_errors(observations,OBSERVATIONS)
        if errors:raise ValueError('Observation schema: '+'; '.join(errors[:5]))
        turns={t['turn_index']:t for t in record['conversation']}
        for field in ['category','consent']:
            if len(observations[field])>8:raise ValueError('Too many observations')
            for entry in observations[field]:
                if entry['turn_index'] not in turns or not entry['quote'] or len(entry['quote'])>300 or entry['quote'] not in turns[entry['turn_index']]['content']:raise ValueError('Observation must quote exact target source')
                if field=='consent' and entry['kind'] in ['interest_request','permission_request','transfer_approval_question','ambiguous_confirmation'] and turns[entry['turn_index']]['role']!='user':raise ValueError('Caller speech act must use a caller turn')
        if not set(observations['possible_role_issue_indices'])<=set(turns):raise ValueError('Role issue indices not in source')
        events=[o for o in observations['consent'] if o['kind'] in ['interest_request','permission_request','transfer_approval_question','ambiguous_confirmation']]
        if raw['labels']['consent']=='yes' and not any(o['turn_index'] in raw['evidence']['consent'] for o in events):raise ValueError('Consent yes must cite a caller request observation')
        if any(o['kind']=='ambiguous_confirmation' for o in events) and 'consent' not in raw['uncertain_fields']:raise ValueError('Ambiguous confirmation must retain consent uncertainty')
    elif observations is not None:raise ValueError('Unexpected observations in the common-schema condition')
    return validate_proposal(raw,record,profile),observations
