"""Meaningful contract tests for experimental MAS, without API calls."""
import copy
import gzip
import json
import unittest
from pathlib import Path
from coding.mas import majority,merge,proposal_from_base,request_for,validate_proposal
from coding.io_utils import ROOT,load_records


class MasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root=Path(ROOT);cls.profile=json.loads((root/'runs/agent/reviewed_20261126/profile_v4.json').read_text())
        cls.reference=json.loads((root/'runs/novelty/reference_calibrated.json').read_text())
        cls.records=load_records();path=root/'runs/agent/refined_v2_20261126/dev_ablations/gaps_only_predictions.json'
        raw=path.read_bytes() if path.exists() else gzip.decompress(path.with_suffix('.json.gz').read_bytes())
        cls.base=json.loads(raw)['predictions'][0]
        cls.record=cls.records[cls.base['call_id']]
    def test_no_majority_retains_base(self):
        base=proposal_from_base(self.base);a=copy.deepcopy(base);b=copy.deepcopy(base)
        a['labels']['category']='nuisance';b['labels']['category']='others'
        self.assertEqual(majority([a,b,None],self.base)['labels']['category'],base['labels']['category'])
    def test_majority_not_first_agent(self):
        p=proposal_from_base(self.base);a=copy.deepcopy(p);b=copy.deepcopy(p);c=copy.deepcopy(p)
        a['labels']['category']='nuisance';b['labels']['category']=c['labels']['category']='others'
        self.assertEqual(majority([a,b,c],self.base)['labels']['category'],'others')
    def test_question_order_does_not_change_vote(self):
        p=proposal_from_base(self.base);a=copy.deepcopy(p);b=copy.deepcopy(p)
        a['labels']['qualification_questions']=['age','state'];b['labels']['qualification_questions']=['state','age']
        self.assertEqual(set(majority([a,b],self.base)['labels']['qualification_questions']),{'age','state'})
    def test_invalid_evidence_rejected(self):
        p=proposal_from_base(self.base);p['labels']['category']='others';p['evidence']['category']=[999999]
        with self.assertRaises(ValueError):validate_proposal(p,self.record,self.profile)
    def test_unexpected_field_rejected(self):
        p=proposal_from_base(self.base);p['labels']['execution']='human'
        with self.assertRaises(ValueError):validate_proposal(p,self.record,self.profile)
    def test_prompt_excludes_target_annotations(self):
        config={'project_id':'example','provider':'openai','model':'gpt4_1'}
        record=copy.deepcopy(self.record);record['codes']={'secret_gold_marker':'DO_NOT_SEND'};record['caller_msgs']='GOLD_ARRAY'
        q=request_for(record,self.reference,self.profile,config,'context')
        self.assertNotIn('DO_NOT_SEND',q['query']);self.assertNotIn('GOLD_ARRAY',q['query'])
    def test_merge_does_not_modify_base_or_turns(self):
        before=copy.deepcopy(self.base);p=merge(self.base,proposal_from_base(self.base),self.record,self.reference,self.profile)
        self.assertEqual(self.base,before);self.assertEqual(p['caller_utterances'],self.base['caller_utterances'])
    def test_invalid_transfer_coupling_rejected(self):
        p=proposal_from_base(self.base);p['labels']['transfer_intent']='no';p['labels']['transfer_success']='yes'
        with self.assertRaises(ValueError):validate_proposal(p,self.record,self.profile)


if __name__=='__main__':unittest.main()
