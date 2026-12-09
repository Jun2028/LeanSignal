# Prior art for the explicit negation test

Checked 2026-11-24 21:55 SGT; the references are to the workshop submission's
[RELATED_WORK.md](../../docs/related-work.md) and the report below. The question is narrow: has anyone
measured a fixed 8B prover's **recall** at producing a Lean-verified disproof of naturally occurring
audited-false statements, at a fixed sample budget, with a true-statement guard?

| work | what it measures | why it is not this test |
| --- | --- | --- |
| **Ground False / ProofNet-Verified** (An et al., NeurIPS 2026; [repo](https://github.com/marcusm117/ProofNet-Verified), [summary](https://lacuna.tiptreesystems.com/work/ground-false-dissecting-errors-in-formal-mathematics/md)) | The audit itself: a frontier LLM agent attempts q and not-q; 63/367 ProofNet# items are `q3_provability=false` on `main` (47 ✅ / 3 ❌ / 13 unannotated); the pinned `1604143` used here is 61 false / 58 ✅ / 3 ❌ | Its 47–58/63 is the *audit agent's selected yield*, not the recall of a weaker open 8B at a fixed k, and there is no true-statement guard |
| **Beyond the Compile Check** (Dixit & Yang, MATH-AI @ NeurIPS 2026; [abstract](https://neurips.cc/virtual/2026/loc/atlanta/168537)) | All 120 compile failures negated; 31 got Lean-certified countermodels, 89 unresolved; automation closed none | Synthetic conjectures, not naturally occurring ProofNet# statements; no per-sample recall curve or 8B sample budget |
| **Lean Disprove** (Ondras & Freer, AI4Math @ ICML 2026; [abstract](https://icml.cc/virtual/2026/82610)) | `/disprove` certified 15/15 hand-built false targets vs 10/15 bare `decide`; one true control INCONCLUSIVE | Tool benchmark, n=16, hand-built; no natural statements, no sampling recall |
| **FormalMATH** (2505.02735) | A negation-disproof filter removed ~89/5,560 statements (1.6%) | Filter yield with no ground-truth denominator, no recall and no cost per disproof |
| **Faults in Our Formal Benchmarking** (2606.29493) | Benchmark-defect census; on 20 proven-defect problems both 7B/8B provers solve 0/20 (3/20, 2/20 after repair) | Prove-side, not disproof recall |
| **miniF2F-Lean Revisited** (2511.03108) | 16 unprovable miniF2F statements identified and repaired | No Lean negation proofs and no disproof rate |
| **Ax-Prover** (2510.12787) | n=1: proved the negation of one ill-posed problem and of a hand-edited negation | Anecdote, no rate |
| **Goedel-ProVer-V2** (2508.03613), **Kimina** (2504.11354), **AXLE** (2606.26442) | Negation-proving used as a data/quality filter; AXLE ships a `disprove` tool | No published disproof counts or recall; AXLE evaluates latency/throughput only |

**Verdict: close, but the recall measurement is missing.** The audit supplies the labels and its own
selected disproof yield; the closest measured certified-disproof rate is 31/120 on synthetic
conjectures. No paper reports what fraction of an audited-false, naturally occurring population a
fixed open prover at k samples can actually disprove, with a true-statement false-positive guard and
a cost per verified disproof. That is this record's measurement.

**Search limitations.** OpenReview PDFs for the audit and Beyond the Compile Check were
Cloudflare-blocked; abstracts, the repo and a secondary summary were used. Semantic Scholar/arXiv
APIs were rate-limited. No 8B disproof-recall paper was found. The audit's latest `main` taxonomy
differs from the pinned `1604143` (63/47 vs 61/58); the project pins `1604143` and hashes it.
