"""PETRA synthetic controlled benchmark. Uses RDFLib for SPARQL topology retrieval.
No real data, no network or device actions. See README for scope and reproduction."""
from __future__ import annotations
import csv, itertools, json, random, re, statistics, time
from collections import defaultdict
from pathlib import Path
from rdflib import Graph as RDFGraph
ROOT = Path(__file__).resolve().parent
NS = "https://example.org/petra/continuity/"
TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
UP, DOWN, UNKNOWN = "available", "unavailable", "undetermined"
SEED, N = 20261216, 500
RATES = (0, 10, 20, 30, 50, "fallback-biased")
METHODS = ("direct_dynamic", "route_static", "optimistic", "pessimistic", "three_state")

def AND(*x): return ("and", *x)
def OR(*x): return ("or", *x)
# The direct projection keeps explicitly listed endpoint alternatives, not support dependencies.
# The formula is the synthetic reference specification, NOT extracted from real facilities.
MODELS = {
 "monitoring": (AND(OR(AND("bedside", "primary_gateway"), AND("backup_monitor", "backup_gateway")),
                    OR("primary_console", "backup_console"), "power"),
                OR("bedside","backup_monitor"), {"backup_monitor","backup_gateway","backup_console"}),
 "lab_results": (AND(OR(AND("analyser","lab_interface"),AND("backup_analyser","backup_interface")),
                     OR("lis","downtime_terminal"),"identity"),
                 OR("analyser","backup_analyser"), {"backup_analyser","backup_interface","downtime_terminal"}),
 "imaging_results": (AND(OR(AND("scanner","pacs","network"),AND("backup_scanner","pacs","network"),
                           AND("scanner","local_console")),OR("review_station","backup_review"),"power"),
                     OR("scanner","backup_scanner"), {"backup_scanner","local_console","backup_review"}),
 "medication_information": (OR(AND("ehr","identity","network",OR("ward_terminal","backup_terminal")),
                              AND("downtime_record","local_terminal","verified_copy")),
                         OR("ward_terminal","backup_terminal","local_terminal"),
                         {"backup_terminal","downtime_record","local_terminal","verified_copy"})
}
EXTRA = "unrelated_asset"

def leaves(expr):
    if isinstance(expr,str): return {expr}
    return set().union(*(leaves(e) for e in expr[1:]))

def boolean(expr, state):
    # Oracle representation is nested AND/OR formula, not DNF routes.
    if isinstance(expr,str): return state[expr]
    vals=[boolean(x,state) for x in expr[1:]]
    return all(vals) if expr[0]=="and" else any(vals)

def compile_routes(expr):
    if isinstance(expr,str): return {frozenset([expr])}
    groups=[compile_routes(x) for x in expr[1:]]
    routes=set.union(*groups) if expr[0]=="or" else {
        frozenset().union(*combo) for combo in itertools.product(*groups)}
    return {r for r in routes if not any(q<r for q in routes)}

def uri(*parts): return NS + "/".join(parts)
def term(t): return uri(t)

class Graph:
    """Restricted IRI-only RDF 1.1 N-Triples profile; no blank nodes/literals.
    The evaluator uses graph traversal, not a general SPARQL engine."""
    def __init__(self, triples=()):
        self.triples=set(triples); self.index=defaultdict(set)
        for s,p,o in self.triples: self.index[s,p].add(o)
    def add(self,s,p,o):
        self.triples.add((s,p,o)); self.index[s,p].add(o)
    def get(self,s,p): return self.index.get((s,p),set())
    def one(self,s,p):
        v=self.get(s,p)
        if len(v)!=1: raise ValueError(f"expected exactly one {p} on {s}")
        return next(iter(v))
    def type(self,s,c): self.add(s,TYPE,term(c))
    def typed(self,s,c): return term(c) in self.get(s,TYPE)
    def write(self,path):
        path.write_text("".join(f"<{s}> <{p}> <{o}> .\n" for s,p,o in sorted(self.triples)))
    @classmethod
    def read(cls,path):
        pattern=re.compile(r"<([^<>\s]+)> <([^<>\s]+)> <([^<>\s]+)> \.")
        triples=[]
        for line in path.read_text().splitlines():
            m=pattern.fullmatch(line)
            if not m: raise ValueError(f"outside restricted N-Triples profile: {line}")
            triples.append(m.groups())
        return cls(triples)

