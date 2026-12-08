from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .engine import CheckoutEngine
from .evaluate import sweep
from .mandates import create_mandate
from .merchants import MERCHANTS
from .scenarios import run_prompt_injection_demo

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"


class MandateIn(BaseModel):
    max_total_amount: float = 2000.0
    allowed_merchant_ids: list = []
    allowed_categories: list = ["groceries", "electronics"]
    valid_for_hours: float = 12.0


class TransactionIn(BaseModel):
    merchant_id: str
    amount: float
    category: str


def create_app(precompute: bool = True) -> FastAPI:
    app = FastAPI(title="Mandate")
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    engine = CheckoutEngine()
    state = {}
    if precompute:
        state["sweep"] = sweep()

    @app.get("/api/meta")
    def meta():
        return {"name": "Mandate", "merchants": [vars(m) for m in MERCHANTS]}

    @app.post("/api/mandate")
    def new_mandate(body: MandateIn):
        mandate_id = f"mandate-{len(engine.mandates) + 1}"
        mandate = create_mandate(
            mandate_id=mandate_id, user_label="sandbox-user", agent_label="sandbox-agent",
            max_total_amount=body.max_total_amount, allowed_merchant_ids=body.allowed_merchant_ids,
            allowed_categories=body.allowed_categories, valid_for_hours=body.valid_for_hours,
        )
        engine.register_mandate(mandate)
        return vars(mandate)

    @app.get("/api/mandate/{mandate_id}")
    def get_mandate(mandate_id: str):
        if mandate_id not in engine.mandates:
            raise HTTPException(404, "unknown mandate")
        return {
            "mandate": vars(engine.mandates[mandate_id]),
            "spent_so_far": engine.spend_by_mandate[mandate_id],
        }

    @app.post("/api/mandate/{mandate_id}/transaction")
    def post_transaction(mandate_id: str, body: TransactionIn):
        try:
            result = engine.attempt_transaction(
                mandate_id=mandate_id, merchant_id=body.merchant_id, amount=body.amount, category=body.category,
            )
        except ValueError as e:
            raise HTTPException(404, str(e))
        return result

    @app.get("/api/audit")
    def get_audit():
        return {"entries": [vars(e) for e in engine.audit_log.entries], "chain_status": engine.audit_log.verify_chain()}

    @app.post("/api/audit/tamper")
    def tamper_audit(entry_id: int, new_amount: float):
        engine.audit_log.tamper(entry_id, new_amount)
        return {"entries": [vars(e) for e in engine.audit_log.entries], "chain_status": engine.audit_log.verify_chain()}

    @app.get("/api/demo/prompt_injection")
    def demo_prompt_injection():
        return run_prompt_injection_demo(engine)

    @app.get("/api/sweep")
    def get_sweep():
        if "sweep" not in state:
            state["sweep"] = sweep()
        return state["sweep"]

    if WEB_DIR.exists():
        app.mount("/web", StaticFiles(directory=str(WEB_DIR)), name="web")

        @app.get("/")
        def index():
            return RedirectResponse(url="/web/index.html")

    return app


app = create_app()
