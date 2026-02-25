"""Shared constants for LLM classification providers."""

CATEGORIES = [
    "Ads",
    "Trackers",
    "Porn",
    "Malicious",
    "Phishing",
    "Ambiguous",
    "Legitimate",
]

CATEGORY_ALIASES = {
    "add": "Ads",
    "ads": "Ads",
    "ad": "Ads",
    "advertising": "Ads",
    "ad_tracking": "Trackers",
    "tracker": "Trackers",
    "trackers": "Trackers",
    "tracking": "Trackers",
    "porn": "Porn",
    "adult": "Porn",
    "adult_content": "Porn",
    "malicious": "Malicious",
    "malware": "Malicious",
    "phishing": "Phishing",
    "fishing": "Phishing",
    "ambiguous": "Ambiguous",
    "uncertain": "Ambiguous",
    "legitimate": "Legitimate",
    "benign": "Legitimate",
    "spam": "Ads",
    "crypto": "Malicious",
    "gambling": "Ads",
    "social_media": "Trackers",
    "streaming": "Legitimate",
    "news": "Legitimate",
    "shopping": "Legitimate",
    "education": "Legitimate",
    "business": "Legitimate",
    "technology": "Legitimate",
    "entertainment": "Legitimate",
    "other": "Ambiguous",
}

CLASSIFICATION_BATCH_PROMPT = """You are a domain classifier. Analyze each domain below and classify it into one of these categories: {categories}

Important category rule: category MUST be exactly one of {categories}. Do not invent or output any other category value.

For each domain, provide a JSON object. Return a JSON ARRAY of objects with this structure:
[
    {{"domain": "example.com", "category": "CATEGORY_NAME", "confidence": 0-100, "reasoning": "Brief explanation"}},
    {{"domain": "example2.com", "category": "CATEGORY_NAME", "confidence": 0-100, "reasoning": "Brief explanation"}}
]

Not Negotiable: Respond with a JSON ARRAY only, no other text.
Domains to classify:
{domains}"""

CLASSIFICATION_PROMPT = """You are a domain classifier. Analyze the given domain and classify it into one of these categories: {categories}

Important category rule: category MUST be exactly one of {categories}. Do not invent or output any other category value.

Provide your response as a JSON object with the following structure:
{{
    "category": "CATEGORY_NAME",
    "confidence": 0-100,
    "reasoning": "Brief explanation"
}}

Domain to classify: {domain}"""
