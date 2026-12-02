"""Offline tests of project-wide rate/budget admission and non-retryable errors."""
import dataclasses
import tempfile
import unittest
from coding.asu_guarded import Policy,ProjectGuard,GuardStop,NativeFailure,classify_error


class Clock:
    def __init__(self):self.t=1000.0;self.waited=[]
    def now(self):return self.t
    def sleep(self,s):self.waited.append(s);self.t+=s


def policy(**kwargs):
    return Policy(**dict({'project_id':'fixture_project','tpm':100000,'monthly_budget_usd':100,
        'month_used_usd':0,'maximum_output_tokens':100,'input_usd_per_million':2,
        'output_usd_per_million':8,'limits_confirmed':True,'minimum_interval_seconds':3},**kwargs))


def response(tpm=100000,used=0,cost=0.001,spent=0.001):
    return {'response':{'response':{'status':'ok'},'metadata':{'usage_metric':{
        'total_token_count':100,'total_token_cost':cost,'tpm':tpm,'tpm_used':used,
        'cost_per_month':100,'cost_per_month_used':spent}}}}


class GuardTests(unittest.TestCase):
    def test_unconfirmed_limits_rejected(self):
        with self.assertRaises(ValueError):policy(limits_confirmed=False)
    def test_budget_rejected_before_transport(self):
        with tempfile.TemporaryDirectory() as d:
            g=ProjectGuard(policy(month_used_usd=99.996026),d);calls=[]
            with self.assertRaises(GuardStop):g.post({'project_id':'fixture_project'},'mock',transport=lambda *a:calls.append(a))
            self.assertEqual(calls,[])
    def test_project_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            g=ProjectGuard(policy(),d)
            with self.assertRaises(GuardStop):g.post({'project_id':'different_project'},'mock')
    def test_shared_pacing_across_instances(self):
        with tempfile.TemporaryDirectory() as d:
            c=Clock();a=ProjectGuard(policy(),d,c.now,c.sleep);b=ProjectGuard(policy(),d,c.now,c.sleep);calls=[]
            def sender(*args):calls.append(c.now());return response()
            a.post({'project_id':'fixture_project'},'mock',transport=sender);b.post({'project_id':'fixture_project'},'mock',transport=sender)
            self.assertGreaterEqual(calls[1]-calls[0],3)
    def test_provider_token_pressure_causes_wait(self):
        with tempfile.TemporaryDirectory() as d:
            c=Clock();g=ProjectGuard(policy(),d,c.now,c.sleep)
            g.post({'project_id':'fixture_project'},'mock',transport=lambda *a:response(used=99000))
            g.post({'project_id':'fixture_project'},'mock',transport=lambda *a:response())
            self.assertGreaterEqual(sum(c.waited),61)
    def test_monthly_budget_error_opens_circuit_without_retry(self):
        with tempfile.TemporaryDirectory() as d:
            g=ProjectGuard(policy(),d);calls=[]
            def sender(*a):calls.append(1);raise NativeFailure('monthly_budget',500)
            for _ in range(2):
                with self.assertRaises(GuardStop):g.post({'project_id':'fixture_project'},'mock',transport=sender)
            self.assertEqual(len(calls),1)
    def test_missing_usage_halts_next_request(self):
        with tempfile.TemporaryDirectory() as d:
            g=ProjectGuard(policy(),d);g.post({'project_id':'fixture_project'},'mock',transport=lambda *a:{'response':{'response':{}}})
            with self.assertRaises(GuardStop):g.post({'project_id':'fixture_project'},'mock',transport=lambda *a:response())
    def test_native_error_distinguishes_budget_from_tpm(self):
        self.assertEqual(classify_error(500,{'error_type':'rate_limit','message':'Project exhausted monthly budget'}),'monthly_budget')
        self.assertEqual(classify_error(500,{'error_type':'rate_limit','message':'Temporarily exceeded tokens-per-minute limit'}),'token_rate_limit')
    def test_large_request_not_sent(self):
        with tempfile.TemporaryDirectory() as d:
            g=ProjectGuard(policy(tpm=1000),d)
            with self.assertRaises(GuardStop):g.post({'project_id':'fixture_project','query':'large'*1000},'mock')


class RecoveryGuardTests(unittest.TestCase):
    def test_additional_budget_is_independent_of_monthly_cap(self):
        with tempfile.TemporaryDirectory() as d:
            g=ProjectGuard(policy(maximum_additional_usd=.0001),d)
            with self.assertRaises(GuardStop):g.post({'project_id':'fixture_project'},'mock')
    def test_nonfinite_policy_rejected(self):
        for kwargs in [{'maximum_additional_usd':float('nan')},{'monthly_budget_usd':float('inf')}]:
            with self.assertRaises(ValueError):policy(**kwargs)
    def test_nonfinite_telemetry_opens_circuit(self):
        with tempfile.TemporaryDirectory() as d:
            g=ProjectGuard(policy(),d);r=response();r['response']['metadata']['usage_metric']['cost_per_month_used']=float('nan')
            g.post({'project_id':'fixture_project'},'mock',transport=lambda *a:r)
            with self.assertRaises(GuardStop):g.post({'project_id':'fixture_project'},'mock')
    def test_credential_reread_for_every_transmission_and_redacted(self):
        import base64,json
        from pathlib import Path
        from unittest.mock import patch
        from coding import asu_guarded as module
        def token(tag):
            part=base64.urlsafe_b64encode(json.dumps({'project_id':'fixture_project','tag':tag}).encode()).decode().rstrip('=')
            return 'example.'+part+'.not_a_real_signature'
        headers=[]
        class Reply:
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def read(self):return json.dumps({'echo':headers[-1][7:]}).encode()
        class Opener:
            def open(self,request,**kwargs):headers.append(request.headers['Authorization']);return Reply()
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'fixture.text'
            with patch.object(module,'MAS_KEY_FILE',path),patch.object(module.urllib.request,'build_opener',return_value=Opener()):
                for tag in ['first','replacement']:
                    path.write_text(token(tag));out=module.send_once({'project_id':'fixture_project'},'https://api-main.aiml.asu.edu/query')
                    self.assertEqual(out['echo'],'[REDACTED]')
            self.assertNotEqual(headers[0],headers[1])
    def test_token_project_mismatch_sends_nothing(self):
        from unittest.mock import patch
        from coding import asu_guarded as module
        with patch.object(module,'read_mas_key',return_value='unused'),patch.object(module,'token_project',return_value='other'),patch.object(module.urllib.request,'build_opener') as opener:
            with self.assertRaises(GuardStop):module.send_once({'project_id':'fixture_project'},'https://api-main.aiml.asu.edu/query')
            opener.assert_not_called()


class AvailableBudgetTests(unittest.TestCase):
    def test_full_available_monthly_budget_allowed_with_preflight_reservation(self):
        with tempfile.TemporaryDirectory() as d:
            g=ProjectGuard(policy(month_used_usd=95.,budget_fraction=1.),d)
            result=g.post({'project_id':'fixture_project'},'mock',transport=lambda *a:response(spent=95.))
            self.assertIn('response',result)
    def test_budget_fraction_above_one_rejected(self):
        with self.assertRaises(ValueError):policy(budget_fraction=1.01)


if __name__=='__main__':unittest.main()
