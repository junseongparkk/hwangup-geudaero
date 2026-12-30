#!/usr/bin/env python3
"""GitHub Actions 실행 1회를 data/refresh-run.json 에 기록한다.

화면의 '주간 자동 갱신' 줄과 README 근거가 매 실행마다 최신 상태로 남도록,
빌드 단계에서 scripts/build_site.py 가 빌드 직전에 이 스크립트를 부른다.
로컬에서 환경변수가 없으면 아무것도 바꾸지 않는다.
"""
from __future__ import annotations

import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "data" / "refresh-run.json"


def _kst(dt: datetime.datetime) -> str:
    return (dt + datetime.timedelta(hours=9)).strftime("%Y-%m-%d %H:%M KST")


def _guess_fetch_step(root: Path) -> str:
    """FETCH_STEP 환경변수가 없을 때: 이번 실행에서 data/ 스냅샷이 바뀌었으면 fetched, 아니면 skipped_no_secret."""
    try:
        out = subprocess.run(
            ["git", "status", "--porcelain", "--", "data"],
            cwd=root, capture_output=True, text=True, timeout=20,
        ).stdout
    except Exception:
        return ""
    changed = [ln for ln in out.splitlines() if ln.strip() and "refresh-run.json" not in ln]
    return "fetched" if changed else "skipped_no_secret"


def main() -> int:
    run_id = os.environ.get("GITHUB_RUN_ID", "").strip()
    if not run_id:
        print("GITHUB_RUN_ID is not set — skipped (local run).")
        return 0
    doc = json.loads(TARGET.read_text(encoding="utf-8")) if TARGET.exists() else {}
    event = os.environ.get("GITHUB_EVENT_NAME", "") or "workflow_dispatch"
    sha = os.environ.get("GITHUB_SHA", "")
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com").rstrip("/")
    repo = os.environ.get("GITHUB_REPOSITORY", "junseongparkk/hwangup-geudaero")
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    fetch_step = os.environ.get("FETCH_STEP", "").strip()
    if not fetch_step and event == "schedule":
        fetch_step = _guess_fetch_step(ROOT)
    rec = {
        "id": int(run_id) if run_id.isdigit() else run_id,
        "event": event, "status": "completed", "conclusion": "success",
        "created_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "created_kst": _kst(now),
        "head_sha": sha, "url": f"{server}/{repo}/actions/runs/{run_id}",
        "fetch_step": fetch_step,
    }
    if event == "schedule":
        doc["last_scheduled"] = dict(rec, note=(
            "예약 실행 — GENRANK_API_KEY 시크릿이 설정돼 있으면 scripts/fetch_genrank.py 로 새 측정 주를 수집하고, "
            "없으면 'skipping fetch, using the committed snapshot' 로 체크인 스냅샷을 다시 빌드·배포한다."
            if fetch_step != "fetched" else "예약 실행 — 새 측정 주를 수집해 다시 빌드·Pages 배포."))
    doc["last_run"] = dict(rec, note="main 푸시 또는 예약으로 실행된 같은 워크플로 — 빌드·QA·Pages 배포.")
    recent = [r for r in (doc.get("recent_runs") or []) if r.get("id") != rec["id"]]
    doc["recent_runs"] = [rec] + recent[:5]
    doc["recorded_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    TARGET.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"recorded run {run_id} ({event}) → {TARGET}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
