(ch-k-search)=
# Propagation-vector search

This chapter states how a grid of propagation vectors is ranked against the peaks a nuclear model leaves, and the chance level each rank is read against.

The parent phase is known, so its nuclear lines are known. A propagation vector
$\mathbf{k}$ then predicts a satellite at each position of {eq}`sat-position`.
`rietx.indexing.ksearch.search_kvector` asks which $\mathbf{k}$ of a grid of step
1/{{ K_SEARCH_GRID_DENOMINATOR }} puts satellites where the unexplained peaks are. A
peak matches when a satellite lies within the match radius. The search reads
positions only, so it ranks and does not confirm. A refinement against the whole
profile does that.

## The chance of a match

A vector with many satellites in range matches some peaks by accident. De Wolff
judged an indexed line by the density of possible lines around it
{cite}`dewolff1968`, and the score here descends from that idea. The local band, the covered share and the tail
probability are rietx's own.

Take a band of fixed half-width about peak $i$. Let $p_i$ be the share of the band that
lies within the match radius of a satellite, with overlaps counted once. A peak
placed at random on its band matches with probability $p_i$. For $N$ independent peaks the
number of matches $X$ is then a sum of $N$ unequal coin tosses. The chance of
matching at least the $n$ peaks the vector does match, and its score, are

```{math}
:label: k-chance

P(\mathbf{k}) \;=\; \Pr(X \ge n), \qquad
X = \sum_{i=1}^{N} \mathrm{Bernoulli}(p_i), \qquad
S(\mathbf{k}) \;=\; -\log_{10} P(\mathbf{k}).
```

{source}`rietx.indexing.kvector.score_kvector`

A satellite inside the width of a nuclear line cannot be told from that line's
shoulder. By default, peaks within one full width at half maximum of a nuclear line are
set aside before scoring. The same windows are cut out of each band, so $p_i$ is a share of
the part a peak could have occupied.

A satellite the vector predicts where no peak was seen lowers no score directly. It
raises $p_i$ for the peaks near it.

## The chance level over a grid

The search scores many vectors and reports the best. The best of $N_k$ tries reaches a
low $P$ by accident far more often than one try does. Boole's inequality bounds that
chance {cite}`boole1854`: the probability that at least one of several events happens is
at most the sum of their probabilities, whether or not they are independent. Neighbouring
vectors of a grid match nearly the same peaks, so independence could not be assumed.

The grid is divided into strata by symmetry: points, lines, planes, then the general
vectors. Stratum $s$ holds $n_s$ vectors and is given a share $w_s$ of the level $\alpha$,
with $\sum_s w_s = 1$. Holding each of its vectors to the score
$\log_{10}(n_s / w_s \alpha)$ gives

```{math}
:label: k-boole

\Pr\bigl(\text{some } \mathbf{k} \text{ reaches its level}\bigr)
\;\le\; \sum_s n_s \,\frac{w_s\,\alpha}{n_s} \;=\; \alpha.
```

{source}`rietx.indexing.kvector.kgrid_bound`

Each row of the ranking carries the same statement as an adjusted probability,

```{math}
:label: k-adjusted

\tilde{P}(\mathbf{k}) \;=\; \min\Bigl(1,\; \frac{n_s}{w_s}\,P(\mathbf{k})\Bigr),
```

{source}`rietx.indexing.ksearch.search_kvector`

and a row clears when $\tilde{P} \le \alpha$. The default weighting gives every vector the
same share, $w_s = n_s / N_k$, so $\tilde{P} = \min(1, N_k P)$ and every vector is held to
$\log_{10}(N_k/\alpha)$. A reader who wants another level compares $\tilde{P}$ with it. No
rerun is needed.

$N_k$ counts the vectors that were scored. A search its budget cut has a smaller $N_k$, and
its probabilities say nothing about the part left. The bound also says nothing about a
vector between grid points, or about peaks that are not placed at random.

## Peaks that crowd the nuclear lines

A nuclear profile with a wrong width leaves false peaks on the shoulders of its lines. They
are not placed at random, and {eq}`k-boole` does not cover them. The search tests for
them separately.

Let $d_i$ be the distance from peak $i$ to a nuclear line in units of that line's window,
smallest over the lines. Let $F_0(d)$ be the share of the range outside the windows that lies
within $d$ of a line. If the peaks were placed uniformly outside the windows, the values
$u_i = F_0(d_i)$ would be uniform on 0 to 1. Crowded peaks have small $u_i$. With the $u_i$ in
ascending order, the one-sided Kolmogorov-Smirnov statistic
{cite}`kolmogorov1933,smirnov1948` is

```{math}
:label: k-crowding

D^{+} \;=\; \max_{1 \le i \le N} \Bigl(\frac{i}{N} - u_{(i)}\Bigr),
```

{source}`rietx.indexing.ksearch.KCrowding`

and its probability is taken from the exact distribution for $N$ peaks
{cite}`birnbaum1951`. A small value has two readings: a profile misfit, or a real $\mathbf{k}$
whose satellites sit near nuclear lines. The search warns when it falls below $\alpha$, and
keeps every row.
