# Evidence-aware clinical service availability assessment

Research artifact for *Evidence-Aware Semantic Assessment of Clinical Service Disruption during Cybersecurity Response* (PETRA 2027 submission). The study models availability under hypothetical resource removal and incomplete observations. It is not a clinical safety assessment or an operational containment tool.

## Reproduction

Use Python 3.11+ from the repository root.

```sh
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python experiment.py
python validate_rdf.py
python topology_stress.py
python plot_results.py
```

The scripts reproduce the reported synthetic benchmark and overwrite the generated output files. Compare `summary.csv`, `per_service.csv`, `rdf_validation.json`, `run_metadata.json` and `topology_stress.json` with the supplied versions. The main seed is 20261216; the structural-omission seed is 20261217. Benchmark cases are sampled with replacement in the sense that identical states and actions may recur. The 12,000 assessments comprise 2,000 latent cases evaluated at six observation conditions, not 12,000 independent incidents.

## Files

| File | Role |
| --- | --- |
| `experiment.py` | Synthetic service models, state/action generation, RDF-backed assessment, baselines, exhaustive completion oracle and trace verification |
| `validate_rdf.py` | SHACL validation, SPARQL observation queries and invalid-graph tests |
| `topology_stress.py` | Structural requirement-omission analysis |
| `plot_results.py` | Coverage and disruption-recall plot |
| `ontology.ttl`, `shapes.ttl` | RDF vocabulary and validation constraints |
| `routes.rq`, `observations.rq` | SPARQL queries |
| `topology.nt`, `example_*.nt` | Synthetic topology and scenario fixtures |
| `predictions.csv`, `summary.csv`, `per_service.csv` | Case-level predictions and aggregated results |
| `topology_stress.csv`, `topology_stress.json` | Omission experiment outputs |
| `rdf_validation.json`, `run_metadata.json` | Validation and benchmark metadata |
| `coverage.pdf`, `worked_example.pdf` | Paper figures |
| `plot_worked_example.py` | Vector schematic source (optional; uses ReportLab, separate from benchmark dependencies) |

To regenerate the illustrative schematic (not needed to reproduce experimental results):

```sh
python -m pip install reportlab
python plot_worked_example.py
```

All service models and observations are synthetic. No patient records, real hospital architecture, operational attack logs or clinical outcomes are included. The claims are conditional on the stipulated dependency model and observations.

## Citation

Please cite the associated manuscript. Update this section with the final bibliographic record and permanent repository release DOI if and when available.