def build_topology():
    g=Graph()
    for name,(expr,_,_) in MODELS.items():
        service=uri(name,"service"); g.type(service,"ClinicalService")
        for a in leaves(expr)|{EXTRA}: g.type(uri(name,"asset",a),"Asset")
        for i,route in enumerate(sorted(compile_routes(expr),key=lambda r:tuple(sorted(r)))):
            r=uri(name,"route",str(i)); g.type(r,"DeliveryRoute")
            g.add(service,term("hasRoute"),r)
            for a in sorted(route): g.add(r,term("requiresAsset"),uri(name,"asset",a))
    return g

def load_routes(g,service):
    if not g.typed(service,"ClinicalService"): raise ValueError("wrong service type")
    rs=g.get(service,term("hasRoute"))
    if not rs: raise ValueError("service has no routes")
    routes=[]
    for r in sorted(rs):
        if not g.typed(r,"DeliveryRoute"): raise ValueError("wrong route type")
        targets=g.get(r,term("requiresAsset"))
        if not targets or any(not g.typed(x,"Asset") for x in targets):
            raise ValueError("route must have typed required assets")
        routes.append(frozenset(targets))
    return tuple(routes)

def make_scenario(name, target, observations):
    g=Graph(); s=uri(name,"scenario")
    g.type(s,"Scenario"); g.add(s,term("assessesService"),uri(name,"service"))
    g.add(s,term("removesAsset"),uri(name,"asset",target))
    for asset,value in sorted(observations.items()):
        if value is None: continue # absence intentionally represents unknown
        o=uri(name,"observation",asset); g.type(o,"Observation")
        g.add(s,term("hasObservation"),o)
        g.add(o,term("observedAsset"),uri(name,"asset",asset))
        g.add(o,term("observedState"),term(UP if value else DOWN))
    return g,s

def read_scenario(g,s,topology,expected_service):
    if not g.typed(s,"Scenario") or g.one(s,term("assessesService"))!=expected_service:
        raise ValueError("wrong scenario/service")
    removed=g.one(s,term("removesAsset"))
    if not topology.typed(removed,"Asset"): raise ValueError("untyped action asset")
    obs={}
    for item in g.get(s,term("hasObservation")):
        if not g.typed(item,"Observation"): raise ValueError("wrong observation type")
        a=g.one(item,term("observedAsset")); v=g.one(item,term("observedState"))
        if not topology.typed(a,"Asset") or v not in (term(UP),term(DOWN)) or a in obs:
            raise ValueError("invalid or duplicate observation")
        obs[a]=(v==term(UP))
    obs[removed]=False # specified hypothetical unavailability supersedes pre-action observation
    return obs,removed

def route_assess(routes, obs):
    available=[r for r in routes if all(obs.get(a) is True for a in r)]
    blocked=[r for r in routes if any(obs.get(a) is False for a in r)]
    if available: return UP, sorted(min(available,key=lambda r:(len(r),sorted(r))))
    if len(blocked)==len(routes):
        # A deterministic (not necessarily minimum) known-down hitting set.
        return DOWN, sorted({min(a for a in r if obs.get(a) is False) for r in routes})
    return UNKNOWN, sorted({a for r in routes if r not in blocked for a in r if obs.get(a) is None})

def oracle(expr, observation, asset_names):
    # Exhaustively evaluate every completion using the original nested expression.
    unknown=[a for a in asset_names if observation.get(a) is None]
    outcomes=set()
    for vals in itertools.product((False,True), repeat=len(unknown)):
        complete={a:observation[a] for a in asset_names if observation.get(a) is not None}
        complete.update(zip(unknown,vals))
        outcomes.add(boolean(expr,complete))
        if len(outcomes)==2: return UNKNOWN
    return UP if True in outcomes else DOWN

def check_trace(label, certificate, expr, post, name, assets):
    cert={a.rsplit("/",1)[1] for a in certificate}
    if label==UP:
        return all(post[a] is True for a in cert) and boolean(expr,{a:a in cert for a in assets})
    if label==DOWN:
        return all(post[a] is False for a in cert) and not boolean(expr,{a:a not in cert for a in assets})
    return bool(cert) and all(post[a] is None for a in cert) and (
        not boolean(expr,{a:False if post[a] is None else post[a] for a in assets}) and
        boolean(expr,{a:True if post[a] is None else post[a] for a in assets}))

