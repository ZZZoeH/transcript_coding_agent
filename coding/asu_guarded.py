"""Opt-in, project-wide ASU token/budget guard. No calls without confirmed policy."""
import base64
import math
import dataclasses
import fcntl
import hashlib
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from .asu_api import ALLOWED_HOSTS,NoRedirect

MAS_KEY_FILE = Path(__file__).resolve().parents[1] / 'create-ai_api-key_mas.text'


class GuardStop(Exception):
    """A transport stop, not a model-quality fallback or an invitation to retry."""


class NativeFailure(Exception):
    def __init__(self,kind,status):
        self.kind=kind;self.status=status
        super().__init__(f'ASU {kind} (HTTP {status}); no automatic retry')


@dataclasses.dataclass(frozen=True)
class Policy:
    project_id:str
    tpm:int
    monthly_budget_usd:float
    month_used_usd:float
    maximum_output_tokens:int
    input_usd_per_million:float
    output_usd_per_million:float
    maximum_additional_usd:float|None=None
    limits_confirmed:bool=False
    tpm_fraction:float=0.6
    budget_fraction:float=1.0
    requests_per_minute:int=20
    minimum_interval_seconds:float=3.0

    def __post_init__(self):
        if not self.limits_confirmed:raise ValueError('Confirm actual project limits and model bounds before enabling requests')
        if self.maximum_additional_usd is not None and (not math.isfinite(self.maximum_additional_usd) or self.maximum_additional_usd<=0):
            raise ValueError('Additional spend limit must be finite and positive')
        if not all(math.isfinite(x) for x in [self.tpm,self.monthly_budget_usd,self.month_used_usd,self.maximum_output_tokens,self.input_usd_per_million,self.output_usd_per_million,self.minimum_interval_seconds]):
            raise ValueError('Policy numbers must be finite')
        if not self.project_id or self.tpm<=0 or self.monthly_budget_usd<=0 or self.month_used_usd<0:
            raise ValueError('Invalid confirmed project limits')
        if self.maximum_output_tokens<=0 or min(self.input_usd_per_million,self.output_usd_per_million)<=0:
            raise ValueError('Confirmed model output bound and conservative prices are required')
        if not (0<self.tpm_fraction<1 and 0<self.budget_fraction<=1):raise ValueError('Retain token headroom and never exceed the available monthly budget')
        if self.requests_per_minute<1 or self.minimum_interval_seconds<0:raise ValueError('Invalid pacing policy')


def classify_error(status,error):
    if not isinstance(error,dict):return 'unknown_upstream'
    kind=error.get('error_type','');message=str(error.get('message',error.get('error',''))).casefold()
    if kind=='rate_limit' or status==429:
        if 'budget' in message or 'monthly' in message:return 'monthly_budget'
        return 'token_rate_limit'
    allowed={'service_unavailable','internal_error','model_error','provider_error','model_deprecated',
             'model_param_error','unsupported_param','context_limit','project_error','unauthorized',
             'missing_token','invalid_token','expired_token','api_key_inactive'}
    return kind if kind in allowed else 'unknown_upstream'


def _redact(value,credential):
    if isinstance(value,str):return value.replace(credential,'[REDACTED]')
    if isinstance(value,list):return [_redact(x,credential) for x in value]
    if isinstance(value,dict):return {_redact(k,credential):_redact(v,credential) for k,v in value.items()}
    return value


def read_mas_key():
    """Read only the user-designated MAS credential; never persist its value."""
    try:
        value=MAS_KEY_FILE.read_text(encoding='utf-8-sig').strip()
    except OSError:
        raise GuardStop('Cannot read the designated local MAS credential file') from None
    if value.lower().startswith('bearer '):value=value[7:].strip()
    if not value or not value.isascii() or any(c.isspace() for c in value):
        raise GuardStop('MAS credential file must contain a single token')
    return value


