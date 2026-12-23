# 7k. The Jana reader: what a Jana `.m40` file does not carry

Load it when you read a Jana98/2000 `.m50`/`.m40`/`.m41` set (`rietx.io.projects.jana`, `jana.read_jana`, `jana.to_structure`) and a `Diagnostic` came with it.

*A reference file of the `rietx` skill. The body it belongs to is [`SKILL.md`](../SKILL.md); section numbers are the ones the body cites.*

These are the codes of `rietx.io.projects.jana`. They are §7g's channel and not the engine's: the reader emits them at import into the list you pass in (`jana.read_jana(..., diagnostics=[])`), and none of them ever reaches `result.diagnostics`. §7g, [`references/diagnostics-projects.md`](diagnostics-projects.md), states that rule in full.

| code | what you must not assume, and what to do |
|---|---|
| `JANA_KEYS_MAY_BE_IGNORED` | (warning — `jana.read_jana(..., diagnostics=[])`) Vary flags may not be Jana's: automatic mode ignores `.m40` keys but scales and occupancies |
| `JANA_CONSTRAINTS_NOT_CARRIED` | (warning — same) REFINE ties and fixes are not applied (`model.constraints`) |
| `JANA_REFINE_KEY_MERGED` | (warning — `jana.to_structure`) A partial key frees all a site's directions: `Refinement.hold` those listed |
| `JANA_COORDINATES_SYMMETRY_FIXED`, `JANA_PRINTED_DIGIT_REPAIRED`, `JANA_NOT_CARRIED`, `JANA_SCALE_NOT_COMPARABLE` | (info — same) Fixed-site keys held; named ai and `U^ij` moved onto the allowed form; parts listed are absent; the scale is seeded, not Jana's: refine it first |
