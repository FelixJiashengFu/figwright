"""Compatibility shim for ``figwright.plot``.

The plotting implementation lives in ``figwright.plotting.plot``. Aliasing
``sys.modules[__name__]`` keeps attribute reads and monkeypatches on
``figwright.plot`` completely transparent.
"""

from __future__ import annotations

import sys

from .plotting import plot as plot_impl

sys.modules[__name__] = plot_impl
