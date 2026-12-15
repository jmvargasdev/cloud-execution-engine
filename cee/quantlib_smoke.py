"""CEE-05.10: fixed synthetic pricing regression, not a financial feed."""
import json
import math

VERSION="1.44"
TOL=1e-9

def near(engine, reference):
    if not math.isclose(engine,reference,abs_tol=TOL,rel_tol=TOL):
        raise AssertionError((engine,reference))
    return {"quantlib":engine,"reference":reference,"absolute_error":abs(engine-reference)}

def option(s,k,r,q,vol,t):
    import QuantLib as Q
    xs=(s,k,r,q,vol,t)
    if any(type(x) not in (int,float) or not math.isfinite(x) for x in xs):
        raise ValueError("invalid_synthetic_inputs")
    if not (0<s<=1e5 and 0<k<=1e5 and -1<=r<=1 and -1<=q<=1 and 0<vol<=2 and 0<t<=10):
        raise ValueError("invalid_synthetic_inputs")
    df=math.exp(-r*t)
    f=s*math.exp((r-q)*t)
    calc=[Q.BlackCalculator(Q.PlainVanillaPayoff(kind,k),f,vol*math.sqrt(t),df)
          for kind in (Q.Option.Call,Q.Option.Put)]
    c,p=calc
    n=lambda x:(1+math.erf(x/math.sqrt(2)))/2
    d1=(math.log(s/k)+(r-q+vol**2/2)*t)/(vol*math.sqrt(t))
    d2=d1-vol*math.sqrt(t)
    dq=math.exp(-q*t)
    call=s*dq*n(d1)-k*df*n(d2)
    put=k*df*n(-d2)-s*dq*n(-d1)
    return {"call":near(c.value(),call),"put":near(p.value(),put),
            "call_delta":near(c.delta(s),dq*n(d1)),
            "put_call_parity":near(c.value()-p.value(),s*dq-k*df)}

def benchmark():
    import QuantLib as Q
    if Q.__version__!=VERSION:
        raise RuntimeError("unexpected_quantlib_version")
    rate=Q.InterestRate(.05,Q.Actual365Fixed(),Q.Continuous,Q.Annual)
    zero=near(100*rate.discountFactor(2.),100*math.exp(-.05*2))
    case=(100.,105.,.03,.01,.2,1.25)
    tests={"zero_strike":(100,0,.03,.01,.2,1.25),
           "nonfinite_vol":(100,105,.03,.01,float("nan"),1.25),
           "zero_expiry":(100,105,.03,.01,.2,0)}
    negatives=[]
    for name,args in tests.items():
        try:
            option(*args)
        except ValueError as error:
            if str(error)!="invalid_synthetic_inputs":
                raise
            negatives.append(name)
        else:
            raise AssertionError("invalid fixture accepted")
    return {"engine":f"QuantLib {VERSION}","synthetic_only":True,"tolerance":TOL,
            "discounted_zero_coupon":zero,"european_options":option(*case),"rejected":negatives}

if __name__=="__main__":
    print(json.dumps(benchmark(),indent=2,allow_nan=False))
