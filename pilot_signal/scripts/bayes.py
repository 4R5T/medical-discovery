"""Empirical-Bayes beta-binomial shrinkage for response rates."""
from __future__ import annotations

import numpy as np
from scipy import optimize, special, stats

HEME = {"lymphoma", "hodgkin", "cll", "aml", "all", "cml", "mds", "myeloma", "mpn"}


def fit_beta_binomial(r: np.ndarray, n: np.ndarray) -> tuple[float, float]:
    """Max marginal likelihood (a, b) for r_i ~ BetaBinomial(n_i, a, b)."""
    r = np.asarray(r, float); n = np.asarray(n, float)

    def nll(theta):
        a, b = np.exp(theta)
        return -np.sum(special.betaln(r + a, n - r + b) - special.betaln(a, b))

    m = max(r.sum() / n.sum(), 1e-3)
    res = optimize.minimize(nll, x0=np.log([m * 5, (1 - m) * 5]), method="Nelder-Mead", options={"maxiter": 4000})
    a, b = np.exp(res.x)
    return float(a), float(b)


def posterior(r, n, a: float, b: float, threshold: float = 0.20):
    """Posterior mean and P(rate >= threshold) under Beta(a, b) prior."""
    r = np.asarray(r, float); n = np.asarray(n, float)
    pa, pb = a + r, b + n - r
    return pa / (pa + pb), stats.beta.sf(threshold, pa, pb)


def priors_by_domain(df) -> dict[str, tuple[float, float]]:
    out = {}
    for dom in ("solid", "heme"):
        sub = df[df.domain == dom]
        out[dom] = fit_beta_binomial(sub.responders.values, sub.evaluable.values)
    return out


def domain_of(coarse: str) -> str:
    return "heme" if coarse in HEME else "solid"
