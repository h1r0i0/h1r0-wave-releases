# WAVE-003-HID-01 · P0 · ready for review

Connectivity → Architect, agent/connectivity-wave-p0 → development.
Base a74f5e6a543f1e309830eb77ac3252d28c6402f9. Scope limited to
`battery_fields` in standard_battery.py and tests/test_hid.py.

The HID Main item flags were checked only for Data and Variable.
Bit 2 marks a change since the preceding report. Accepting that delta
as an absolute charge could display an invented percentage. The parser
now requires Absolute too, preserving offsets and report lengths.
Battery System usage 0x64 (RelativeStateOfCharge) remains supported
when the report carries an absolute percentage.

| Synthetic report | Before | Expected and observed after |
|---|---|---|
| Input 01 05, only delta | 5 | None, no input read, cached unsupported descriptor |
| Feature 06 05 49, delta then level | 5 | 73, one read of 3 bytes |

Linux CPython 3.12.14. Normal discovery blocked by missing hidapi.
In the following isolated process the import is stubbed, and the tests
mock device I/O. For the red run put tests/test_hid.py on the base and
use pattern test_hid.py. Both assertions failed (5 is not None, 5 != 73).
After the change both passed, then all seven passed in 0.003 s.
No runtime dependency changes.

```sh
python -B - <<'PY'
import sys, types, unittest
sys.modules['hid'] = types.SimpleNamespace(device=None)
suite = unittest.defaultTestLoader.discover('tests', 'test_*.py')
sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
PY
```

Next run normal discovery with hidapi on Windows and validate unknown
and supported devices across disconnect and reconnect. Hardware BLOCKED.
No candidate rounds counted.
