"""Unit tests for Module 05 validated commercial tools, tool caps, and PDF drafting."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from apps.api.quotes.pdf_generator import render_quote_pdf
from apps.api.workflow.tools import (
    ToolValidationError,
    WorkflowToolExecutor,
    calculate_quote,
    check_stock,
    get_rate,
)
from db.base import Base
from db.models import (
    InventorySnapshot,
    Product,
    Quote,
    QuoteLine,
    RateVersion,
    Ticket,
    Variant,
    WorkflowRun,
)
from db.seed import DEFAULT_ORGANISATION_ID, seed_default_workspace
from db.session import create_db_engine, create_session_factory
from sqlalchemy import select


def test_commercial_tools_validation_shortfall_tiers_currency_and_discount(
    tmp_path: Path,
) -> None:
    db_file = tmp_path / "tools.db"
    engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    Base.metadata.create_all(engine)
    sf = create_session_factory(engine)

    with sf() as session:
        seed_default_workspace(session, Path("fixtures/products.csv"))

        # 1) check_stock is read-only & surfaces shortfall + alternatives
        stock_ok = check_stock(
            session,
            organisation_id=DEFAULT_ORGANISATION_ID,
            sku="TSH-BLK-220",
            size_quantities={"M": 200, "L": 300},
        )
        assert stock_ok.has_shortfall is False

        stock_short = check_stock(
            session,
            organisation_id=DEFAULT_ORGANISATION_ID,
            sku="TSH-BLK-220",
            size_quantities={"M": 200, "L": 450},
        )
        assert stock_short.has_shortfall is True
        assert any(v.shortfall_units == 130 for v in stock_short.variants)
        assert len(stock_short.alternatives) >= 2

        # 2) Valid rate + authorized discount VOLUME5 (5% off >= 500 pcs)
        calc = calculate_quote(
            session,
            organisation_id=DEFAULT_ORGANISATION_ID,
            sku="TSH-BLK-220",
            size_quantities={"M": 200, "L": 300},
            discount_code="VOLUME5",
        )
        assert calc.goods_subtotal == Decimal("2100.00")
        assert calc.discount_total == Decimal("105.00")
        assert calc.net_goods_total == Decimal("1995.00")
        assert "Pending" in calc.freight_status
        assert "Pending" in calc.tax_status

        # 3) Unauthorized discount rejected cleanly
        with pytest.raises(ToolValidationError) as exc_disc:
            get_rate(
                session,
                organisation_id=DEFAULT_ORGANISATION_ID,
                sku="TSH-BLK-220",
                size_quantities={"M": 200, "L": 300},
                discount_code="HALLUCINATED_90",
            )
        assert exc_disc.value.code == "UNAUTHORIZED_DISCOUNT"

        # 4) Seed a custom product with expired rate, mixed currency, and missing tier
        now = datetime.now(UTC)
        p_exp = Product(
            organisation_id=DEFAULT_ORGANISATION_ID,
            sku="CUSTOM-EXP",
            product_name="Custom Jacket",
            colour="navy",
            material="nylon",
            gsm=200,
        )
        session.add(p_exp)
        session.flush()
        v_s = Variant(organisation_id=DEFAULT_ORGANISATION_ID, product_id=p_exp.id, size="S")
        v_m = Variant(organisation_id=DEFAULT_ORGANISATION_ID, product_id=p_exp.id, size="M")
        session.add_all([v_s, v_m])
        session.flush()
        session.add_all(
            [
                RateVersion(
                    organisation_id=DEFAULT_ORGANISATION_ID,
                    variant_id=v_s.id,
                    min_qty=100,
                    max_qty=500,
                    unit_rate=Decimal("10.00"),
                    currency="USD",
                    rate_version="EXP-1",
                    effective_from=now - timedelta(days=20),
                    effective_to=now - timedelta(days=1),
                    is_approved=True,
                ),
                RateVersion(
                    organisation_id=DEFAULT_ORGANISATION_ID,
                    variant_id=v_m.id,
                    min_qty=100,
                    max_qty=500,
                    unit_rate=Decimal("9.00"),
                    currency="EUR",
                    rate_version="CUR-1",
                    effective_from=now - timedelta(days=5),
                    is_approved=True,
                ),
                InventorySnapshot(
                    organisation_id=DEFAULT_ORGANISATION_ID,
                    variant_id=v_s.id,
                    available_units=300,
                    warehouse="Main",
                    checked_at=now,
                ),
            ]
        )
        session.commit()

        with pytest.raises(ToolValidationError) as exc_exp:
            get_rate(
                session,
                organisation_id=DEFAULT_ORGANISATION_ID,
                sku="CUSTOM-EXP",
                size_quantities={"S": 100},
            )
        assert exc_exp.value.code == "EXPIRED_RATE"

        with pytest.raises(ToolValidationError) as exc_tier:
            get_rate(
                session,
                organisation_id=DEFAULT_ORGANISATION_ID,
                sku="CUSTOM-EXP",
                size_quantities={"M": 50},
            )
        assert exc_tier.value.code == "MISSING_QUANTITY_TIER"


def test_tool_executor_cap_and_pdf_generation(tmp_path: Path) -> None:
    db_file = tmp_path / "cap.db"
    engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    Base.metadata.create_all(engine)
    sf = create_session_factory(engine)

    with sf() as session:
        seed_default_workspace(session, Path("fixtures/products.csv"))
        t = Ticket(organisation_id=DEFAULT_ORGANISATION_ID, stage="new")
        session.add(t)
        session.flush()
        wf = WorkflowRun(
            id="run_cap_01",
            organisation_id=DEFAULT_ORGANISATION_ID,
            ticket_id=t.id,
            intent="quote_request",
            status="running",
            current_node="intake",
        )
        session.add(wf)
        session.flush()

        executor = WorkflowToolExecutor(
            organisation_id=DEFAULT_ORGANISATION_ID,
            workflow_run_id=wf.id,
            ticket_id=t.id,
            correlation_id="corr_cap",
            max_tool_calls=2,
        )
        executor.run_check_stock(
            session, sku="TSH-BLK-220", size_quantities={"M": 100}
        )
        executor.run_get_rate(
            session, sku="TSH-BLK-220", size_quantities={"M": 100}
        )
        with pytest.raises(ToolValidationError) as exc_cap:
            executor.run_calculate_quote(
                session, sku="TSH-BLK-220", size_quantities={"M": 100}
            )
        assert exc_cap.value.code == "TOOL_BUDGET_EXCEEDED"

        q = Quote(
            organisation_id=DEFAULT_ORGANISATION_ID,
            ticket_id=t.id,
            ticket_revision=1,
            quote_revision=1,
            status="in_review",
            matched_sku="TSH-BLK-220",
            goods_subtotal=Decimal("2100.00"),
            discount_total=Decimal("0.00"),
            currency="USD",
        )
        session.add(q)
        session.flush()
        q_line = QuoteLine(
            organisation_id=DEFAULT_ORGANISATION_ID,
            quote_id=q.id,
            sku="TSH-BLK-220",
            size="M",
            quantity=500,
            available_units=600,
            shortfall_units=0,
            unit_rate=Decimal("4.20"),
            line_total=Decimal("2100.00"),
            currency="USD",
            rate_version="2026-Q4-V1",
        )
        session.add(q_line)
        session.commit()

        loaded = session.scalar(select(Quote).where(Quote.id == q.id))
        assert loaded is not None
        pdf_bytes = render_quote_pdf(
            organisation_name="Default Textile Co.",
            quote=loaded,
            customer_label="buyer@example.com",
        )
        assert pdf_bytes.startswith(b"%PDF-")
        assert len(pdf_bytes) > 500
