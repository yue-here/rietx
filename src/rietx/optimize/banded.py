"""Least squares on a design whose columns are local, without forming it.

A powder pattern's per-reflection columns are zero outside their peak's
window, so with the peaks in order the design is banded.
:func:`banded_lstsq` reduces it to a triangle by orthogonal transforms, a
range of rows at a time, and hands the triangle to :func:`.lapack.lstsq`.
This is the sequential QR of Lawson & Hanson (1974, *Solving Least Squares
Problems*, ch. 27; Björck 1996, *Numerical Methods for Least Squares
Problems*, ch. 6), and it reads each row once.

**The answer is the dense call's, to rounding.**  An orthogonal transform from
the left moves neither a singular value nor a right singular vector.  So
``rcond`` cuts the triangle where it cuts the design, and a rank-deficient
design keeps its minimum-norm solution.

The normal equations would be cheaper and are not used.  They square the
condition number, so a cut at ``rcond`` 1e-6 sits at 1e-12 of the largest
eigenvalue, four decades above rounding.  On the strain report's designs that
exchanged directions at the cut and moved a peak's amplitude by up to half its
size (WP-1335).
"""

from __future__ import annotations

import numpy as np

from . import lapack


def _triangle(blocks: list[tuple[int, np.ndarray]], b: np.ndarray
              ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(R, Qᵀb, order) of the design, its blocks taken in ``order``.

    ``order`` is by last row, so the blocks that a range of rows finishes are
    the first of those it touches, and their rows of R are final.  A range
    ends at the first finished block that leaves it as many new rows as the
    columns it touches, so the rows carried in at most double its work.
    """
    k = blocks[0][1].shape[1]
    start = np.array([lo for lo, _ in blocks])
    stop = start + np.array([len(v) for _, v in blocks])
    order = np.lexsort((start, stop))
    start, stop = start[order], stop[order]
    starts, n = np.sort(start), len(order)
    r = np.zeros((min(len(b), k * n), k * n))
    c = np.zeros(len(r))
    carry, carried = np.zeros((0, 1)), np.zeros(0, dtype=np.int64)
    done = row = at = 0
    while done < n:
        touched = np.searchsorted(starts, stop[done:]) - done
        enough = np.nonzero(stop[done:] - row >= k * touched)[0]
        end = int(stop[done + enough[0]] if len(enough) else stop[-1])
        finished = int(np.searchsorted(stop, end, side="right"))
        touch = done + np.nonzero(start[done:] < end)[0]
        cols = (k * touch[:, None] + np.arange(k)).ravel()
        m = np.zeros((len(carry) + end - row, len(cols) + 1))
        m[:len(carry), np.append(np.searchsorted(cols, carried), len(cols))] = carry
        new = m[len(carry):]
        for i, j in enumerate(touch):
            lo, hi = max(start[j], row), min(stop[j], end)
            if hi > lo:
                new[lo - row:hi - row, k * i:k * (i + 1)] = \
                    blocks[order[j]][1][lo - start[j]:hi - start[j]]
        new[:, -1] = b[row:end]
        # the row past the last column is the part of b no column reaches
        t = np.linalg.qr(m, mode="r")[:len(cols)]
        n_final = k * (finished - done)
        final, carry = t[:n_final], t[n_final:, n_final:]
        r[at:at + len(final), cols] = final[:, :-1]
        c[at:at + len(final)] = final[:, -1]
        at += len(final)
        carried, done, row = cols[n_final:], finished, end
    return r[:at], c[:at], order


def banded_lstsq(blocks: list[tuple[int, np.ndarray]], b: np.ndarray,
                 rcond: float) -> np.ndarray:
    """``np.linalg.lstsq(design, b, rcond)``'s solution, one row per block.

    Each block is ``(first row, values)``, its ``values`` (rows × k) with the
    same k in every block, and zero elsewhere.  The cost is
    rows × (columns sharing a row)² for the reduction and the cube of all the
    columns for the triangle's solve; the memory is twice the triangle.  Raises
    ``LinAlgError`` where the dense call does.
    """
    r, c, order = _triangle(blocks, b)
    x = lapack.lstsq(r, c, rcond=rcond)[0]
    out = np.empty((len(blocks), blocks[0][1].shape[1]))
    out[order] = x.reshape(out.shape)
    return out
