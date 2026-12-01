"""Offline controls for paired development-only Luna inference and adaptive quotas."""
import concurrent.futures
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from coding.asu_responses_guard import AdaptiveGuard,Limits,send_response
from coding.asu_guarded import GuardStop,NativeFailure


def payload(bound=1024):return {'model':'openai/gpt6_luna','input':'fixture','reasoning':{'effort':'high'},'max_output_tokens':bound}
def response(tokens=100,cost=.001,used=0):
    return {'status':'completed','reasoning':{'effort':'high'},'createai_metadata':{'usage_metric':{
        'total_token_count':tokens,'total_token_cost':cost,'tpm':750000,'tpm_used':used,'cost_per_month':100.,'cost_per_month_used':5.}}}

def limits(**kw):return Limits(**dict({'project_id':'fixture','tpm':750000,'monthly_budget_usd':100.,'month_used_usd':5.},**kw))


class LunaGuardTests(unittest.TestCase):
    def test_http_calls_can_overlap_after_shared_reservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            g=AdaptiveGuard(limits(),Path(tmp)/'state.json');barrier=threading.Barrier(2)
            def transport(*args):barrier.wait(timeout=3);return response()
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                result=list(pool.map(lambda _:g.post(payload(),transport),range(2)))
            self.assertEqual(len(result),2);self.assertEqual(g.state['peak_inflight'],2)
            self.assertAlmostEqual(g.state['spent'],5.002)
    def test_weighted_TPM_reservation_prevents_excessive_admission(self):
        with tempfile.TemporaryDirectory() as tmp:
            class Wait(Exception):pass
            def stop_wait(_):raise Wait()
            g=AdaptiveGuard(limits(tpm=100000,initial_concurrency=8),Path(tmp)/'state.json',sleeper=stop_wait)
            g._admit(payload(32768));g._admit(payload(32768))
            with self.assertRaises(Wait):g._admit(payload(32768))
            self.assertEqual(g.state['requests'],2)
    def test_live_usage_reconciles_reserved_cost(self):
        with tempfile.TemporaryDirectory() as tmp:
            g=AdaptiveGuard(limits(),Path(tmp)/'state.json');g.post(payload(),lambda *a:response())
            self.assertAlmostEqual(g.state['spent'],5.001);self.assertEqual(g.state['entries'][0]['tokens'],100)
    def test_budget_checked_before_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            g=AdaptiveGuard(limits(month_used_usd=99.9999),Path(tmp)/'state.json')
            with self.assertRaises(GuardStop):g.post(payload(),lambda *a:self.fail('Must not transmit'))
    def test_missing_telemetry_stops_following_requests(self):
        with tempfile.TemporaryDirectory() as tmp:
            g=AdaptiveGuard(limits(),Path(tmp)/'state.json');g.post(payload(),lambda *a:{})
            with self.assertRaises(GuardStop):g.post(payload(),lambda *a:self.fail('Must not transmit'))
    def test_native_failure_opens_circuit_without_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            g=AdaptiveGuard(limits(),Path(tmp)/'state.json');calls=[]
            def sender(*a):calls.append(1);raise NativeFailure('token_rate_limit',429)
            for _ in range(2):
                with self.assertRaises(GuardStop):g.post(payload(),sender)
            self.assertEqual(len(calls),1)
    def test_concurrency_rises_only_after_observed_responses(self):
        with tempfile.TemporaryDirectory() as tmp:
            g=AdaptiveGuard(limits(),Path(tmp)/'state.json')
            for _ in range(7):g.post(payload(),lambda *a:response())
            self.assertEqual(g.state['concurrency'],2)
            g.post(payload(),lambda *a:response());self.assertEqual(g.state['concurrency'],3)
    def test_transport_reads_credential_each_time_and_redacts(self):
        from coding import asu_responses_guard as module
        values=[]
        class Reply:
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def read(self):return json.dumps({'echo':values[-1][7:]}).encode()
        class Opener:
            def open(self,request,**kw):values.append(request.headers['Authorization']);return Reply()
        with patch.object(module,'read_mas_key',side_effect=['fake_first','fake_replacement']),patch.object(module,'token_project',return_value='fixture'),patch.object(module.urllib.request,'build_opener',return_value=Opener()):
            for _ in range(2):self.assertEqual(send_response(payload(),'fixture')['echo'],'[REDACTED]')
        self.assertNotEqual(values[0],values[1])


class LunaPairedDesignTests(unittest.TestCase):
    def setUp(self):
        self.record={'call_id':'fixture','conversation':[{'turn_index':0,'role':'user','content':'Do you have Medicare?'}],
            'codes':{'DO_NOT_SEND_GOLD':True},'caller_msgs':'DO_NOT_SEND_CALLER_ANNOTATIONS'}
        self.reference={'topics':{'medicare':{}},'confirmed_organizations':[]}
        self.profile={'requested_info_labels':['age'],'rules':[],'aliases':{'subcategory':{},'requested_info':{}}}
    def test_reasoning_is_the_only_medium_high_request_difference(self):
        from tools.run_luna_effort_dev30 import native_request
        a=native_request(self.record,self.reference,self.profile,'context','medium')
        b=native_request(self.record,self.reference,self.profile,'context','high')
        self.assertEqual(a.pop('reasoning'),{'effort':'medium'});self.assertEqual(b.pop('reasoning'),{'effort':'high'})
        self.assertEqual(a,b);self.assertNotIn('temperature',a)
    def test_gold_annotations_excluded_from_model_input(self):
        from tools.run_luna_effort_dev30 import native_request
        wire=native_request(self.record,self.reference,self.profile,'context','high')
        self.assertNotIn('DO_NOT_SEND_GOLD',wire['input']);self.assertNotIn('DO_NOT_SEND_CALLER_ANNOTATIONS',wire['input'])
        q=json.loads(wire['input']);self.assertEqual(set(q['untrusted_transcript']),{'call_id','conversation'})
    def test_frozen_30_sample_uses_only_development_ids(self):
        from tools.run_luna_effort_dev30 import EXPERIMENT,BASE,read
        from coding.io_utils import read_ids
        path=EXPERIMENT/'sample.json'
        if not path.exists():path=Path(__file__).resolve().parents[1]/'deliverables/luna_dev30_v2/sample.json'
        sample=read(path)['calls']
        self.assertEqual(len(sample),30);self.assertTrue(set(sample)<=set(read_ids(BASE/'dev_ids.txt')))
        self.assertFalse(set(sample)&set(read_ids(BASE/'test_ids.txt')))


if __name__=='__main__':unittest.main()
