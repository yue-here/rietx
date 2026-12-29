(ch-subgroups)=
# Maximal subgroups and Wyckoff splittings

A distorted structure's space group H is a subgroup of its parent's G, and a
chain of maximal subgroups links the two (a Bärnighausen tree,
{cite}`muller2011relating`). `rietx` builds the maximal subgroups of any
space group from the group's own operations, with the theory of ITA A1
{cite}`wondratschek2011,wondratschekaroyo2011`, and states each with the
transformation to a standard setting, checked exactly. Nothing is read from a
printed or online table of subgroups.

## Two kinds, and nothing else

Write T for the translation subgroup of G, with lattice L, and P for the point
group, G/T ≅ P. By Hermann's theorem a maximal subgroup H of G is one of two
kinds {cite}`wondratschek2011` (Lemma 1.2.8.1.3):

- translationengleiche (t), with H ⊇ T: H/T is a maximal subgroup of P, so
  the maximal t-subgroups are one per maximal subgroup of the point group, with
  G's own coset representatives;
- klassengleiche (k), with the point group P kept and the lattice
  reduced to a sublattice L′ < L that P maps onto itself.

## The k-subgroups over a prime field

H is a maximal k-subgroup exactly when no P-invariant lattice lies strictly
between L′ and L. Then $pL \subseteq L'$ for one prime p, and L/L′ is an
irreducible module of P over the field $\mathbb{F}_p$, so that

```{math}
:label: sub-kindex

[G : H] \;=\; [L : L'] \;=\; p^{d}, \qquad d \in \{1, 2, 3\},
```

{source}`rietx.crystallography.representation.subgroups.maximal`

{cite}`wondratschek2011` (Lemma 1.2.8.2.1). The lattices are therefore
$L' = pL + U$ for the maximal P-invariant subspaces U of
$L/pL \cong \mathbb{F}_p^3$, which a finite search over the lines and planes
of $\mathbb{F}_p^3$ finds. On one L′, a subgroup assigns to each generator g
of P one translation shift $x_g \in L/L'$, and the subgroup closes exactly
when, for every generator g and every point-group element e,

```{math}
:label: sub-closure

\pi(n_{g,e}) + x_g + \rho(g)\,\tau_e - \tau_{ge} \;=\; 0 \pmod{p},
```

{source}`rietx.crystallography.representation.subgroups.maximal`

where $\rho(g)$ is the action of g on L/L′, $\tau_e$ is the shift the
generators build up along a word for e (linear in the $x_g$), and
$n_{g,e} = w_g + g\,v_e - v_{ge} \in L$ is the lattice vector the product
of coset representatives leaves over. Every solution of this linear system is
one subgroup and every subgroup is one solution, so the list on each L′ is
complete by construction.

All maximal subgroups not isomorphic to G have index 2, 3 or 4
{cite}`wondratschek2011` (Lemma 1.2.8.2.2), so the default list, every
maximal subgroup of index at most 4, holds all of them. Isomorphic maximal
subgroups exist for infinitely many primes {cite}`wondratschekaroyo2011`
(§ 2.1.5) and are listed on demand, for one index or for the subgroups that
keep a given supercell's translations.

## Conjugacy classes

Two subgroups are conjugate when an element of G carries one onto the other.
A class is built by closing a subgroup under conjugation by the coset
representatives of P's generators and by L's basis translations, which
generate G. Both translational and orientational conjugation
{cite}`muller2011guide` (§ 3.1.5) fall out of the one closure; a subgroup of
index 2 is normal and is its own class.

## The transformation to a standard setting

Each subgroup is stated as a pair (P, p) with

```{math}
:label: sub-pp

\mathbf{r}_\text{parent} \;=\; \mathsf{P}\,\mathbf{r}_\text{child} + \mathbf{p},
\qquad
W' = \mathsf{P}^{-1} W \mathsf{P}, \quad
\mathbf{w}' = \mathsf{P}^{-1}\bigl(\mathbf{w} + (W - I)\,\mathbf{p}\bigr),
```

{source}`rietx.crystallography.representation.subgroups.MaximalSubgroup`

{cite}`wondratschekaroyo2011` (equations 2.1.3.3–2.1.3.9): the columns of P are the
subgroup's conventional axes in the parent's fractions and p is its origin in
the parent cell, the convention the displacive mode basis uses
({ref}`ch-representation-analysis`). The standard setting is the one spglib returns for
the subgroup's type {cite}`togo2024`, found from a probe structure of two
generic orbits, and every operation of $\mathsf{P}^{-1} H \mathsf{P}$ is then
compared with that setting's operations in exact rational arithmetic, so a
wrong (P, p) raises rather than passing.

