"""The phone page: a small web page for submitting a proposal and reading verdicts from a phone.

    python -m integrations.phone.server      # or tools\\launchers\\start_phone_page.cmd

People sign in with their CONSENSUS operator profile and PIN (docs/OPERATOR_LOCK.md); there is no
separate password. A proposal becomes an ordinary tribunal ticket (integrations.mcp.tribunal_job)
with the operator's name on it, so one deliberation runs at a time, shared with every other entry.
The page lists only tickets submitted through it, with a verdict summary and no raw model output.

It listens on 127.0.0.1 unless CONSENSUS_PHONE_HOST names a private address; "tailscale" picks this
PC's Tailscale address. "tailscale-serve" (10.20.1, the launcher's choice) listens on 127.0.0.1 only and has
Tailscale pass connections to this PC's Tailscale address on to it (Tailscale Serve): the Windows firewall
blocked the phone on the Tailscale network, and a firewall rule needs an administrator. It must never face the
open internet: the connection is plain HTTP and a PIN is short. Full guide: docs/PHONE_ACCESS.md.
"""
from __future__ import annotations

import os
import secrets
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from fastapi import Response  # module level: route annotations are resolved from here
from pydantic import BaseModel, Field

from config.version import SYSTEM_VERSION
from core import identity
from core.identity.store import IdentityError, PIN_MAX_LENGTH
from integrations.mcp import tribunal_job

HOST_ENV = "CONSENSUS_PHONE_HOST"
PORT_ENV = "CONSENSUS_PHONE_PORT"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8891
COOKIE = "consensus_phone"
SESSION_SECONDS = 12 * 60 * 60
MAX_SESSIONS = 64
WRONG_PIN_DELAY = 1.0  # seconds, on top of the growing wait kept with the profile
RECENT_LIMIT = 20
MAX_QUESTION_CHARS = tribunal_job.MAX_QUERY_CHARS
TAILSCALE_POLL_SECONDS = 5.0  # how often a start at Windows sign-in looks again for Tailscale's address
SERVE_HOST = "tailscale-serve"  # 10.20.1: listen on this PC only; Tailscale Serve passes the phone's visits on
SERVE_SECONDS = 30  # time limit for the tailscale serve command


class Login(BaseModel):  # module level: FastAPI cannot see a request model defined inside a function here
    name: str = Field(..., min_length=1, max_length=64)
    pin: str = Field(..., min_length=1, max_length=PIN_MAX_LENGTH)


class Proposal(BaseModel):
    question: str = Field(..., min_length=1, max_length=MAX_QUESTION_CHARS)
    proposal_only: bool = False  # 10.16.0: the voters read only the question (no earlier votes, references or news)


class Answer(BaseModel):
    answer: str = Field("", max_length=tribunal_job.MAX_ANSWER_CHARS)
    stop: bool = False
    question_set: Optional[str] = Field(None, max_length=64)  # which questions the phone was showing (proposal 106)


class Sessions:
    """Who is signed in on which phone. Kept in memory: closing the page server signs everyone out."""

    def __init__(self, clock: Callable[[], float] = time.time) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._sessions: Dict[str, tuple[str, float]] = {}

    def open(self, name: str) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            now = self._clock()
            self._sessions = {key: value for key, value in self._sessions.items() if value[1] > now}
            while len(self._sessions) >= MAX_SESSIONS:
                self._sessions.pop(min(self._sessions, key=lambda key: self._sessions[key][1]))
            self._sessions[token] = (name, now + SESSION_SECONDS)
        return token

    def name(self, token: str) -> Optional[str]:
        with self._lock:
            entry = self._sessions.get(token or "")
            if entry is None or entry[1] <= self._clock():
                self._sessions.pop(token or "", None)
                return None
            return entry[0]

    def close(self, token: str) -> None:
        with self._lock:
            self._sessions.pop(token or "", None)


