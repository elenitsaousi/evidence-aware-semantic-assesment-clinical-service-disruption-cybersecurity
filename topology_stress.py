"""Sensitivity to a missing dependency edge in an otherwise schema-valid graph."""
import csv, json, random
from pathlib import Path
from experiment import ROOT, MODELS, Graph, uri, term, load_routes, route_assess, UP, DOWN
from rdflib import Graph as RDFGraph
from pyshacl import validate
rows=[r for r in csv.DictReader((ROOT/"predictions.csv").open()) if r["mask"]=="0"]
topology=Graph.read(ROOT/"topology.nt")
rng=random.Random(20261217)
cache={}
falsely_available=0; changed=0; failures=0
detail=[]
for row in rows:
    name=row["service"]; service=uri(name,"service")
    routes=sorted(topology.get(service,term("hasRoute")))
    edges=sorted((route,term("requiresAsset"),a) for route in routes for a in topology.get(route,term("requiresAsset"))
                 if len(topology.get(route,term("requiresAsset")))>1)
    edge=rng.choice(edges)
    if edge not in cache:
        mutated=Graph(topology.triples-{edge})
        mfile=ROOT/".temp_mutation.nt"; mutated.write(mfile)
        rdf=RDFGraph().parse(mfile,format="nt")
        assert bool(validate(rdf,shacl_graph=RDFGraph().parse(ROOT/"shapes.ttl",format="turtle"),inference="none")[0])
        mfile.unlink()
        cache[edge]=load_routes(mutated,service)
    state={uri(name,"asset",a):v for a,v in json.loads(row["observed_post_states"]).items()}
    prediction=route_assess(cache[edge],state)[0]
    changed+=prediction!=row["three_state"]
    falsely_available+=prediction==UP and row["latent_truth"]==DOWN
    failures+=prediction!=row["latent_truth"]
    detail.append({"service":name,"case":row["case"],"removed_relation":edge[0]+" -> "+edge[2],
                   "latent_truth":row["latent_truth"],"mutated_prediction":prediction})
with (ROOT/"topology_stress.csv").open("w",newline="") as f:
    w=csv.DictWriter(f,fieldnames=detail[0].keys());w.writeheader();w.writerows(detail)
result={"cases":len(rows),"distinct_schema_valid_mutations":len(cache),"changed":changed,
        "false_available":falsely_available,"wrong":failures}
(ROOT/"topology_stress.json").write_text(json.dumps(result,indent=2)+"\n")
print(result)