The (P, p) is spglib's choice, not A1's. Every (P, p) that differs from
it by an element of H's affine normaliser describes the same subgroup, and
A1 prints one of them {cite}`wondratschekaroyo2011` (§ 2.1.2.5). spglib's can
differ, and can change with a spglib release or a move to another symmetry
library. Two transformations are therefore compared by the subgroup they
describe, rebuilt in the parent's coordinates, never entry by entry. Wyckoff
labels taken in one (P, p) belong to it, since another can permute them within
a Wyckoff set {cite}`muller2011guide` (§ 3.1.1.6).

## What the generator is checked against

The tests name seventeen entries published in A1, among them Pmn2₁'s three
t-subgroups, P3₁12's three conjugate C121, C222₁'s two triplets of index 3,
Fddd → C12/c1 with origin ⅛, ⅛, ⅛, Pm3̄m's two classes of four Im3̄m, and
AlB₂'s two non-conjugate P6₃/mmc subgroups {cite}`muller2011relating`. Each is
found exactly once with its published (P, p), up to the normaliser. Over all
230 types the generator gives 3767 maximal subgroups of index at most 4, every
one standardised exactly and rebuilt from its own (P, p) as maximal.

## Every subgroup in a stated cell

A distortion whose superlattice peaks index on a child cell $P_c$ keeps a
subgroup H of G whose translations contain that cell's lattice $L_c$. Such an H
need not be maximal. Every group on a chain of maximal subgroups down to it
contains H, so its lattice contains $L_c$ too; rather than walk the chains, the
subgroups that fit the cell are listed directly, as the subgroups of one finite
group. Let L₀ be the largest
sublattice of $L_c$ that the point group P maps onto itself,

```{math}
:label: sub-l0

L_0 \;=\; \bigcap_{W \in P} W L_c ,
\qquad
\lvert G / L_0 \rvert \;=\; \lvert P \rvert \, [L : L_0] ,
```

{source}`rietx.crystallography.representation.subgroups.in_cell`

computed exactly as the dual of the sum of the dual lattices of the lattices $W L_c$.
L₀ is a normal subgroup of G, because P maps it onto itself, and every H with
$T(H) \supseteq L_c$ contains it, since $L_0 \subseteq L_c$. So the
subgroups that fit the cell are exactly the subgroups of the finite group
$G/L_0$ that contain $L_c/L_0$. For Pm3̄m with the doubled cell 2a, 2b, 2c, or
with the a + c, 2b, −a + c cell of the orthorhombic perovskites, L₀ is 2L and
$G/L_0$ has order 48 · 8 = 384. L₀ is not 2L for every cell: for the R-point
cell b + c, a + c, a + b it is that face-centred lattice itself, index 2.

The subgroups are found by cyclic extension {cite}`neubuser1960`. From each
subgroup H found, and each g in the normaliser of H whose order modulo H is a
prime p,

```{math}
:label: sub-cyclic

K \;=\; \langle H, g \rangle \;=\; \bigcup_{j=0}^{p-1} g^{j} H ,
\qquad g H g^{-1} = H, \quad g^{p} \in H ,
```

{source}`rietx.crystallography.representation.subgroups.in_cell`

is a subgroup with H normal in it at index p. The search starts from
$L_c/L_0$ and is complete. $G/L_0$ is solvable, because every
crystallographic point group is a subgroup of m3̄m ≅ S₄ × C₂ or of
6/mmm ≅ D₆ × C₂, both solvable, and $L/L_0$ is abelian. In a solvable group
a subnormal series refines to one whose every step is normal of prime index,
and $L_c/L_0$ is subnormal in any H that contains it, through the abelian
group of H's translations. So a chain of such steps leads to every H.

The subgroups are then grouped into G-conjugacy classes, and each class lists
its conjugates in the cell, the members whose lattice contains $L_c$. The domains
of one distortion are related by operations of G that the distortion loses
{cite}`campbell2006` (§ 4.6), so their groups are conjugates of H. The number of
domain states is the index of H in G, not the number of conjugates
{cite}`wondratschek2011` (Lemma 1.2.7.2.2): P4mm in Pm3̄m's own cell has index 6
and three conjugates, each the group of two antiparallel states. The (P, p) of a
class is checked exactly as above, and a proper operation of G carries it onto
each conjugate. A conjugate that only an improper operation reaches is checked
on its own. In a centrosymmetric parent a class whose type is one of a pair of
enantiomorphs holds both, since an improper operation of G carries one onto the
other: in Fd3̄m's cubic cell one class of index 8 holds four P4₃32 and four
P4₁32. P2₁3 is not one of such a pair, so all eight members of its class are P2₁3.

