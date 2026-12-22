"""Unit tests for offline mock adapter, 12 fixture enquiries, and Groq adapter."""

import json
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest
from apps.api.config import PROJECT_ROOT, Settings
from apps.api.enquiries.schemas import ProcessEnquiryRequest
from apps.api.enquiries.service import EnquiryPrototypeService
from apps.api.integrations.llm.gateway import GroqExtractionAdapter, MockExtractionAdapter
from apps.api.integrations.llm.schemas import ModelSchemaError, ModelTimeoutError
from groq import APIError, APITimeoutError


def test_all_12_labelled_fixtures_match_expectations_offline() -> None:
    fixture_data = json.loads(
        (PROJECT_ROOT / "fixtures" / "enquiries.json").read_text(encoding="utf-8")
    )
    service = EnquiryPrototypeService(Settings(model_provider="mock"))
    ref_time = datetime.fromisoformat(fixture_data["reference_time"])
    tz = fixture_data["timezone"]

    cases = fixture_data["cases"]
    assert len(cases) == 12

    for case in cases:
        result = service.process_enquiry(
            ProcessEnquiryRequest(
                message=case["message"],
                prior_message=case["prior_message"],
                reference_time=ref_time,
                timezone=tz,
                provider="mock",
            ),
            correlation_id=f"test_{case['id']}",
        )
        assert result.decision.status == case["expected_status"], case["id"]

        expected_fields = case["expected_fields"]
        assert result.fields.product == expected_fields["product"], case["id"]
        assert result.fields.colour == expected_fields["colour"], case["id"]
        assert result.fields.material == expected_fields["material"], case["id"]
        assert result.fields.gsm == expected_fields["gsm"], case["id"]
        assert (
            result.fields.requested_total_units == expected_fields["requested_total_units"]
        ), case["id"]
        assert (
            result.fields.quantities_by_size == expected_fields["quantities_by_size"]
        ), case["id"]
        assert result.fields.printing_choice == expected_fields["printing_choice"], case["id"]
        assert result.fields.destination == expected_fields["destination"], case["id"]

        actual_deadline = (
            result.fields.deadline_date.isoformat() if result.fields.deadline_date else None
        )
        assert actual_deadline == expected_fields["deadline_date"], case["id"]

        if case["expected_quote_subtotal"] is None:
            assert result.quote.goods_subtotal is None, case["id"]
        else:
            assert result.quote.goods_subtotal == Decimal(case["expected_quote_subtotal"]), case[
                "id"
            ]
            assert result.quote.currency == case["expected_currency"], case["id"]

        actual_issue_codes = {issue.code for issue in result.decision.issues}
        for expected_code in case["expected_issues"]:
            assert expected_code in actual_issue_codes, (case["id"], actual_issue_codes)


def test_mock_adapter_timeout_raises_model_timeout_error() -> None:
    adapter = MockExtractionAdapter()
    with pytest.raises(ModelTimeoutError):
        adapter.extract("500 black cotton T-shirts", simulate_timeout=True)


def test_groq_adapter_fences_untrusted_input_and_filters_unverified_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_json = json.dumps(
        {
            "product": "Cotton T-shirt",
            "colour": "Black",
            "material": "Cotton",
            "gsm": 220,
            "requested_total_units": 500,
            "size_quantities": [{"size": "M", "quantity": 200}, {"size": "L", "quantity": 300}],
            "printing_choice": "plain",
            "destination": "Dubai",
            "deadline_raw": "before 15 January 2027",
            "notes": None,
            "warnings": [],
            "evidence": [
                {"field_name": "colour", "quote": "black", "source": "current_message"},
                {
                    "field_name": "product",
                    "quote": "HALLUCINATED QUOTE NOT IN MESSAGE",
                    "source": "current_message",
                },
            ],
        }
    )
    fake_completion = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=fake_json))],
        usage=SimpleNamespace(prompt_tokens=120, completion_tokens=45, total_tokens=165),
    )

    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = fake_completion

    adapter = GroqExtractionAdapter(
        api_key="test-key", model_id="openai/gpt-oss-20b", timeout_seconds=10.0
    )
    monkeypatch.setattr(adapter, "_client", mock_client)

    result = adapter.extract(
        "500 black cotton T-shirts, 220 GSM, 200 M, 300 L, plain, to Dubai before 15 January 2027"
    )

    assert result.fields.quantities_by_size == {"M": 200, "L": 300}
    assert result.usage.provider == "groq"
    assert result.usage.input_tokens == 120
    assert result.usage.output_tokens == 45
    assert result.usage.total_tokens == 165
    assert [e.quote for e in result.evidence] == ["black"]

    call_kwargs = mock_client.chat.completions.create.call_args.kwargs
    user_content = call_kwargs["messages"][1]["content"]
    assert "<untrusted_customer_message>" in user_content
    assert call_kwargs["response_format"]["type"] == "json_schema"
    assert call_kwargs["response_format"]["json_schema"]["strict"] is True


def test_groq_adapter_falls_back_to_json_object_and_maps_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    adapter = GroqExtractionAdapter(
        api_key="test-key", model_id="llama-3.3-70b-versatile", timeout_seconds=5.0
    )

    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = [
        APIError("model does not support response_format json_schema", request=req, body=None),
        SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="not-valid-json"))],
            usage=None,
        ),
    ]
    monkeypatch.setattr(adapter, "_client", mock_client)

    with pytest.raises(ModelSchemaError):
        adapter.extract("500 black cotton T-shirts")

    assert mock_client.chat.completions.create.call_count == 2
    second_format = mock_client.chat.completions.create.call_args_list[1].kwargs["response_format"]
    assert second_format == {"type": "json_object"}

    timeout_client = MagicMock()
    timeout_client.chat.completions.create.side_effect = APITimeoutError(request=req)
    monkeypatch.setattr(adapter, "_client", timeout_client)

    with pytest.raises(ModelTimeoutError):
        adapter.extract("500 black cotton T-shirts")
