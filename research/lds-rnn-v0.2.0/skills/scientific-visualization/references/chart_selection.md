# Chart selection by information gain

| Data / question | Default representation | Avoid |
|---|---|---|
| Single scalar, exact n/N, p value | Inline number / table | Single bar, gauge |
| Few heterogeneous metrics | Compact table with units | One figure per metric |
| Comparable models | Dot plot, grouped bars if necessary | Separate axes, nonzero bar baseline |
| Paired measurements | Paired dots or slope plot | Mean-only bars |
| Repeats / distribution | Individual dots, box/ECDF; violin only with enough data | Smooth density from few samples |
| Time course | Lines with actual time/update axis | Connecting discontinuous restarts as continuous history |
| Parameter sensitivity | Heatmap, response curve, point grid | Treating grid as random sampling |
| Classification errors | Confusion matrix with counts and normalization labelled | Accuracy alone if individual predictions are available |
| Multivariate associations | Scatter, correlation matrix | Pie or decorative 3D |
| High-dimensional dynamics | Population traces, PCA, state-space trajectory | Plot all neurons indiscriminately; claiming PCA proves attractors |
| Multiple related conditions | Facets, shared scales, direct labels | Repeated figures with duplicate conclusions |
| Parameter estimates | Point + identified uncertainty interval | Invented CI or unclear SD/SEM |

Omit figure if a smaller expression retains all important evidence. Do not make a confusion matrix from fold-level aggregates. Missing is not zero. Separate independent scientific questions rather than enforcing fixed figure count.
