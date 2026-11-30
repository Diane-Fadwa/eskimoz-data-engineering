"""Business rules for GA4 event processing and attribution."""

from typing import Any


# Internal domains identified in the 92-day dataset.
SELF_REFERRAL_DOMAINS = {
    "shop.googlemerchandisestore.com",
    "googlemerchandisestore.com",
}


def extract_event_param(event_params: list, key: str) -> Any:
    """Extract a GA4 event parameter, preserving valid zero values."""
    for param in event_params or []:
        param_key = param.get("key") if isinstance(param, dict) else param.key

        if param_key != key:
            continue

        value = param.get("value") if isinstance(param, dict) else param.value

        if value is None:
            return None

        fields = ("string_value", "int_value", "float_value", "double_value")

        for field in fields:
            candidate = value.get(field) if isinstance(value, dict) else getattr(value, field)
            if candidate is not None:
                return candidate

        return None

    return None


def build_order_key(user_pseudo_id: str, transaction_id: Any) -> str | None:
    """Build a stable order key from the user and transaction identifiers."""
    if transaction_id is None or str(transaction_id).strip() == "":
        return None

    if user_pseudo_id is None or str(user_pseudo_id).strip() == "":
        return None

    return f"{user_pseudo_id}_{transaction_id}"


def is_self_referral(source: str | None) -> bool:
    """Return True when the source is one of the identified internal domains."""
    if not source:
        return False

    return source.strip().lower() in SELF_REFERRAL_DOMAINS


def classify_channel(source: str | None, medium: str | None) -> str:
    """Classify a traffic source using the project's documented channel rules."""
    source = (source or "").strip().lower()
    medium = (medium or "").strip().lower()

    if source == "<other>" or medium == "<other>":
        return "Google Obfuscated"

    if source == "(data deleted)" or medium == "(data deleted)":
        return "Unknown"

    if source == "(direct)" or medium == "(none)":
        return "Direct"

    if medium in {"organic", "organic search"}:
        return "Organic Search"

    if medium in {"cpc", "ppc", "paidsearch", "paid_search", "paid search"}:
        return "Paid Search"

    if medium in {"email", "e-mail"}:
        return "Email"

    if medium in {"affiliate"}:
        return "Affiliate"

    if medium in {"display", "banner", "cpm"}:
        return "Display"

    if medium in {"social", "social-network", "social-media", "sm"}:
        return "Social"

    if source in {
        "facebook", "l.facebook.com", "m.facebook.com",
        "instagram", "t.co", "twitter", "linkedin",
        "pinterest", "youtube",
    }:
        return "Social"

    if medium == "referral":
        return "Referral"

    if source:
        return "Other"

    return "Unknown"


def channel_case_sql(source_expr: str, medium_expr: str) -> str:
    """Generate a BigQuery CASE expression matching classify_channel()."""
    source = f"LOWER(TRIM(COALESCE({source_expr}, '')))"
    medium = f"LOWER(TRIM(COALESCE({medium_expr}, '')))"

    return f"""
    CASE
        WHEN {source} = '<other>' OR {medium} = '<other>'
            THEN 'Google Obfuscated'
        WHEN {source} = '(data deleted)' OR {medium} = '(data deleted)'
            THEN 'Unknown'
        WHEN {source} = '(direct)' OR {medium} = '(none)'
            THEN 'Direct'
        WHEN {medium} IN ('organic', 'organic search')
            THEN 'Organic Search'
        WHEN {medium} IN ('cpc', 'ppc', 'paidsearch', 'paid_search', 'paid search')
            THEN 'Paid Search'
        WHEN {medium} IN ('email', 'e-mail')
            THEN 'Email'
        WHEN {medium} = 'affiliate'
            THEN 'Affiliate'
        WHEN {medium} IN ('display', 'banner', 'cpm')
            THEN 'Display'
        WHEN {medium} IN ('social', 'social-network', 'social-media', 'sm')
          OR {source} IN (
              'facebook', 'l.facebook.com', 'm.facebook.com',
              'instagram', 't.co', 'twitter', 'linkedin',
              'pinterest', 'youtube'
          )
            THEN 'Social'
        WHEN {medium} = 'referral'
            THEN 'Referral'
        WHEN {source} != ''
            THEN 'Other'
        ELSE 'Unknown'
    END
    """


def weighted_average(values: list[float], weights: list[float]) -> float | None:
    """Calculate a weighted average, returning None when total weight is zero."""
    if len(values) != len(weights):
        raise ValueError("values and weights must have the same length")

    if any(weight < 0 for weight in weights):
        raise ValueError("weights cannot be negative")

    total_weight = sum(weights)

    if total_weight == 0:
        return None

    return sum(value * weight for value, weight in zip(values, weights)) / total_weight


def arithmetic_mean(values: list[float]) -> float | None:
    """Calculate an unweighted arithmetic mean, returning None for empty input."""
    if not values:
        return None

    return sum(values) / len(values)