def write_csv(path, rows):
    with path.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

def evaluate():
    t0=time.perf_counter()
    topology=build_topology(); topology.write(ROOT/"topology.nt")
    topology=Graph.read(ROOT/"topology.nt")
    # Standards-based parse and SPARQL retrieve the routes used by every assessment.
    rdf=RDFGraph().parse(ROOT/"topology.nt",format="nt")
    retrieved=defaultdict(lambda:defaultdict(set))
    for service,route,asset in rdf.query((ROOT/"routes.rq").read_text()):
        retrieved[str(service)][str(route)].add(str(asset))
    rng=random.Random(SEED); rows=[]
    for name,(expr,direct,fallback) in MODELS.items():
        service=uri(name,"service")
        routes=tuple(frozenset(v) for _,v in sorted(retrieved[service].items()))
        assert set(routes)==set(load_routes(topology,service))
        assets=sorted(leaves(expr)|{EXTRA})
        assert all(a in leaves(expr) for a in leaves(direct))
        for i in range(N):
            # Draw independent resource availability conditioned on initial service continuity.
            p=rng.choice((.05,.20,.35))
            while True:
                before={a:(rng.random()>=p) for a in assets}
                before[EXTRA]=True
                if boolean(expr,before): break
            target=rng.choice([a for a in assets if before[a]])
            latent=dict(before); latent[target]=False
            truth=UP if boolean(expr,latent) else DOWN
            mask_u={a:rng.random() for a in assets} # same uniforms for paired mask rates
            for rate in RATES:
                observed={a:(None if a!=target and mask_u[a] < (.60 if a in fallback else .15)
                             else before[a]) for a in assets} if rate=="fallback-biased" else {
                       a:(None if a!=target and mask_u[a]<rate/100 else before[a]) for a in assets}
                scenario,s=make_scenario(name,target,observed)
                evidence,action=read_scenario(scenario,s,topology,service)
                post={a:evidence.get(uri(name,"asset",a)) for a in assets}
                expected=oracle(expr,post,assets)
                prop,cert=route_assess(routes,evidence)
                assert prop==expected,(name,i,rate)
                assert check_trace(prop,cert,expr,post,name,assets),(name,i,rate,prop,cert)
                static={uri(name,"asset",a):a!=target for a in assets}
                opt={uri(name,"asset",a):post[a] is not False for a in assets}
                pess={uri(name,"asset",a):post[a] is True for a in assets}
                results={
                    "direct_dynamic": UP if boolean(direct,{a:post[a] is not False for a in assets}) else DOWN,
                    "route_static":route_assess(routes,static)[0],
                    "optimistic":route_assess(routes,opt)[0],
                    "pessimistic":route_assess(routes,pess)[0],
                    "three_state":prop}
                row={"service":name,"case":i,"mask":rate,"pre_failure_probability":p,"target":target,
                     "latent_truth":truth,"oracle":expected,"masked_assets":sum(v is None for v in post.values()),
                     "eligible_assets":len(assets)-1,"pre_states":json.dumps(before,sort_keys=True),
                     "observed_post_states":json.dumps(post,sort_keys=True),**results,
                     "certificate":json.dumps(cert)}
                rows.append(row)
                if i==0 and rate==30:
                    scenario.write(ROOT/f"example_{name}.nt")
    write_csv(ROOT/"predictions.csv",rows)
    return rows,time.perf_counter()-t0,len(topology.triples)

