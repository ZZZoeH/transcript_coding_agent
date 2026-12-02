"""Token-aware adaptive ASU Responses dispatch; one exclusive study process."""
import dataclasses
import json
import math
import threading
import time
import urllib.error
import urllib.request
import urllib.parse
import uuid
from pathlib import Path
from .asu_api import ALLOWED_HOSTS,NoRedirect
from .asu_guarded import GuardStop,NativeFailure,read_mas_key,token_project,classify_error,_redact

ENDPOINT='https://api-main.aiml.asu.edu/v1/responses'


def send_response(payload,project_id,timeout=300):
    """One transmission; reread the key immediately before constructing its headers."""
    u=urllib.parse.urlsplit(ENDPOINT)
    if u.scheme!='https' or u.hostname not in ALLOWED_HOSTS:raise GuardStop('Unapproved ASU endpoint')
    body=json.dumps(payload,allow_nan=False).encode()
    credential=read_mas_key()
    if token_project(credential)!=project_id:raise GuardStop('MAS credential project mismatch')
    req=urllib.request.Request(ENDPOINT,data=body,headers={'Authorization':'Bearer '+credential,
        'Content-Type':'application/json','project_id':project_id,'enable_history':'false','enable_search':'false'},method='POST')
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=timeout) as response:
            raw=response.read().replace(credential.encode(),b'[REDACTED]')
        try:data=_redact(json.loads(raw),credential)
        except (ValueError,UnicodeError):raise NativeFailure('invalid_response',200) from None
        if not isinstance(data,dict):raise NativeFailure('invalid_response',200)
        if data.get('error'):
            e=data['error'];raise NativeFailure(classify_error(200,e if isinstance(e,dict) else {}),200)
        return data
    except urllib.error.HTTPError as error:
        status=error.code
        try:data=json.loads(error.read().replace(credential.encode(),b'[REDACTED]'))
        except (ValueError,UnicodeError):data={}
        error.close()
        if isinstance(data.get('error'),dict):data=data['error']
        raise NativeFailure(classify_error(status,data),status) from None
    except (urllib.error.URLError,TimeoutError,ConnectionError,OSError):raise NativeFailure('network_failure',0) from None


@dataclasses.dataclass(frozen=True)
class Limits:
    project_id:str
    tpm:int
    monthly_budget_usd:float
    month_used_usd:float
    input_price:float=.2
    output_price:float=1.
    target_fraction:float=.85
    initial_concurrency:int=2
    max_concurrency:int=8


