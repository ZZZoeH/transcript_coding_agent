"""Protocol parity and analysis boundaries for the frozen test extension; no API calls."""
import json
import unittest
from unittest.mock import patch
from tests.test_luna_fewshot import fixtures
from coding.fewshot_call_examples import build_bank
from tools.run_luna_fewshot_dev80 import native_request as development_request
from tools.run_luna_fewshot_test import native_request as test_request,CONDITIONS,ARMS
from tools.summarize_luna_fewshot_test import text_overlap,main


class FewShotTestProtocolTests(unittest.TestCase):
    def test_test_requests_exactly_reuse_development_contract_for_every_role(self):
        records,profile=fixtures();bank=build_bank(records,profile,['target'],['test_fixture']);reference={'topics':{},'confirmed_organizations':[]}
        for role,peers in [('context',None),('sequence',None),('evidence',None),('evidence',[{'fixture':'peer hypothesis'}])]:
            args=(records['test_fixture'],reference,profile,role,'shared_8_examples',bank,peers)
            wire=test_request(*args)
            self.assertEqual(wire,development_request(*args))
            self.assertNotIn('DO_NOT_SEND_TARGET_GOLD',wire['input'])
            self.assertEqual(json.loads(wire['input'])['category_consent_demonstrations'],bank['examples'])
        self.assertEqual(CONDITIONS,{'shared_8_examples':'openai/gpt6_luna'})
        self.assertEqual(ARMS,{'single':['a'],'MAS':['a','b','judge'],'vote3':['a','b','c']})
    def test_caller_overlap_uses_user_role_and_not_callee(self):
        records={
            'fit':{'conversation':[{'role':'user','content':'Same CALLER script'},{'role':'assistant','content':'Different answer'}]},
            'eval':{'conversation':[{'role':'user','content':' same caller  SCRIPT '},{'role':'assistant','content':'Another answer'}]}}
        result=text_overlap({'call_ids':['fit']},records,['eval'])
        self.assertEqual(result['full_two_speaker_normalized_exact_matches'],[])
        self.assertEqual(result['caller_only_normalized_exact_matches'],[{'demonstration_id':'fit','test_call_id':'eval'}])
    def test_no_scores_for_incomplete_test_batch(self):
        with patch('tools.summarize_luna_fewshot_test.design',return_value={}),patch('tools.summarize_luna_fewshot_test.read',return_value={'status':'running'}):
            with self.assertRaisesRegex(ValueError,'Complete all 583'):main()


if __name__=='__main__':unittest.main()