def summarize(rows):
    output=[]
    for mask in RATES:
        part=[r for r in rows if r["mask"]==mask]
        n=len(part); positives=sum(r["latent_truth"]==UP for r in part); negatives=n-positives
        for method in METHODS:
            d=[r for r in part if r[method]!=UNKNOWN]
            wrong=sum(r[method]!=r["latent_truth"] for r in d)
            false_up=sum(r[method]==UP and r["latent_truth"]==DOWN for r in part)
            false_down=sum(r[method]==DOWN and r["latent_truth"]==UP for r in part)
            unsupported_up=sum(r[method]==UP and r["oracle"]!=UP for r in part)
            unsupported_down=sum(r[method]==DOWN and r["oracle"]!=DOWN for r in part)
            output.append(dict(mask=mask,method=method,n=n,latent_available=positives,latent_unavailable=negatives,
               observed_missing_pct=round(100*sum(r["masked_assets"] for r in part)/sum(r["eligible_assets"] for r in part),4),
               definitive=len(d),coverage_pct=round(100*len(d)/n,4),definitive_errors=wrong,
               selective_error_pct=round(100*wrong/len(d),4) if d else "",
               false_available=false_up,false_unavailable=false_down,
               unsupported_available=unsupported_up,unsupported_unavailable=unsupported_down,
               oracle_agreement=sum(r[method]==r["oracle"] for r in part),
               disruption_recall_pct=round(100*sum(r[method]==DOWN and r["latent_truth"]==DOWN for r in part)/negatives,4)))
    write_csv(ROOT/"summary.csv",output)
    detail=[]
    for name in MODELS:
        for mask in RATES:
            part=[r for r in rows if r["service"]==name and r["mask"]==mask]
            detail.append({"service":name,"mask":mask,"n":len(part),
              "latent_unavailable":sum(r["latent_truth"]==DOWN for r in part),
              "unknown":sum(r["three_state"]==UNKNOWN for r in part),
              "coverage_pct":round(100*sum(r["three_state"]!=UNKNOWN for r in part)/len(part),2)})
    write_csv(ROOT/"per_service.csv",detail)
    return output

def structural_tests():
    def expect_fail(fn):
        try: fn()
        except ValueError: return
        raise AssertionError("mutation not rejected")
    g=build_topology(); name="monitoring"; service=uri(name,"service"); route=next(iter(g.get(service,term("hasRoute"))))
    # These tests exercise the implemented local constraints, not a general SHACL engine.
    expect_fail(lambda:load_routes(Graph(t for t in g.triples if (t[0],t[1])!=(service,term("hasRoute"))),service))
    expect_fail(lambda:load_routes(Graph(t for t in g.triples if (t[0],t[1])!=(route,term("requiresAsset"))),service))
    expect_fail(lambda:load_routes(Graph(t for t in g.triples if t!=(route,TYPE,term("DeliveryRoute"))),service))
    ex,s=make_scenario(name,"bedside",{"bedside":True,"power":True})
    bad=Graph(ex.triples); bad.add(uri(name,"observation","power"),term("observedState"),term(DOWN))
    expect_fail(lambda:read_scenario(bad,s,g,service))
    bad=Graph(ex.triples); bad.add(s,term("removesAsset"),uri(name,"asset","power"))
    expect_fail(lambda:read_scenario(bad,s,g,service))
    bad=Graph(ex.triples); bad.type(uri(name,"observation","duplicate"),"Observation")
    bad.add(s,term("hasObservation"),uri(name,"observation","duplicate"))
    bad.add(uri(name,"observation","duplicate"),term("observedAsset"),uri(name,"asset","power"))
    bad.add(uri(name,"observation","duplicate"),term("observedState"),term(UP))
    expect_fail(lambda:read_scenario(bad,s,g,service))
    return 6

if __name__=="__main__":
    mutations=structural_tests()
    rows,seconds,triples=evaluate()
    summary=summarize(rows)
    meta={"seed":SEED,"sampled_latent_cases":N*len(MODELS),"assessments":len(rows),
          "topology_triples":triples,"oracle_and_trace_checks":len(rows),
          "structural_mutations_rejected":mutations,
          "models":{name:{"assets":len(leaves(expr)),"minimal_routes":len(compile_routes(expr))}
                    for name,(expr,_,_) in MODELS.items()}}
    (ROOT/"run_metadata.json").write_text(json.dumps(meta,indent=2)+"\n")
    print(json.dumps(meta,indent=2))
    print(f"Elapsed: {seconds:.2f} s (includes all generation, RDF traversal, exhaustive oracle, CSV writing)")
    for r in summary:
        if r["mask"] in (0,30,50,"fallback-biased"):
            print(r["mask"],r["method"],"coverage",r["coverage_pct"],"false A/D",r["false_available"],r["false_unavailable"],
                 "unsupported A/D",r["unsupported_available"],r["unsupported_unavailable"])
