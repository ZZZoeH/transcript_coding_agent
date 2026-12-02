"""Leakage and evidence contracts for development-only ablations; no paid inference."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from coding.fewshot_call_examples import build_bank,bank_hash
from coding.dev240_study import request,validate,script_shingles,similarity
from coding.dev240_selection import choose_parent
from tests.test_luna_fewshot import fixtures


class Development240ContractTests(unittest.TestCase):
    def setUp(self):
        self.records,self.profile=fixtures();self.target=self.records['target'];self.reference={'topics':{},'confirmed_organizations':[]}
        self.legacy=build_bank(self.records,self.profile,['target'],['test_fixture']);examples={'category':[self.legacy['examples'][0]],'consent':[self.legacy['examples'][1]]}
        self.bank={'examples':examples,'examples_sha256':bank_hash(examples),'call_ids':[e['demonstration_id'] for entries in examples.values() for e in entries]}
    def wire(self,condition,selected=None):return request(self.target,self.reference,self.profile,condition,self.legacy,self.bank,selected)
    def output(self):
        labels={'category':'telemarketing','subcategory':None,'consent':'no','transfer_intent':'no','transfer_success':None,'name_disclosure':'none','qualification_questions':[],'qualification_outcome':None}
        return {'labels':labels,'evidence':{k:([0] if v is not None and v!=[] else []) for k,v in labels.items()},'uncertain_fields':[],'rationale':'Synthetic contract fixture.',
            'observations':{'category':[{'turn_index':0,'quote':'This is a synthetic','kind':'offer'}],'consent':[],'possible_role_issue_indices':[]}}
    def test_legacy_controls_differ_only_in_example_list(self):
        a=self.wire('no_examples');b=self.wire('legacy8');qa=json.loads(a.pop('input'));qb=json.loads(b.pop('input'))
        self.assertEqual(qa.pop('category_consent_demonstrations'),[]);self.assertEqual(qb.pop('category_consent_demonstrations'),self.legacy['examples']);self.assertEqual(qa,qb);self.assertEqual(a,b)
    def test_field_bank_does_not_send_target_gold_or_mutate_bank(self):
        before=copy.deepcopy(self.bank);wire=self.wire('contrastive');q=json.loads(wire['input'])
        self.assertNotIn('DO_NOT_SEND_TARGET_GOLD',wire['input']);self.assertEqual(q['field_demonstrations'],self.bank['examples']);self.assertEqual(self.bank,before)
        self.assertEqual(wire['reasoning']['effort'],'medium');self.assertNotIn('temperature',wire)
    def test_source_quotes_must_match_exact_target(self):
        o=self.output();validate(o,self.target,self.profile,True);o['observations']['category'][0]['quote']='Invented quote'
        with self.assertRaisesRegex(ValueError,'exact target'):validate(o,self.target,self.profile,True)
    def test_callee_agreement_cannot_supply_caller_permission(self):
        o=self.output();o['labels']['consent']='yes';o['evidence']['consent']=[1];o['observations']['consent']=[{'turn_index':1,'quote':'This is a synthetic','kind':'permission_request'}]
        with self.assertRaisesRegex(ValueError,'caller turn'):validate(o,self.target,self.profile,True)
    def test_yes_needs_request_observation_and_ambiguity_is_visible(self):
        o=self.output();o['labels']['consent']='yes'
        with self.assertRaisesRegex(ValueError,'caller request observation'):validate(o,self.target,self.profile,True)
        o['observations']['consent']=[{'turn_index':0,'quote':'This is a synthetic','kind':'ambiguous_confirmation'}]
        with self.assertRaisesRegex(ValueError,'uncertainty'):validate(o,self.target,self.profile,True)
        o['uncertain_fields']=['consent'];validate(o,self.target,self.profile,True)
    def test_stability_uses_frozen_parent_and_keeps_target_source(self):
        a=self.wire('evidence_first');b=self.wire('selected_reordered','evidence_first');qa=json.loads(a['input']);qb=json.loads(b['input']);self.assertEqual(qa['untrusted_transcript'],qb['untrusted_transcript']);self.assertEqual(a['text'],b['text'])
        self.assertIn('observations',a['text']['format']['schema']['properties'])
        with self.assertRaises(ValueError):self.wire('selected_reordered')
    def test_normalized_identical_caller_scripts_are_grouped(self):
        a={'conversation':[{'role':'user','content':'A caller quotes the rate 100 for this offer to the home owner'}]};b={'conversation':[{'role':'user','content':'A caller quotes the rate 200 for this offer to the home owner'}]}
        self.assertEqual(similarity(script_shingles(a),script_shingles(b)),1.)
    def test_selection_does_not_access_validation_gold(self):
        records={k:self.records['target'].copy() for k in ['s1','s2']}
        records['s1']['codes']={'category':'telemarketing','hook_phase':{'consent':'yes'}};records['s2']['codes']={'category':'vishing_co','hook_phase':{'consent':'no'}}
        with tempfile.TemporaryDirectory() as folder:
            e=Path(folder);(e/'design.json').write_text(json.dumps({'call_ids':['s1','s2','validation_gold_unavailable'],'selection_rule':'Synthetic selection fixture'}));(e/'manifest.json').write_text(json.dumps({'status':'core_complete'}));(e/'split.json').write_text(json.dumps({'selection':['s1','s2'],'validation':['validation_gold_unavailable']}))
            for cond in ['no_examples','legacy8','contrastive','evidence_first']:
                rows=[]
                for c,cat in [('s1','telemarketing'),('s2','vishing_co'),('validation_gold_unavailable','telemarketing')]:rows.append({'call_id':c,'status':'accepted','output':{'labels':{'category':cat,'consent':'yes' if c=='s1' and cond=='contrastive' else 'no'}}})
                p=e/'conditions'/cond;p.mkdir(parents=True);(p/'outputs.json').write_text(json.dumps({'outputs':rows}))
            with patch('coding.dev240_selection.load_records',return_value=records):result=choose_parent(e)
            self.assertEqual(result['parent'],'contrastive');self.assertTrue(result['eligible_improvement']);self.assertFalse(result['validation_performance_accessed'])


if __name__=='__main__':unittest.main()
