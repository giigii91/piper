"""Reproducible spectral research on labelled audio segments."""

__version__ = "2.6.2"
# Revision of the optimization and decision algorithm inside a version. A research journal is
# resumed only by the revision that wrote it, so results of the 2.6.1 optimizer (zero decisions,
# epoch-blind early stopping) are never mixed with re-evaluated ones; replay them with --from-results.
ALGORITHM_REVISION = "2.6.2-adaptive-optimizer"
