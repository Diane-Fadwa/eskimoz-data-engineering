
from src.business_rules import (
    arithmetic_mean,
    build_order_key,
    classify_channel,
    extract_event_param,
    is_self_referral,
    weighted_average,
)


def test_extract_event_param_string():
    params = [
        {
            "key": "source",
            "value": {"string_value": "google"},
        }
    ]
    assert extract_event_param(params, "source") == "google"


def test_extract_event_param_integer():
    params = [
        {
            "key": "ga_session_id",
            "value": {"int_value": 123456},
        }
    ]
    assert extract_event_param(params, "ga_session_id") == 123456


def test_build_order_key():
    assert build_order_key("user123", 456) == "user123_456"


def test_build_order_key_missing_transaction():
    assert build_order_key("user123", None) is None


def test_self_referral():
    assert is_self_referral("shop.googlemerchandisestore.com")
    assert is_self_referral("googlemerchandisestore.com")
    assert not is_self_referral("google")


def test_channel_classification():
    assert classify_channel("(direct)", "(none)") == "Direct"
    assert classify_channel("google", "organic") == "Organic Search"
    assert classify_channel("google", "cpc") == "Paid Search"
    assert classify_channel("newsletter", "email") == "Email"
    assert classify_channel("example.com", "referral") == "Referral"
    assert classify_channel("<Other>", "organic") == "Google Obfuscated"
    assert classify_channel("(data deleted)", "(data deleted)") == "Unknown"


def test_social_referral_has_social_priority():
    assert classify_channel("l.facebook.com", "referral") == "Social"
    assert classify_channel("m.facebook.com", "referral") == "Social"


def test_extract_event_param_preserves_zero():
    event_params = [
        {
            "key": "session_engaged",
            "value": {
                "string_value": None,
                "int_value": 0,
                "float_value": None,
                "double_value": None,
            },
        }
    ]

    assert extract_event_param(event_params, "session_engaged") == 0


def test_weighted_average_normal():
    assert weighted_average([10, 20, 30], [1, 1, 1]) == 20


def test_weighted_average_quantity_weighted():
    assert weighted_average([10, 20], [1, 3]) == 17.5


def test_weighted_average_zero_weights():
    assert weighted_average([10, 20], [0, 0]) is None


def test_weighted_average_different_lengths():
    import pytest

    with pytest.raises(ValueError):
        weighted_average([10, 20], [1])


def test_weighted_average_negative_weights():
    import pytest

    with pytest.raises(ValueError):
        weighted_average([10, 20], [1, -1])


def test_arithmetic_mean():
    assert arithmetic_mean([10, 20, 30]) == 20


def test_arithmetic_mean_with_decimal_result():
    assert arithmetic_mean([10, 20]) == 15


def test_arithmetic_mean_empty_list():
    assert arithmetic_mean([]) is None


def test_display_channel():
    assert classify_channel("google", "display") == "Display"
    assert classify_channel("example.com", "banner") == "Display"


def test_affiliate_channel():
    assert classify_channel("partner", "affiliate") == "Affiliate"


def test_other_channel():
    assert classify_channel("unknown-source", "custom") == "Other"


def test_unknown_channel_when_source_is_empty():
    assert classify_channel("", "") == "Unknown"
