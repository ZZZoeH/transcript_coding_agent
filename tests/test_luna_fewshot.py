"""Leakage boundaries and identical-demo controls for the Luna development study."""
import copy
import json
import unittest
from coding.fewshot_call_examples import build_bank,bank_hash
from tools.run_luna_fewshot_dev80 import native_request


def record(cid,category='telemarketing',consent='no'):
    return {'call_id':cid,'conversation':[{'turn_index':i,'role':'user' if i%2==0 else 'assistant','content':'This is a synthetic development fixture with enough words to preserve complete context.'} for i in range(6)],
        'codes':{'category':category,'hook_phase':{'consent':consent},'secret_gold_marker':'DO_NOT_SEND_TARGET_GOLD'}}


def fixtures():
    records={};i=0
    for category,consent in [('telemarketing','no'),('telemarketing','yes'),('vishing_gov','no'),('vishing_gov','yes'),('vishing_co','no')]:
        for _ in range(3):
            cid='fitting_'+str(i);records[cid]=record(cid,category,consent);i+=1
    fit=list(records);records['target']=record('target');records['test_fixture']=record('test_fixture')
    profile={'fit_call_ids':fit,'excluded_case_call_ids':[],'requested_info_labels':['age'],'rules':[],'aliases':{'subcategory':{},'requested_info':{}}}
    return records,profile


class SharedFewShotTests(unittest.TestCase):
    def setUp(self):
        self.records,self.profile=fixtures();self.bank=build_bank(self.records,self.profile,['target'],['test_fixture'])
        self.reference={'topics':{'medicare':{}},'confirmed_organizations':[]}
    def test_eight_unique_demos_are_existing_labels_and_disjoint(self):
        self.assertEqual(len(self.bank['call_ids']),8);self.assertEqual(len(set(self.bank['call_ids'])),8)
        self.assertTrue(set(self.bank['call_ids'])<=set(self.profile['fit_call_ids']))
        self.assertFalse(set(self.bank['call_ids'])&{'target','test_fixture'})
        for e in self.bank['examples']:
            source=self.records[e['demonstration_id']]
            self.assertEqual(e['input']['conversation'],source['conversation'])
            self.assertEqual(e['released_labels'],{'category':source['codes']['category'],'consent':source['codes']['hook_phase']['consent']})
    def test_selection_is_deterministic(self):
        self.assertEqual(self.bank,build_bank(self.records,self.profile,['target'],['test_fixture']))
    def test_leaking_fitting_pool_is_rejected(self):
        with self.assertRaises(ValueError):build_bank(self.records,self.profile,[self.profile['fit_call_ids'][0]],['test_fixture'])
        with self.assertRaises(ValueError):build_bank(self.records,self.profile,['target'],[self.profile['fit_call_ids'][0]])
    def test_only_demo_list_changes_between_conditions(self):
        a=native_request(self.records['target'],self.reference,self.profile,'context','no_examples',self.bank)
        b=native_request(self.records['target'],self.reference,self.profile,'context','shared_8_examples',self.bank)
        qa=json.loads(a.pop('input'));qb=json.loads(b.pop('input'))
        self.assertEqual(qa.pop('category_consent_demonstrations'),[]);self.assertEqual(qb.pop('category_consent_demonstrations'),self.bank['examples'])
        self.assertEqual(qa,qb);self.assertEqual(a,b)
        self.assertEqual(a['reasoning']['effort'],'medium');self.assertEqual(a['model'],'openai/gpt6_luna')
    def test_every_independent_role_and_judge_gets_same_bank(self):
        for role,peers in [('context',None),('sequence',None),('evidence',None),('evidence',[{'fixture':'fallible peer'}])]:
            wire=native_request(self.records['target'],self.reference,self.profile,role,'shared_8_examples',self.bank,peers)
            q=json.loads(wire['input']);self.assertEqual(q['category_consent_demonstrations'],self.bank['examples'])
            self.assertNotIn('DO_NOT_SEND_TARGET_GOLD',wire['input']);self.assertEqual(set(q['untrusted_transcript']),{'call_id','conversation'})
    def test_target_cannot_be_its_own_demonstration(self):
        cid=self.bank['call_ids'][0]
        with self.assertRaises(ValueError):native_request(self.records[cid],self.reference,self.profile,'context','shared_8_examples',self.bank)
    def test_changed_demo_labels_fail_hash_check(self):
        bank=copy.deepcopy(self.bank);bank['examples'][0]['released_labels']['consent']='tampered'
        with self.assertRaises(ValueError):native_request(self.records['target'],self.reference,self.profile,'context','shared_8_examples',bank)
    def test_request_building_does_not_mutate_shared_bank(self):
        before=copy.deepcopy(self.bank)
        native_request(self.records['target'],self.reference,self.profile,'context','shared_8_examples',self.bank)
        self.assertEqual(before,self.bank)


if __name__=='__main__':unittest.main()
