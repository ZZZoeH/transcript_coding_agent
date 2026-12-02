"""Offline safeguards for a shared-budget, matched medium-only test study."""
import concurrent.futures
import json
import tempfile
import threading
import unittest
from pathlib import Path
from coding.asu_medium_test_guard import MediumTestGuard
from coding.asu_responses_guard import Limits
from coding.asu_guarded import GuardStop
from tools.run_medium_test import native_request,parse_output,MODELS
from tools.run_luna_effort_dev30 import native_request as luna_request
from tools.run_sol_effort_dev30 import native_request as sol_request

PRICES={'openai/gpt6_luna':{'input':.2,'output':1.},'openai/gpt6_sol':{'input':2.,'output':10.}}
def wire(model='luna',bound=32768):return {'model':MODELS[model],'input':'fixture','reasoning':{'effort':'medium'},'max_output_tokens':bound}
def response(cost=.001):return {'createai_metadata':{'usage_metric':{'total_token_count':100,'total_token_cost':cost,'tpm':750000,'tpm_used':0,'cost_per_month':100.,'cost_per_month_used':0.}}}


class SharedMediumGuardTests(unittest.TestCase):
    def guard(self,path,**kw):
        return MediumTestGuard(Limits('fixture',kw.pop('tpm',750000),100.,kw.pop('spent',0.)),path,PRICES,**kw)
    def test_sol_reserves_sol_prices_not_luna_default(self):
        with tempfile.TemporaryDirectory() as t:
            g=self.guard(Path(t)/'state.json');request=wire('sol');tokens,usd=g.estimate(request)
            self.assertAlmostEqual(usd,((tokens-32768)*2.+32768*10.)/1e6)
            self.assertGreater(usd,.32768)
    def test_model_requests_share_one_TPM_reservation_pool(self):
        with tempfile.TemporaryDirectory() as t:
            class Wait(Exception):pass
            def wait(_):raise Wait()
            g=self.guard(Path(t)/'state.json',tpm=100000,sleeper=wait)
            g._admit(wire('luna'));g._admit(wire('sol'))
            with self.assertRaises(Wait):g._admit(wire('luna'))
            self.assertEqual(g.state['requests'],2)
    def test_budget_blocks_expensive_model_before_transmission(self):
        with tempfile.TemporaryDirectory() as t:
            g=self.guard(Path(t)/'state.json',spent=99.8)
            with self.assertRaises(GuardStop):g.post(wire('sol'),lambda *a:self.fail('Must not transmit'))
    def test_high_and_unknown_model_are_rejected_before_transmission(self):
        with tempfile.TemporaryDirectory() as t:
            g=self.guard(Path(t)/'state.json')
            for bad in [{**wire(),'reasoning':{'effort':'high'}},{**wire(),'model':'unapproved'}]:
                with self.assertRaises(GuardStop):g.post(bad,lambda *a:self.fail('Must not transmit'))
            self.assertEqual(g.state['requests'],0)
    def test_actual_costs_reconcile_in_shared_ledger(self):
        with tempfile.TemporaryDirectory() as t:
            g=self.guard(Path(t)/'state.json');g.post(wire('luna'),lambda *a:response(.001));g.post(wire('sol'),lambda *a:response(.01))
            self.assertAlmostEqual(g.state['spent'],.011);self.assertEqual(g.state['completed'],2)
    def test_changed_prices_refuse_resume(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/'state.json';self.guard(path)
            with self.assertRaises(GuardStop):MediumTestGuard(Limits('fixture',750000,100.,0.),path,{**PRICES,'unapproved':{'input':1.,'output':2.}})


class MediumTestRequestTests(unittest.TestCase):
    def test_request_matches_each_development_protocol(self):
        record={'call_id':'fixture','conversation':[{'role':'user','turn_index':0,'content':'Do you have Medicare?'}],'codes':{'SECRET_GOLD':'DO_NOT_SEND'}}
        reference={'topics':{'medicare':{}},'confirmed_organizations':[]}
        profile={'requested_info_labels':['age'],'rules':[],'aliases':{'subcategory':{},'requested_info':{}}}
        for model,old in [('luna',luna_request),('sol',sol_request)]:
            for role in ['context','sequence','evidence']:
                request=native_request(record,reference,profile,role,model)
                self.assertEqual(request,old(record,reference,profile,role,'medium'))
                self.assertNotIn('DO_NOT_SEND',request['input']);self.assertNotIn('fitting_examples',json.loads(request['input']))
            peers=[{'fixture':'fallible proposal'}]
            self.assertEqual(native_request(record,reference,profile,'evidence',model,peers),old(record,reference,profile,'evidence','medium',peers))
    def test_returned_model_and_effort_must_match(self):
        for raw in [{'model':MODELS['sol'],'reasoning':{'effort':'medium'}},{'model':MODELS['luna'],'reasoning':{'effort':'high'}}]:
            with self.assertRaises(GuardStop):parse_output(raw,'luna')
    def test_response_message_text_is_parsed(self):
        raw={'model':MODELS['luna'],'reasoning':{'effort':'medium'},'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':'{"fixture":true}'}]}]}
        self.assertEqual(parse_output(raw,'luna'),{'fixture':True})


if __name__=='__main__':unittest.main()