def token_project(credential):
    """Unverified routing hint only; ASU performs token authentication."""
    try:
        segment=credential.split('.')[1]
        claims=json.loads(base64.urlsafe_b64decode(segment+'='*(-len(segment)%4)))
        return claims.get('project_id')
    except (ValueError,IndexError,UnicodeError,AttributeError):
        raise GuardStop('Cannot verify the local token project routing claim') from None


def send_once(payload,endpoint,timeout=90):
    """Exactly one transmission. Every retry must re-enter the project guard."""
    url=urllib.parse.urlsplit(endpoint)
    if (url.scheme!='https' or url.hostname not in ALLOWED_HOSTS or url.port not in (None,443)
            or url.username or url.password or url.query or url.fragment):
        raise GuardStop('Only approved ASU HTTPS endpoints are allowed')
    body=json.dumps(payload,allow_nan=False).encode()
    credential=read_mas_key()  # Read immediately before this authenticated transmission.
    if token_project(credential)!=payload.get('project_id'):
        raise GuardStop('Local MAS token project differs from the request project')
    request=urllib.request.Request(endpoint,data=body,headers={'Authorization':'Bearer '+credential,'Content-Type':'application/json'},method='POST')
    try:
        with urllib.request.build_opener(NoRedirect()).open(request,timeout=timeout) as response:
            raw=response.read().replace(credential.encode(),b'[REDACTED]')
        try:data=_redact(json.loads(raw),credential)
        except (ValueError,UnicodeError):raise NativeFailure('invalid_response',200) from None
        if not isinstance(data,dict):raise NativeFailure('invalid_response',200)
        if data.get('error_type'):raise NativeFailure(classify_error(200,data),200)
        return data
    except urllib.error.HTTPError as error:
        status=error.code
        try:data=json.loads(error.read().replace(credential.encode(),b'[REDACTED]'))
        except (ValueError,UnicodeError):data={}
        error.close()
        raise NativeFailure(classify_error(status,data),status) from None
    except (urllib.error.URLError,TimeoutError,ConnectionError,OSError):
        raise NativeFailure('network_failure',0) from None


