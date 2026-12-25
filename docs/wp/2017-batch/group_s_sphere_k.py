"""WP-2017 group S: the half-width Scherrer constant of a sphere, derived.

Langford & Wilson (1978) J. Appl. Cryst. 11, 102-113, p. 107 print
"For spherical crystallites (all reflexions) K_w = 0.8290, K_beta = 1.0747,
..., K_w/K_beta = 0.8300", with the size taken as the cube root of the
crystallite volume (their p).  0.8290/1.0747 is 0.7714, not 0.8300.  This
script integrates the sphere's size-broadened profile and finds K_w = 0.8920
against p, so the printed 0.8290 transposes two digits and the paper's own
ratio is right.  Against the diameter the constants are 1.1067 and 4/3.

Run: .venv/bin/python docs/wp/2017-batch/group_s_sphere_k.py  (under a second)
"""
import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq

# common-volume function of a sphere of diameter 1 (Stokes & Wilson 1942)
A = lambda t: 1 - 1.5 * t + 0.5 * t**3  # noqa: E731
I = lambda s: 2 * quad(lambda t: A(t) * np.cos(2 * np.pi * s * t), 0, 1, limit=200)[0]  # noqa: E731, E741

I0 = I(0.0)
fwhm = 2 * brentq(lambda s: I(s) - I0 / 2, 1e-6, 2.0)
beta = 1.0 / I0  # the profile's area is A(0) = 1
p = (np.pi / 6) ** (1 / 3)  # cube root of the volume of a sphere of diameter 1

print(f"against the diameter: K_w = {fwhm:.4f}, K_beta = {beta:.4f}")
print(f"against p:            K_w = {fwhm * p:.4f}, K_beta = {beta * p:.4f}")
print(f"K_w / K_beta = {fwhm / beta:.4f}")
