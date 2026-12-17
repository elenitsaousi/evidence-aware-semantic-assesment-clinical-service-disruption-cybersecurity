"""Standards-based SHACL validation and SPARQL checks on the RDF fixtures."""
import json
from pathlib import Path
from rdflib import Graph, Namespace, RDF, URIRef
from pyshacl import validate
from experiment import NS, MODELS, ROOT, uri, term, UP, DOWN, Graph as ProfileGraph
EX=Namespace(NS)
shapes=Graph().parse(ROOT/"shapes.ttl",format="turtle")
ontology=Graph().parse(ROOT/"ontology.ttl",format="turtle")
topo=Graph().parse(ROOT/"topology.nt",format="nt")
def clone(g):
    h=Graph()
    for t in g: h.add(t)
    return h
def conforms(g):
    return bool(validate(g,shacl_graph=shapes,ont_graph=ontology,inference="none",advanced=False)[0])
assert conforms(topo)
good=[]
for name in MODELS:
    data=clone(topo)
    example=ROOT/f"example_{name}.nt"
    data.parse(example,format="nt")
    assert conforms(data),name
    # Cross-check actual scenario observation query against local profile.
    obs=ProfileGraph.read(example)
    scenario=uri(name,"scenario")
    expected={(a,obs.one(o,term("observedState"))) for o in obs.get(scenario,term("hasObservation")) for a in obs.get(o,term("observedAsset"))}
    retrieved={(str(row.asset),str(row.state)) for row in data.query((ROOT/"observations.rq").read_text()) if row.asset is not None}
    assert expected==retrieved
    good.append(name)
g=clone(topo); g.parse(ROOT/"example_monitoring.nt",format="nt")
service=URIRef(uri("monitoring","service")); scenario=URIRef(uri("monitoring","scenario"))
route=next(g.objects(service,EX.hasRoute))
obs=next(g.objects(scenario,EX.hasObservation))
mutations=[]
def test(label,change):
    h=clone(g); change(h)
    assert not conforms(h),label
    mutations.append(label)
test("empty service routes",lambda h:h.remove((service,EX.hasRoute,None)))
test("empty route",lambda h:h.remove((route,EX.requiresAsset,None)))
test("missing route type",lambda h:h.remove((route,RDF.type,EX.DeliveryRoute)))
def conflict(h):
    old=next(h.objects(obs,EX.observedState))
    h.add((obs,EX.observedState,EX.unavailable if old==EX.available else EX.available))
test("conflicting observation state",conflict)
test("multiple action targets",lambda h:h.add((scenario,EX.removesAsset,URIRef(uri("monitoring","asset","unrelated_asset")))))
def duplicate(h):
    o=EX.duplicate
    h.add((scenario,EX.hasObservation,o)); h.add((o,RDF.type,EX.Observation))
    h.add((o,EX.observedAsset,next(h.objects(obs,EX.observedAsset))))
    h.add((o,EX.observedState,next(h.objects(obs,EX.observedState))))
test("duplicate asset observation",duplicate)
result={"topology_conforms":True,"scenario_fixtures_conform":good,"sparql_observation_query_checks":len(good),"invalid_mutations_rejected":mutations}
(ROOT/"rdf_validation.json").write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps(result,indent=2))