def _view(record: Dict[str, Any]) -> Dict[str, Any]:
    view = {key: record[key] for key in ("ticket", "status", "requested_at", "started_at", "finished_at",
                                         "elapsed_minutes", "error", "submitted_by") if key in record}
    view["question"] = record.get("query", "")
    if record.get("cancel_requested") and record.get("status") in tribunal_job.ACTIVE:
        view["cancelling"] = True
    elif record.get("status") == "running" and record.get("detail"):
        # 10.2.0: the round, the voter answering and when progress last happened, not only "Deliberating".
        view["progress"] = str(record["detail"])[:200]
    if record.get("status") == "awaiting_answers":
        view["voter_questions"] = [{"agent": str(item.get("agent", "")), "asks": [str(ask) for ask in item.get("asks", [])]}
                                   for item in record.get("questions", []) if isinstance(item, dict)]
        if record.get("question_set"):
            view["question_set"] = str(record["question_set"])
    result = record.get("result")
    if isinstance(result, dict):
        view["result"] = {key: result.get(key) for key in ("verdict", "confidence", "reason", "next_steps")}
        if result.get("decision_points"):  # 10.16.0: what an approval settles and what the owner decides
            view["result"]["decision_points"] = result["decision_points"]
        if result.get("left_out"):  # 10.19.0: how many references and news items were kept from the voters
            view["result"]["left_out"] = str(result["left_out"])[:200]
        voters = [{"agent": str(agent), "vote": vote.get("vote"), "confidence": vote.get("confidence"),
                   "model": str(vote.get("model") or "")[:80], "backup": bool(vote.get("backup")),
                   **({"not_asked": True} if vote.get("not_asked") else {})}  # 10.20.2
                  for agent, vote in (result.get("votes") or {}).items() if isinstance(vote, dict)]
        if voters:  # 10.20.0 (proposal 48): which model answered for each voter, and whether it was a backup
            view["result"]["voters"] = voters
    return view


def recent_phone_tickets(jobs_dir: Path, status: Callable[..., Dict[str, Any]], limit: int = RECENT_LIMIT) -> List[Dict[str, Any]]:
    """Tickets submitted through the phone page, newest first. Guest tickets and the owner's
    desktop or MCP tickets carry no operator name and are not listed."""
    records = []
    for path in sorted(jobs_dir.glob("*.json"), key=lambda item: item.stat().st_mtime, reverse=True):
        try:
            record = status(path.stem, jobs_dir=jobs_dir)
        except (ValueError, OSError):
            continue
        if record.get("submitted_by") and not record.get("guest"):
            records.append(record)
    records.sort(key=lambda record: str(record.get("requested_at", "")), reverse=True)
    return [_view(record) for record in records[:limit]]


