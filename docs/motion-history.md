# WAVE-005-HIT · P1 · ready for review

Desktop UI → Architect, agent/desktop-ui-motion02 → development.
Base a74f5e6a543f1e309830eb77ac3252d28c6402f9. Files: history_panel.py and test_history_hit.py.

With 12 synthetic tracks, HistoryPanel.hit(100,322) returned history:6
despite only six visible rows. At (0,90) it returned history:0. The old
vertical limit used the row text origin instead of the button top, and
there was no check for horizontal margins or inter-row spacing.

Logical coordinates, schematic only. For visible i = 0…5, button bounds
are x ∈ [14,366), y ∈ [76+41i,113+41i). The four-unit gaps and footer
are inactive. Paint and hit now share dimensions. No visual redesign.

Linux CPython 3.12.14, simulated imports, real hit logic. Before the fix,
two tests failed at the coordinates above and the scrolled case passed.
Afterwards all three passed (0.002 s). Gaps, fractional edges, scroll,
empty and partial pages covered. Local reproduction from repository root:

```sh
python -B - <<'PY'
import sys, unittest
from unittest.mock import MagicMock
for m in ['PySide6.QtCore','PySide6.QtGui','miniplayer.ui.surface','miniplayer.settings','miniplayer.utils','miniplayer.core.state','miniplayer.config']:
    sys.modules[m]=MagicMock()
sys.modules['miniplayer.config'].W=380
sys.exit(not unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover("tests", "test_history_hit.py")).wasSuccessful())
PY
```

Next run normal Windows unittest discovery with PySide6. DQC to capture
hover/click and scroll at 100/200% DPI in both themes, verify that no
track opens from these margins and that visible tracks remain selectable.
Physical and visual checks BLOCKED. Neither acceptance series advanced.
