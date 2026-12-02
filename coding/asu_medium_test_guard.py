"""Shared Luna/Sol medium-only admission with model-specific cost reservations."""
import json
import math
from .asu_responses_guard import AdaptiveGuard
from .asu_guarded import GuardStop


class MediumTestGuard(AdaptiveGuard):
    def __init__(self,limits,state_path,prices,**kwargs):
        if not prices or any(not isinstance(p,dict) or set(p)!={'input','output'} or
                any(type(v) not in (int,float) or not math.isfinite(v) or v<=0 for v in p.values())
                for p in prices.values()):
            raise ValueError('Finite positive per-model prices are required')
        self.prices=json.loads(json.dumps(prices))
        super().__init__(limits,state_path,**kwargs)
        policy={'effort':'medium','model_prices_usd_per_million':self.prices}
        if self.state.get('model_price_policy',policy)!=policy:
            raise GuardStop('Saved mixed-model pricing policy differs')
        self.state['model_price_policy']=policy;self._save()

    def estimate(self,payload):
        if payload.get('reasoning',{}).get('effort')!='medium':
            raise GuardStop('This frozen test permits medium reasoning only')
        if payload.get('model') not in self.prices:
            raise GuardStop('Unapproved model in shared test quota guard')
        tokens,_=super().estimate(payload)
        output=payload['max_output_tokens'];input_tokens=tokens-output;price=self.prices[payload['model']]
        return tokens,(input_tokens*price['input']+output*price['output'])/1e6