class AdaptiveGuard:
    def __init__(self,limits,state_path,clock=time.time,sleeper=time.sleep):
        if not (0<limits.target_fraction<1) or limits.initial_concurrency<1 or limits.max_concurrency<limits.initial_concurrency:
            raise ValueError('Invalid guard limits')
        self.limits=limits;self.path=Path(state_path);self.clock=clock;self.sleep=sleeper;self.lock=threading.Lock()
        self.state={'project_id':limits.project_id,'tpm':limits.tpm,'budget':limits.monthly_budget_usd,'spent':limits.month_used_usd,
            'base_spent':limits.month_used_usd,'recorded_request_cost':0.,'entries':[],'observations':[],'blocked':None,'concurrency':limits.initial_concurrency,'completed':0,
            'events':[{'time':clock(),'concurrency':limits.initial_concurrency,'reason':'Conservative start'}],
            'peak_inflight':0,'peak_admitted_tokens':0,'peak_provider_tokens':0,'HTTP_errors':0,'requests':0}
        if self.path.exists():
            self.state=json.loads(self.path.read_text())
            if any(e['status']=='inflight' for e in self.state['entries']):
                raise GuardStop('Unresolved in-flight reservations from an interrupted process; review before recovery')
        self._save()

    def _save(self):
        self.path.parent.mkdir(parents=True,exist_ok=True);tmp=self.path.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.state,indent=2));tmp.replace(self.path)

    def estimate(self,payload):
        n=payload.get('max_output_tokens')
        if type(n) is not int or not(1<=n<=128000):raise GuardStop('Explicit valid completion bound required')
        i=len(json.dumps(payload,ensure_ascii=False).encode())+4096
        return i+n,(i*self.limits.input_price+n*self.limits.output_price)/1e6

    def _admit(self,payload):
        tokens,usd=self.estimate(payload)
        while True:
            with self.lock:
                s=self.state;now=self.clock()
                if s['blocked']:raise GuardStop('Project circuit open: '+s['blocked'])
                s['entries']=[e for e in s['entries'] if e['status']=='inflight' or now-e['time']<61]
                s['observations']=[e for e in s['observations'] if now-e['time']<61]
                pending=[e for e in s['entries'] if e['status']=='inflight']
                pending_tokens=sum(e['tokens'] for e in pending)
                used=max(sum(e['tokens'] for e in s['entries']),max([e['tokens'] for e in s['observations']] or [0])+pending_tokens)
                cap=s['tpm']*self.limits.target_fraction
                if tokens>cap:raise GuardStop('One request exceeds safe TPM capacity')
                if s['spent']+usd>s['budget']:
                    s['blocked']='monthly_budget_reservation';self._save();raise GuardStop('Insufficient remaining project budget for this bounded request')
                if len(pending)<s['concurrency'] and used+tokens<=cap:
                    e={'id':uuid.uuid4().hex,'status':'inflight','time':now,'tokens':tokens,'reserved_usd':usd}
                    s['entries'].append(e);s['spent']+=usd;s['requests']+=1
                    s['peak_inflight']=max(s['peak_inflight'],len(pending)+1)
                    s['peak_admitted_tokens']=max(s['peak_admitted_tokens'],used+tokens);self._save();return e
            self.sleep(.1)

    def post(self,payload,transport=None):
        e=self._admit(payload);started=time.monotonic();transport=transport or send_response
        try:response=transport(payload,self.limits.project_id)
        except (NativeFailure,GuardStop) as error:
            with self.lock:
                self.state['blocked']=getattr(error,'kind','transport_stop');self.state['HTTP_errors']+=1
                e['status']='unknown_charge';self._save()
            raise GuardStop(str(error)) from None
        elapsed=time.monotonic()-started
        with self.lock:
            s=self.state;u=response.get('createai_metadata',{}).get('usage_metric',{})
            required=['total_token_count','total_token_cost','tpm','tpm_used','cost_per_month','cost_per_month_used']
            if not all(type(u.get(k)) in (int,float) and math.isfinite(u[k]) and u[k]>=0 for k in required):
                s['blocked']='missing_quota_telemetry';e['status']='unaccounted';self._save();return response,elapsed
            tokens=u['total_token_count'];cost=u['total_token_cost'];pending=sum(x['reserved_usd'] for x in s['entries'] if x['status']=='inflight' and x['id']!=e['id'])
            s['recorded_request_cost']+=cost
            uncertain=sum(x['reserved_usd'] for x in s['entries'] if x['status'] in ['unknown_charge','unaccounted'])
            s['spent']=max(s['base_spent']+s['recorded_request_cost'],u['cost_per_month_used']+cost)+pending+uncertain
            s['budget']=min(s['budget'],u['cost_per_month']);s['tpm']=min(s['tpm'],u['tpm'])
            e.update(status='complete',time=self.clock(),tokens=tokens,actual_usd=cost,network_seconds=elapsed)
            observed=u['tpm_used']+tokens;s['observations'].append({'time':self.clock(),'tokens':observed})
            s['peak_provider_tokens']=max(s['peak_provider_tokens'],observed);s['completed']+=1
            if tokens>self.estimate(payload)[0] or cost>e['reserved_usd']:s['blocked']='reservation_bound_exceeded'
            if s['spent']>s['budget']:s['blocked']='monthly_budget'
            # Increase only after observing actual responses. Weighted admission still
            # reserves every in-flight call's full token/cost bound, including reasoning.
            desired=2 if s['completed']<8 else (3 if s['completed']<16 else (4 if s['completed']<24 else (6 if s['completed']<40 else 8)))
            desired=min(desired,self.limits.max_concurrency)
            cap=s['tpm']*self.limits.target_fraction
            if observed>cap*.9:desired=max(1,s['concurrency']//2)
            elif observed>=cap*.8:desired=s['concurrency']
            if desired!=s['concurrency']:
                reason='Increase after observed low token pressure' if desired>s['concurrency'] else 'Reduce after high observed token pressure'
                s['concurrency']=desired;s['events'].append({'time':self.clock(),'concurrency':desired,'reason':reason,'completed':s['completed'],'provider_tokens':observed})
            self._save()
        return response,elapsed