The counts for the cells the tests pin: Pm3̄m has 98 subgroups in 33 classes in
its own cell (the subgroups of m3̄m), 1199 in 694 in the a + c, 2b, −a + c cell
and 7082 in 1427 in the 2a, 2b, 2c cell; Fd3̄m has 600 in 99 in its
conventional cell.

The listing holds two tables of $\lvert G/L_0 \rvert^2$ integers, so their size is known from the
cell before it starts. A cell whose tables would need more than {{ SUBGROUP_TABLE_GIB }} GiB, that is
a $G/L_0$ of order above {{ SUBGROUP_MAX_ORDER }}, is refused with its size, and `max_table_bytes=`
raises the limit. The order is large where the point group does not keep the cell, because L₀ is
then a small part of $L_c$: for Pm3̄m in 2a, 2b, 5c it is 10L, $G/L_0$ has order 48 000 and the
tables would need 17 GiB. In 2a, 2b, 6c L₀ is 6L, the order is 10 368 and the listing runs.
Nothing limits the time or the number of subgroups, which is not known beforehand: Pm3̄m has
122 255 in 4a, 4b, 4c, where the subgroups and not the tables set the peak, 1.5 GiB.

The listing is group theory alone: it reads no atoms, so it
lists a subgroup that no displacement of a given structure can realise like any
other, and it ranks nothing.

## Wyckoff positions from the operations

Two points lie on the same Wyckoff position of G when their site-symmetry
groups are conjugate in G {cite}`souvignier2016` (§ 1.4.4.2). The positions
are found from the operations alone. Every fixed coordinate of a special
position in an ITA setting is a multiple of 1/24, so the 1/24 grid of the
conventional cell meets every position. Its orbits under G are then joined
exactly. A point x lies on the position of a point z when an image of x has
z's site symmetry and lies on its fixed component:

```{math}
:label: sub-fixed

(W_s - I)\,(\mathbf{x} + \mathbf{u}) \;=\; -\mathbf{w}_s
\quad \text{for every } (W_s, \mathbf{w}_s) \in S_G(\mathbf{z}),
\qquad \mathbf{u} \in \mathbb{Z}^3,
```

{source}`rietx.crystallography.representation.subgroups.wyckoff_positions`

where $S_G(\mathbf{z})$ is the site-symmetry group of z, its operations
written with their full translations, and the images of z under G stand in
for those of x. The test is an integer linear system, so a fixed line that
meets the cell as two segments a lattice translation apart is still one
position. Over the 230 types the positions number 1731, ITA's total, and every
one of spglib's 530 Hall settings of a type gives the positions of its default
setting.

The letters are ITA's labelling convention, not theory, and are taken from
spglib {cite}`togo2024`. spglib names an atom in its own standardised frame,
which can differ from the input by an element of the affine normaliser even
when the input is already in the setting asked for: in 17 monoclinic Hall
settings it permutes letters. A letter is therefore given to the position that
holds the atom's image in that frame, not the atom's own. A group in none of
the 530 settings takes its letters through the (P, p) to spglib's default
setting, and the result names that (P, p).

## Splitting a Wyckoff position

In a subgroup H the G-orbit of a point can split into several H-orbits, and
each can lose site symmetry {cite}`aroyo2011bilbao` (§ 1.7.4). For each
position of G, a point with generic free parameters is taken. Its G-orbit,
modulo H's lattice, is divided into H-orbits, and each H-orbit is carried by
(P, p) into H's setting and identified there with the test above. Every
G-orbit is shared out in full, so on every row

```{math}
:label: sub-mult

\sum_j m_H(W_j) \;=\; m_G(W)\,\lvert\det \mathsf{P}\rvert ,
```

{source}`rietx.crystallography.representation.subgroups.wyckoff_splitting`

with m the multiplicities in each group's conventional cell.

