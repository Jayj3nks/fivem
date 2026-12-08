#!/usr/bin/env python3
"""
Idempotent VPS upstream configuration reconciliation script.
Reconciles upstream Qbox / knb_cad / pma-voice / server.cfg knobs with
srp_config's approved 'balanced_community' profile and verified FiveM OneSync
best practices so zero silent contradictions exist.

Safe to run repeatedly (strictly no-op when already applied).
Never modifies or prints license keys, database passwords, or sv_master1.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path


def patch_file(path: Path, fn, label: str) -> bool:
    if not path.is_file():
        print(f"SKIP ({label}): missing {path}")
        return False
    original = path.read_text(encoding="utf-8")
    updated = fn(original)
    if updated == original:
        print(f"OK   ({label}): already up to date")
        return False
    path.write_text(updated, encoding="utf-8")
    print(f"EDIT ({label}): updated {path}")
    return True


def patch_qbx_core_server(txt: str) -> str:
    txt = re.sub(
        r"moneyTypes\s*=\s*\{\s*cash\s*=\s*\d+\s*,\s*bank\s*=\s*\d+\s*,\s*crypto\s*=\s*\d+\s*\}",
        "moneyTypes = { cash = 2500, bank = 12500, crypto = 0 }",
        txt,
        count=1,
    )
    txt = re.sub(
        r"paycheckTimeout\s*=\s*\d+",
        "paycheckTimeout = 15",
        txt,
        count=1,
    )
    return txt


FIRE_JOB_BLOCK = """    ['fire'] = {
        label = 'San Andreas Fire Rescue',
        type = 'ems',
        defaultDuty = true,
        offDutyPay = false,
        grades = {
            [0] = {
                name = 'Probationary Firefighter',
                payment = 60
            },
            [1] = {
                name = 'Firefighter',
                payment = 85
            },
            [2] = {
                name = 'Captain',
                payment = 120
            },
            [3] = {
                name = 'Fire Chief',
                isboss = true,
                bankAuth = true,
                payment = 155
            },
        },
    },
