#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Negative admission-evidence tests using the archived hardware observation."""
import importlib.util
import pathlib
import sys

script = pathlib.Path(__file__).with_name("wifi-runtime-grant-audit.py")
spec = importlib.util.spec_from_file_location("audit", script)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: test-wifi-runtime-grant-audit.py CONFIG OWNER_LOG")
    cfg = pathlib.Path(sys.argv[1]).read_text()
    log = pathlib.Path(sys.argv[2]).read_text()
    values, blockers = audit.config_state(cfg)
    assert blockers == ["DEVMEM", "DEBUG_FS"]
    assert audit.observation(log, values)["lp_waiti"] == "1"
    tests = [
        ("config-duplicate", lambda: audit.config_state(cfg + "\nCONFIG_DEVMEM=y\n")),
        ("config-missing-required", lambda: audit.config_state(cfg.replace(
            "CONFIG_SMP=y", "# CONFIG_SMP is not set"))),
        ("config-missing-devmem", lambda: audit.config_state(cfg.replace("CONFIG_DEVMEM=y", ""))),
        ("drift", lambda: audit.observation(log.replace(
            "lp_wakeup=00000000", "lp_wakeup=00000001", 1), values)),
        ("missing-marker", lambda: audit.observation(log.replace(
            "S31_RUNTIME_AUDIT_PASS", "REMOVED"), values)),
        ("missing-veto", lambda: audit.observation(log.replace(
            "S31_OWNER_PM_VETO_PASS", "REMOVED"), values)),
        ("missing-detach", lambda: audit.observation(log.replace(
            "S31_OWNER_CLEAN_DETACH_PASS", "REMOVED"), values)),
        ("decoded-field-mismatch", lambda: audit.observation(log.replace(
            "lp_waiti=1", "lp_waiti=0"), values)),
        ("all-ones-register", lambda: audit.observation(log.replace(
            "lp_pwr0=1ff00001", "lp_pwr0=ffffffff"), values)),
        ("config-log-mismatch", lambda: audit.observation(log, dict(values, DEVMEM="n"))),
    ]
    for name, run in tests:
        try:
            run()
        except ValueError:
            print("PASS reject", name)
        else:
            raise RuntimeError("unexpected acceptance " + name)
    print("NEGATIVE_EVIDENCE_TESTS_PASS", len(tests))


if __name__ == "__main__":
    main()