The H labels belong to the (P, p) that states H. Another (P, p), related to it
by H's affine normaliser, can permute them within a Wyckoff set
{cite}`muller2011guide` (§ 3.1.1.6.5), so the result carries its (P, p)
beside the labels. The tests pass A1's own (P, p) and reproduce A1's printed
splittings: AlB₂ to ZrBeSi and to CaIn₂, pyrite to PdS₂ and NiAsS, PdS₂ to
PtGeSe, rutile to trirutile {cite}`muller2011relating`, Cmmm to its two Immm
with 2c and in the Bmmm setting, and the series formulas for I4̄m2 with $p\mathbf{a}, p\mathbf{b}, \mathbf{c}$
and P4₂/n with $\mathbf{a}, \mathbf{b}, p\mathbf{c}$ in both origin choices at p = 3, 5 and 7
{cite}`muller2011guide`. Over the 230 types at index at most 4, every one of
the 33 792 rows conserves multiplicity.

## A phase in its standard setting

The same (P, p) moves a whole phase, not only its group. A phase restated in
new axes keeps every atom and every structure factor, and each quantity goes
as its kind:

```{math}
:label: sub-basis

G' = \mathsf{P}^{\mathsf{T}} G\, \mathsf{P}, \qquad
\mathbf{x}' = \mathsf{P}^{-1}(\mathbf{x} - \mathbf{p}), \qquad
\mathbf{h}' = \mathsf{P}^{\mathsf{T}} \mathbf{h}, \qquad
U^{*\prime} = \mathsf{P}^{-1} U^{*} \mathsf{P}^{-\mathsf{T}},
```

{source}`rietx.crystallography.setting.change_basis`

with G the direct metric, x an atom's fractions, h a reflection's indices and
U* = U^ij a*ᵢa*ⱼ the fractional form of a displacement tensor
{cite}`wondratschekaroyo2011` (equations 2.1.3.3–2.1.3.9). Every column of P must
be a lattice translation of the group, so the new cell is a cell of the
crystal; a supercell's extra translations become centrings, and the phase's
scale is multiplied by (V/V′)² so that a pattern computed from it is unchanged.
The tests hold $|F(h')|^2 = (\det P)^2\,|F(h)|^2$ reflection by reflection.
Each coordinate, cell parameter and tensor component keeps its refine setting
(`vary`). Where P mixes axes, the numbers it mixes share one: fixed if any of
them was fixed, else refined if any was set to refine, else left to the plan.

`standard_setting` applies the setting and cell rules of Parthé and Gelato's
standardisation {cite}`parthe1984` (pp. 172–173). Rule 2 is ITA's standard
setting: unique axis b with cell choice 1, the obverse hexagonal cell of an R
lattice, origin choice 2 where ITA gives two, and of an enantiomorphic pair
the member with the smaller screw index, the structure then its mirror image
and the result saying so, but only when `smaller_screw=True` asks for it; by
default the input's hand is kept. The group step is the one standardising step above, given
the Hall number of the target setting, because spglib's default for the
two-origin types is origin choice 1. Rule 3 is the cell: the Niggli cell for a
triclinic group; for a monoclinic P group without a glide, the shortest a and c
normal to b with a ≤ c and β ≥ 90°; for a monoclinic group with a glide or a
C lattice, the "best" cell for cell choice 1 {cite}`parthe1985`; for an
orthorhombic group, a ≤ b ≤ c over the axis permutations its affine normaliser
contains {cite}`burzlaff1980`, computed from the operations (six for P2₁2₁2₁, two for Cmmm, three
cyclic ones for $Pbca$, one for $Pnma$). The best cell keeps the standard symbol
and has the shortest a and c normal to b that allow it, with β ≥ 90°. Writing
$a' = pa + qc$ and $c' = ra + sc$, the glide groups $Pc$, $P2/c$ and $P2_1/c$ allow
$p$ odd and $r$ even, and the five C groups allow $q$ even and $s$ odd (Table 1 there,
p. 146). Each set of bases is a group, so the cell is reached by repeated
steps a′ = a + kc or c′ = c + ma of the allowed parity, each kept only if it
shortens an axis, which is the paper's own procedure (p. 145). There is no
a ≤ c order, because exchanging a and c leaves cell choice 1. For Cc and C2/c
a step with r odd moves the origin (by 0, ¼, 0 or ¼, ¼, 0); the shift is
solved exactly from the operations, and the tests hold the paper's three
worked examples (p. 147) to their printed matrices, cells and shifts. The
representative coordinates, the standardisation parameter Γ and the atom
order (rules 4–6) are not applied.
