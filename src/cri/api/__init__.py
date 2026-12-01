"""HTTP API in front of the CRI engine (ADR 0010, ADR 0012).

A thin layer: it receives requests, calls existing engine functions and returns JSON.
It contains no business calculation. Requires the ``api`` dependency group.
"""

from cri.api.app import create_app

__all__ = ["create_app"]
