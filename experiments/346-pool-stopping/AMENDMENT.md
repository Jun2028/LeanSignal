# Amendment: reporting fields only

After the first (frozen) analysis run, the theorem-level AUROC label
(`mean_stable > 0.5`) was found to have very few positives at small `k`, and the
output stored neither the positive count nor intervals for the quartile
conditional rates. This amendment adds `n_stable_majority` and per-quartile
95% intervals (theorem-clustered, same bootstrap) to the output. No statistic
changes; the frozen PLAN is untouched. The first analysis output is
superseded by the re-run.