class ProjectGuard:
    """All roles, calls, threads and cooperating processes share one project ledger."""
    _registry={}
    _registry_lock=threading.Lock()

    def __init__(self,policy,state_directory,clock=time.time,sleeper=time.sleep):
        self.policy=policy;self.clock=clock;self.sleeper=sleeper
        folder=Path(state_directory);folder.mkdir(parents=True,exist_ok=True)
        stem=hashlib.sha256(policy.project_id.encode()).hexdigest()[:24]
        self.state_path=folder/(stem+'.json');self.lock_path=folder/(stem+'.lock')
        with self._registry_lock:self.mutex=self._registry.setdefault(str(self.lock_path.resolve()),threading.Lock())

    def _load(self):
        if self.state_path.exists():return json.loads(self.state_path.read_text())
        return {'project_id':self.policy.project_id,'spent':self.policy.month_used_usd,
                'initial_spent':self.policy.month_used_usd,
                'budget':self.policy.monthly_budget_usd,'tpm':self.policy.tpm,'entries':[],
                'last_start':None,'observed_at':None,'observed_tokens':0,'blocked':None}

    def _save(self,state):
        tmp=self.state_path.with_suffix('.tmp');tmp.write_text(json.dumps(state,indent=2));tmp.replace(self.state_path)

    def _estimate(self,payload):
        # UTF-8 bytes are a conservative byte-BPE bound; reserve additional envelope overhead.
        input_bound=len(json.dumps(payload,ensure_ascii=False).encode('utf-8'))+2048
        requested=payload.get('model_params',{}).get('max_tokens',self.policy.maximum_output_tokens)
        if type(requested) is not int or requested<=0 or requested>self.policy.maximum_output_tokens:
            raise GuardStop('Requested completion bound exceeds the confirmed model bound')
        tokens=input_bound+requested
        usd=(input_bound*self.policy.input_usd_per_million+requested*self.policy.output_usd_per_million)/1e6
        return tokens,usd

    def post(self,payload,endpoint,timeout=90,transport=None):
        if payload.get('project_id')!=self.policy.project_id:raise GuardStop('Request project differs from confirmed guard project')
        reserve_tokens,reserve_usd=self._estimate(payload);transport=transport or send_once
        while True:
            wait=0
            with self.mutex,self.lock_path.open('a+') as lock:
                fcntl.flock(lock,fcntl.LOCK_EX)
                state=self._load();now=self.clock();p=self.policy
                if state['blocked']:raise GuardStop('Project circuit is open: '+state['blocked'])
                if state['last_start'] is not None and now<state['last_start']:raise GuardStop('Clock moved backward; review the limiter state')
                state['entries']=[e for e in state['entries'] if now-e['time']<61]
                token_cap=min(p.tpm,state['tpm'])*p.tpm_fraction
                cost_cap=min(p.monthly_budget_usd,state['budget'])*p.budget_fraction
                if p.maximum_additional_usd is not None:
                    cost_cap=min(cost_cap,state.get('initial_spent',p.month_used_usd)+p.maximum_additional_usd)
                if reserve_tokens>token_cap:raise GuardStop('A single request exceeds the safe token window')
                if max(state['spent'],p.month_used_usd)+reserve_usd>cost_cap:
                    state['blocked']='local_budget_margin';self._save(state);raise GuardStop('Stop before the project monthly budget safety margin')
                if state['last_start'] is not None:wait=max(wait,p.minimum_interval_seconds-(now-state['last_start']))
                local_tokens=sum(e['tokens'] for e in state['entries'])
                observed=state['observed_tokens'] if state['observed_at'] is not None and now-state['observed_at']<61 else 0
                if max(local_tokens,observed)+reserve_tokens>token_cap:
                    expiry=[e['time']+61-now for e in state['entries']]
                    if observed:expiry.append(state['observed_at']+61-now)
                    wait=max(wait,min(expiry) if expiry else 61)
                if len(state['entries'])>=p.requests_per_minute:wait=max(wait,state['entries'][0]['time']+61-now)
                if wait<=0:
                    entry={'time':now,'tokens':reserve_tokens,'reserved_usd':reserve_usd}
                    state['entries'].append(entry);state['last_start']=now;state['spent']+=reserve_usd;self._save(state)
                    try:
                        response=transport(payload,endpoint,timeout)
                    except NativeFailure as error:
                        state['blocked']=error.kind;self._save(state)
                        raise GuardStop(str(error)) from None
                    wrapper=response.get('response',{})
                    meta=wrapper.get('metadata',{}) if isinstance(wrapper,dict) and 'response' in wrapper else response.get('metadata',{})
                    usage=meta.get('usage_metric',{})
                    required=['total_token_count','total_token_cost','tpm','tpm_used','cost_per_month','cost_per_month_used']
                    if not all(type(usage.get(k)) in (int,float) and math.isfinite(usage[k]) and usage[k]>=0 for k in required) or min(usage.get('tpm',0),usage.get('cost_per_month',0))<=0:
                        state['blocked']='missing_project_usage_telemetry';self._save(state)
                        return response
                    actual_tokens=usage['total_token_count'];actual_cost=usage['total_token_cost'];completed=self.clock()
                    entry.update(time=completed,tokens=actual_tokens,actual_usd=actual_cost)
                    state['spent']=max(state['spent']-reserve_usd+actual_cost,usage['cost_per_month_used']+actual_cost)
                    state['budget']=min(state['budget'],usage['cost_per_month']);state['tpm']=min(state['tpm'],usage['tpm'])
                    state['observed_at']=completed;state['observed_tokens']=usage['tpm_used']+actual_tokens
                    if actual_tokens>reserve_tokens or actual_cost>reserve_usd:state['blocked']='reservation_bound_exceeded'
                    if state['spent']>=state['budget']*p.budget_fraction:state['blocked']='local_budget_margin'
                    self._save(state);return response
            # Never sleep while holding the cross-process project lock.
            self.sleeper(min(max(wait,.01),10))