def create_app(*, jobs_dir: Path = tribunal_job.JOBS_DIR,
               start: Callable[..., Dict[str, Any]] = tribunal_job.start,
               status: Callable[..., Dict[str, Any]] = tribunal_job.status,
               answer: Callable[..., Dict[str, Any]] = tribunal_job.answer,
               cancel: Callable[..., Dict[str, Any]] = tribunal_job.cancel,
               sleep: Callable[[float], None] = time.sleep,
               sessions: Optional[Sessions] = None):
    from fastapi import Cookie, Depends, FastAPI, HTTPException
    from fastapi.responses import HTMLResponse, JSONResponse

    from integrations.phone.page import PAGE

    try:
        if not identity.lock_enabled():
            raise RuntimeError("No operator profiles exist. Create one first: tools\\launchers\\manage_users.cmd")
    except IdentityError as error:
        raise RuntimeError(str(error)) from error

    sessions = sessions or Sessions()
    app = FastAPI(title="CONSENSUS phone page", version=SYSTEM_VERSION, docs_url=None, redoc_url=None, openapi_url=None)

    def signed_in(consensus_phone: str = Cookie(default="")) -> str:
        name = sessions.name(consensus_phone)
        # A profile removed while its phone is still signed in loses access at once.
        if name is None or identity.find_operator(name) is None:
            raise HTTPException(status_code=401, detail="Sign in first.")
        return name

    @app.get("/", response_class=HTMLResponse)
    def page() -> HTMLResponse:
        return HTMLResponse(PAGE, headers={
            "Cache-Control": "no-store",
            "X-Frame-Options": "DENY",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                                       "frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        })

    @app.get("/phone/v1/operators")
    def operators() -> Dict[str, Any]:
        # The same names the boot window lists; needed to offer the sign-in choice.
        return {"operators": [operator.name for operator in identity.list_operators()]}

    @app.post("/phone/v1/login")
    def login(body: Login, response: Response) -> Dict[str, Any]:
        try:
            check = identity.verify_pin(body.name, body.pin)
        except IdentityError as error:  # the profile file is busy or unreadable: say so, never let the phone in
            raise HTTPException(status_code=503, detail=str(error)) from error
        if not check.ok or check.operator is None:
            sleep(WRONG_PIN_DELAY)
            raise HTTPException(status_code=401, detail=check.message or "Name or PIN not recognised.")
        response.set_cookie(COOKIE, sessions.open(check.operator.name), max_age=SESSION_SECONDS,
                            httponly=True, samesite="strict", path="/")
        return {"name": check.operator.name}

    @app.post("/phone/v1/logout")
    def logout(response: Response, consensus_phone: str = Cookie(default="")) -> Dict[str, Any]:
        sessions.close(consensus_phone)
        response.delete_cookie(COOKIE, path="/")
        return {"signed_out": True}

    @app.get("/phone/v1/me")
    def me(name: str = Depends(signed_in)) -> Dict[str, Any]:
        return {"name": name}

    def busy_reason(started: Dict[str, Any]) -> tuple[str, Optional[str]]:
        """Why the phone cannot start a vote now, in plain words, and the phone ticket to open when it is one
        waiting for answers (10.2.0). Before, the phone always said "busy, try again later"."""
        ticket = started.get("ticket")
        if not ticket:  # a vote, voice, talk or voter check in the desktop window or on the command line
            return str(started.get("detail") or "The tribunal is busy; try again later."), None
        try:
            record = status(ticket, jobs_dir=jobs_dir)
        except (ValueError, OSError):
            record = {}
        from_phone = bool(record.get("submitted_by")) and not record.get("guest")
        if record.get("status") == "awaiting_answers" or "questions" in started:
            if from_phone:
                return ("A vote sent from the phone is waiting for your answers to its voters' questions. "
                        "Answer them (or let it finish) first.", ticket)
            return ("A vote sent from MCP or the web is waiting for the owner's answers to its voters' questions. "
                    "Answer them there first.", None)
        if from_phone:
            return f"A vote sent from the phone by {record['submitted_by']} is running. Try again when it ends.", None
        return "A vote sent from MCP or the web is running. Try again when it ends.", None

    @app.post("/phone/v1/proposals", status_code=202)
    def submit(body: Proposal, name: str = Depends(signed_in)) -> Any:
        try:
            started = start(body.question, jobs_dir=jobs_dir, submitted_by=name,
                            **({"options": {"proposal_only": True}} if body.proposal_only else {}))
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        if started.get("status") == "busy":
            message, ticket = busy_reason(started)
            return JSONResponse(status_code=409, content={"detail": message, **({"ticket": ticket} if ticket else {})})
        if started.get("status") != "queued":
            raise HTTPException(status_code=503, detail=started.get("detail", "The tribunal cannot start now."))
        return {"ticket": started["ticket"], "status": "queued"}

    @app.get("/phone/v1/proposals")
    def proposals(name: str = Depends(signed_in)) -> Dict[str, Any]:
        return {"proposals": recent_phone_tickets(jobs_dir, status)}

    def phone_ticket(ticket: str) -> Dict[str, Any]:
        # Only tickets this page lists can be answered or cancelled here; the owner's desktop and MCP tickets cannot.
        try:
            record = status(ticket, jobs_dir=jobs_dir)
        except ValueError as error:
            raise HTTPException(status_code=404, detail="Unknown ticket.") from error
        if not record.get("submitted_by") or record.get("guest"):
            raise HTTPException(status_code=404, detail="Unknown ticket.")
        return record

    @app.post("/phone/v1/proposals/{ticket}/answer")
    def answer_questions(ticket: str, body: Answer, name: str = Depends(signed_in)) -> Dict[str, Any]:
        phone_ticket(ticket)
        try:
            return answer(ticket, body.answer, stop=body.stop, question_set=body.question_set, jobs_dir=jobs_dir)
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

    @app.post("/phone/v1/proposals/{ticket}/cancel")
    def cancel_vote(ticket: str, name: str = Depends(signed_in)) -> Dict[str, Any]:
        # 10.1.0: a running vote can be stopped from the phone; it ends within seconds, with no verdict.
        phone_ticket(ticket)
        try:
            return cancel(ticket, jobs_dir=jobs_dir)
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

    return app


def tailscale_command() -> str:
    """The tailscale program: on PATH, or else in its usual install folder (10.2.1). A window opened before
    Tailscale was installed does not have it on PATH yet, and the page then said Tailscale was missing."""
    found = shutil.which("tailscale")
    if found:
        return found
    for folder in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", "")):
        candidate = Path(folder) / "Tailscale" / "tailscale.exe" if folder else None
        if candidate is not None and candidate.is_file():
            return str(candidate)
    return "tailscale"


def tailscale_address(run: Callable[..., Any] = subprocess.run, command: Optional[str] = None) -> str:
    """This PC's Tailscale IPv4 address, or "" when Tailscale is not installed or not connected."""
    try:
        completed = run([command or tailscale_command(), "ip", "-4"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return ""
    lines = completed.stdout.split() if completed.returncode == 0 else []
    return lines[0] if lines and lines[0].startswith("100.") else ""


def tailscale_serve(port: int, run: Callable[..., Any] = subprocess.run, command: Optional[str] = None) -> str:
    """Has Tailscale pass connections to this PC's Tailscale address and name, on `port`, on to 127.0.0.1:`port`
    (Tailscale Serve, 10.20.1; owner, 7 Dec 2026: "Yes, use Tailscale Serve"). Returns "" when done, or what went
    wrong.

    Windows puts the Tailscale network on its Private profile, and the firewall let the page's Python in on Public
    networks only, so the phone could not open the page; a firewall rule needs an administrator. Tailscale takes
    these connections itself, before the firewall, and only from devices on the owner's own Tailscale network
    (never Funnel, so nothing opens to the internet). Plain TCP, not Tailscale's web mode: the web mode answered
    only to the PC's name, and the phone knew the page by its address. Running it again changes nothing; Tailscale
    keeps it across restarts. To undo it: tailscale serve --tcp=<port> off."""
    target = f"tcp://{DEFAULT_HOST}:{port}"
    try:
        completed = run([command or tailscale_command(), "serve", "--bg", f"--tcp={port}", target],
                        capture_output=True, text=True, timeout=SERVE_SECONDS)
    except (OSError, subprocess.SubprocessError) as error:
        return f"Tailscale Serve could not start: {error}"
    if completed.returncode != 0:
        detail = " ".join(((completed.stderr or "") + " " + (completed.stdout or "")).split())
        return f"Tailscale Serve could not start: {detail or f'exit code {completed.returncode}'}"
    return ""


def resolve_host(configured: str, find_tailscale: Callable[[], str] = tailscale_address, *, wait: float = 0.0,
                 sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic,
                 notice: Callable[[str], None] = lambda message: None) -> str:
    """The address to listen on. With "tailscale" and a wait (seconds), it waits for Tailscale to connect: at
    Windows sign-in the page may start before Tailscale has its address (10.2.1)."""
    configured = (configured or "").strip()
    if configured.lower() == "tailscale":
        deadline = clock() + max(0.0, float(wait or 0))
        address = find_tailscale()
        if not address and clock() < deadline:
            notice(f"Waiting for Tailscale to connect (up to {int(wait)} seconds)...")
        while not address and clock() < deadline:
            sleep(TAILSCALE_POLL_SECONDS)
            address = find_tailscale()
        if not address:
            raise RuntimeError("Tailscale is not installed or not connected on this PC (docs/PHONE_ACCESS.md).")
        return address
    if configured in {"0.0.0.0", "::"}:
        raise RuntimeError("The phone page does not listen on every network. Use 'tailscale' or one private address.")
    return configured or DEFAULT_HOST


def main(argv=None) -> int:
    import argparse

    from core.llm import online

    parser = argparse.ArgumentParser(description="CONSENSUS phone page (docs/PHONE_ACCESS.md).")
    parser.add_argument("--host", default=None,
                        help="address to listen on; 'tailscale' picks this PC's Tailscale address; 'tailscale-serve' "
                             "listens on this PC only and has Tailscale Serve pass the phone's visits on")
    parser.add_argument("--wait-for-tailscale", type=float, default=0.0, metavar="SECONDS",
                        help="with 'tailscale' or 'tailscale-serve', wait this long for Tailscale to connect "
                             "(the launcher uses 300)")
    args = parser.parse_args(argv)
    try:
        port = int(online.setting(PORT_ENV, str(DEFAULT_PORT)))
    except ValueError:
        port = DEFAULT_PORT
    configured = args.host if args.host is not None else online.setting(HOST_ENV, DEFAULT_HOST)
    serve = (configured or "").strip().lower() == SERVE_HOST
    try:
        address = resolve_host("tailscale" if serve else configured, wait=args.wait_for_tailscale, notice=print)
        app = create_app()
    except RuntimeError as error:
        print(error)
        return 1
    host = address
    if serve:  # only once the page can start: a page that cannot start leaves Tailscale as it was
        problem = tailscale_serve(port)
        if problem:
            print(problem)
            return 1
        host = DEFAULT_HOST
    import uvicorn
    print(f"CONSENSUS phone page open on http://{address}:{port}/ (Ctrl+C closes it)")
    if serve:
        print("Tailscale passes your own devices' visits on to this PC (Tailscale Serve); nothing opens to the internet.")
    elif host == DEFAULT_HOST:
        print("Only this PC can reach it. For the phone, see docs/PHONE_ACCESS.md.")
    uvicorn.run(app, host=host, port=port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