"""


def patch_qbx_core_jobs(txt: str) -> str:
    if "['fire']" in txt or "fire = {" in txt:
        return txt
    anchor = "    ['realestate'] = {"
    if anchor not in txt:
        raise RuntimeError("Could not locate ['realestate'] anchor in qbx_core/shared/jobs.lua")
    return txt.replace(anchor, FIRE_JOB_BLOCK + anchor, 1)


def patch_knb_cad_config(txt: str) -> str:
    # Add sasp & fire to Config.Departments
    if "sasp      =" not in txt and "sasp =" not in txt:
        anchor = "    bcso      = {"
        idx = txt.find(anchor)
        if idx != -1:
            eol = txt.find("\n", idx)
            sasp_line = (
                "    sasp      = { name = 'SAN ANDREAS STATE POLICE',        short = 'SASP', "
                "color = '#243447', theme = 'sahp', motto = 'HONOR · INTEGRITY · DUTY',    "
                "pages = ALL_PAGES, reports = ALL_REPORTS },\n"
            )
            txt = txt[: eol + 1] + sasp_line + txt[eol + 1 :]

    if "fire      =" not in txt and "fire =" not in txt:
        anchor = "    ambulance = {"
        idx = txt.find(anchor)
        if idx != -1:
            eol = txt.find("\n", idx)
            fire_line = (
                "    fire      = { name = 'SAN ANDREAS FIRE RESCUE',         short = 'SAFR', "
                "color = '#a3320b', pages = { 'dash', 'map', 'units' }, reports = {} },\n"
            )
            txt = txt[: eol + 1] + fire_line + txt[eol + 1 :]

    # Add sasp & fire to Config.Jobs
    m = re.search(r"Config\.Jobs\s*=\s*\{([^\}]*)\}", txt)
    if m:
        body = m.group(1)
        if "sasp" not in body or "fire" not in body:
            new_line = (
                "Config.Jobs = { police = true, sheriff = true, highway = true, "
                "bcso = true, sasp = true, ambulance = true, fire = true }"
            )
            txt = txt[: m.start()] + new_line + txt[m.end() :]
    return txt


def patch_trucker_server(txt: str) -> str:
    return re.sub(r"paymentTax\s*=\s*\d+", "paymentTax = 6", txt, count=1)


def patch_garbage_server(txt: str) -> str:
    return re.sub(r"itemRewardChance\s*=\s*\d+", "itemRewardChance = 15", txt, count=1)


def patch_voice_cfg(txt: str) -> str:
    return re.sub(
        r'setr\s+voice_defaultRadio\s+"[^"]+"',
        'setr voice_defaultRadio "CAPITAL"',
        txt,
        count=1,
    )


SRP_ENSURE_BLOCK = """# Custom original modules (synced from repo resources/[custom])
setr srp_economy_profile "balanced_community"
set srp_security_enforce "true"
ensure srp_config
ensure srp_security
ensure srp_telemetry
ensure srp_skills
ensure srp_groups
ensure srp_civic_rep
ensure srp_onboarding
ensure srp_dispatch_lite
ensure srp_reports
ensure srp_rentals
ensure srp_activities
ensure srp_venues
ensure srp_leisure
ensure srp_sports
ensure srp_underworld
ensure srp_doj
ensure srp_families
"""


def patch_server_cfg(txt: str) -> str:
    # Mode 2 protects occupied/owned vehicles while allowing towing, lockpicking, boosting & key handshakes
    txt = re.sub(
        r"set\s+sv_filterRequestControl\s+\d+",
        "set sv_filterRequestControl 2",
        txt,
        count=1,
    )
    txt = re.sub(
        r"set\s+sv_requestParanoia\s+\d+",
        "set sv_requestParanoia 1",
        txt,
        count=1,
    )
    # Replace default Qbox MOTD with helpful onboarding welcome hint
    motd_new = (
        "setr qbx:motd \"<p style='padding: 1rem; background-color: #141517; border: 1px solid #373a40; "
        "border-radius: 0.5rem; text-align: center;'><span style='color: rgb(241, 229, 66); font-weight: bold;'>"
        "Welcome to the City!</span><br>Type <b>/guide</b> for your starter checklist &amp; bonus, "
        "<b>/keys</b> for controls, or <b>/rentals</b> for a starter ride.</p>\""
    )
    if "Welcome to Qbox!" in txt:
        txt = re.sub(r'^setr\s+qbx:motd\s+".*"$', motd_new, txt, flags=re.M)

    # Update custom ensure block cleanly
    block_pat = re.compile(
        r"# Custom original modules \(synced from repo resources/\[custom\]\)\n(?:(?:setr?\s+srp_|ensure\s+srp_)[^\n]*\n)+",
        re.M,
    )
    if block_pat.search(txt):
        txt = block_pat.sub(SRP_ENSURE_BLOCK, txt, count=1)
    return txt


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--server-data",
        type=Path,
        default=Path("/opt/fivem/server-data"),
        help="Path to FXServer server-data directory",
    )
    args = parser.parse_args()
    sd = args.server_data
    res = sd / "resources"

    changed = 0
    changed += int(patch_file(res / "[qbx]" / "qbx_core" / "config" / "server.lua", patch_qbx_core_server, "qbx_core starter money & paycheck"))
    changed += int(patch_file(res / "[qbx]" / "qbx_core" / "shared" / "jobs.lua", patch_qbx_core_jobs, "qbx_core fire job"))
    changed += int(patch_file(res / "[standalone]" / "knb_cad" / "config.lua", patch_knb_cad_config, "knb_cad sasp & fire depts"))
    changed += int(patch_file(res / "[qbx]" / "qbx_truckerjob" / "config" / "server.lua", patch_trucker_server, "qbx_truckerjob 6% tax"))
    changed += int(patch_file(res / "[qbx]" / "qbx_garbagejob" / "config" / "server.lua", patch_garbage_server, "qbx_garbagejob 15% reward"))
    changed += int(patch_file(sd / "voice.cfg", patch_voice_cfg, "pma-voice radio key"))
    changed += int(patch_file(sd / "server.cfg", patch_server_cfg, "server.cfg hardening & srp_* ensure order"))

    print(f"Done. {changed} file(s) modified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
