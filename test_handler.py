import pytest
import datetime
from handler import (
    RevOpsEngine,
    execute_action,
    handle_webhook
)


def test_revops_engine_validation_and_math():
    engine = RevOpsEngine()

    # CNPJ validation test cases
    assert engine.validate_cnpj("11.222.333/0001-81") is False
    assert engine.validate_cnpj("00000000000000") is False
    assert engine.validate_cnpj("123") is False

    # HMAC validation
    payload_str = '{"test": "payload"}'
    secret = "my_secret"
    signature = engine.validate_hmac(payload_str, "", secret)
    assert signature is False

    valid_sig = __import__("hmac").new(
        secret.encode("utf-8"),
        payload_str.encode("utf-8"),
        __import__("hashlib").sha256
    ).hexdigest()
    assert engine.validate_hmac(payload_str, valid_sig, secret) is True
    assert engine.validate_hmac(payload_str, "wrong_sig", secret) is False

    # Deal velocity risk
    risk_default = engine.calculate_deal_velocity_risk("invalid", "invalid", 10.0)
    assert risk_default == 50.0

    risk_zero_days = engine.calculate_deal_velocity_risk("2023-01-01", "2023-01-01", 10.0)
    assert risk_zero_days == 100.0

    # Inflation rates
    assert float(engine.get_inflation_rate("CPI-U")) == 0.034
    assert float(engine.get_inflation_rate("IGP-M")) == 0.052
    assert float(engine.get_inflation_rate("IPCA")) == 0.045
    assert float(engine.get_inflation_rate("FIXED_5")) == 0.050
    assert float(engine.get_inflation_rate("UNKNOWN")) == 0.025

    # CRC16 PIX
    crc = engine.compute_crc16_pix("000201010212")
    assert isinstance(crc, str)
    assert len(crc) == 4


def test_execute_action_fetch_inflation_index_rate():
    payload = {
        "original_deal_amount": 12500.0,
        "inflation_index_source": "CPI-U",
        "contract_start_date": "2023-11-01",
        "renewal_anniversary_date": "2024-11-01",
        "contractual_uplift_cap": 5.0,
        "currency": "USD",
        "apply_compounding": True
    }
    result = execute_action("fetch_inflation_index_rate", payload, {})
    assert result["status"] == "success"
    assert result["index"] == "CPI-U"
    assert result["annual_rate"] == 0.034
    assert "timestamp" in result


def test_execute_action_calculate_indexed_uplift_and_update():
    payload = {
        "original_deal_amount": 10000.0,
        "inflation_index_source": "IGP-M",
        "contract_start_date": "2023-01-01",
        "renewal_anniversary_date": "2024-01-01",
        "contractual_uplift_cap": 4.0,
        "compounding_years": 2,
        "apply_compounding": True,
        "current_pipeline_stage_pct": 50.0
    }
    result = execute_action("calculate_indexed_uplift", payload, {})
    assert result["status"] == "calculated"
    assert result["original_amount"] == 10000.0
    assert result["is_capped"] is True
    assert "revops_metrics" in result
    assert isinstance(result["revops_metrics"]["velocity_risk"], float)

    update_payload = {
        "hubspot_deal_id": "12345",
        "calculated_new_amount": result["new_amount"]
    }
    tenant_ctx = {"access_token": "mock_token"}
    update_result = execute_action("update_renewal_deal_amount", update_payload, tenant_ctx)
    assert update_result["action"] == "update_renewal_deal_amount"
    assert update_result["sync_metadata"]["status"] == "prepared_for_sync"
    assert update_result["sync_metadata"]["deal_id"] == "12345"

    unknown_result = execute_action("unknown_action_type", {}, {})
    assert unknown_result["error"] == "unknown_action"


def test_handle_webhook_scenarios():
    tenant_ctx = {
        "app_client_secret": "secret123",
        "hubspot_signature": "invalid_sig"
    }
    payload = {"propertyName": "dealstage", "propertyValue": "contract_sent", "amount": 5000.0}
    
    # Auth failure test
    auth_fail = handle_webhook("deal.propertyChange", payload, tenant_ctx)
    assert auth_fail["handled"] is False
    assert auth_fail["reason"] == "auth_failure"

    # Successful webhook handling for deal stage change
    valid_payload_str = __import__("json").dumps(payload)
    valid_sig = __import__("hmac").new(
        b"secret123",
        valid_payload_str.encode("utf-8"),
        __import__("hashlib").sha256
    ).hexdigest()
    
    valid_tenant_ctx = {
        "app_client_secret": "secret123",
        "hubspot_signature": valid_sig
    }
    success_res = handle_webhook("deal.propertyChange", payload, valid_tenant_ctx)
    assert success_res["handled"] is True
    assert success_res["event"] == "deal.propertyChange"
    assert success_res["automation"] == "uplift_calc"

    # Payment succeeded event test
    payment_res = handle_webhook("invoice.payment_succeeded", {"id": "inv_1"}, {})
    assert payment_res["handled"] is True
    assert payment_res["action"] == "update_revenue_forecast"

    # No action required event test
    no_action_res = handle_webhook("random.event", {}, {})
    assert no_action_res["handled"] is True
    assert no_action_res["status"] == "no_action_required"


def test_error_resilience_and_boundary_values():
    with pytest.raises(ValueError, match="Payload must be a dictionary"):
        execute_action("fetch_inflation_index_rate", "not_a_dict", {})

    with pytest.raises(ValueError, match="Webhook payload must be a dictionary"):
        handle_webhook("some_event", "not_a_dict", {})

    with pytest.raises(ValueError, match="Invalid numeric values in payload"):
        execute_action("fetch_inflation_index_rate", {"original_deal_amount": "not_a_number"}, {})

    edge_payload = {
        "original_deal_amount": 0,
        "inflation_index_source": "FIXED_5",
        "contractual_uplift_cap": None
    }
    edge_res = execute_action("calculate_indexed_uplift", edge_payload, {})
    assert edge_res["status"] == "calculated"
    assert edge_res["original_amount"] == 0.0