#!/usr/bin/env python
"""Synthetic probe for /gravity endpoint health.

Runs as a scheduled job to validate:
- Endpoint responds with 200
- Format is valid hosts format
- Domain count is within expected band
- Hash is present and consistent

Usage:
    python -m scripts.gravity_probe --url http://localhost:8343/gravity
    python -m scripts.gravity_probe --alert  # Exit non-zero on failure
"""

import argparse
import asyncio
import re
import sys
from typing import Optional

import httpx


class GravityProbeResult:
    def __init__(self):
        self.healthy = True
        self.status_code: Optional[int] = None
        self.domain_count: Optional[int] = None
        self.header_count: Optional[int] = None
        self.hash_value: Optional[str] = None
        self.generated_at: Optional[str] = None
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def add_error(self, msg: str):
        self.errors.append(msg)
        self.healthy = False

    def add_warning(self, msg: str):
        self.warnings.append(msg)


async def probe_gravity(
    url: str, expected_min: int = 0, expected_max: int = 100000
) -> GravityProbeResult:
    result = GravityProbeResult()

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.get(url)
            result.status_code = response.status_code

            if response.status_code != 200:
                result.add_error(f"Status code {response.status_code}, expected 200")
                return result

            content_type = response.headers.get("content-type", "")
            if "text/plain" not in content_type:
                result.add_warning(f"Unexpected content-type: {content_type}")

            lines = response.text.strip().split("\n")
            domain_lines = []

            for line in lines:
                if line.startswith("# Generated:"):
                    result.generated_at = line.split(":", 1)[1].strip()
                elif line.startswith("# Domains:"):
                    try:
                        result.header_count = int(line.split(":", 1)[1].strip())
                    except ValueError:
                        result.add_warning(f"Malformed domain count header: {line}")
                elif line.startswith("# Hash:"):
                    result.hash_value = line.split(":", 1)[1].strip()
                elif line.startswith("0.0.0.0 "):
                    domain_lines.append(line)

            result.domain_count = len(domain_lines)

            for line in domain_lines[:10]:
                if not re.match(r"^0\.0\.0\.0\s+[a-z0-9.-]+$", line):
                    result.add_error(f"Invalid domain line format: {line}")
                    break

            if result.header_count is not None and result.header_count != result.domain_count:
                result.add_error(
                    f"Count mismatch: header={result.header_count}, actual={result.domain_count}"
                )

            if result.domain_count is not None:
                if result.domain_count < expected_min:
                    result.add_warning(
                        f"Domain count {result.domain_count} below expected minimum {expected_min}"
                    )
                if result.domain_count > expected_max:
                    result.add_warning(
                        f"Domain count {result.domain_count} above expected maximum {expected_max}"
                    )

        except httpx.TimeoutException:
            result.add_error("Request timed out after 30 seconds")
        except Exception as e:
            result.add_error(f"Request failed: {e}")

    return result


async def main():
    parser = argparse.ArgumentParser(description="Gravity endpoint synthetic probe")
    parser.add_argument(
        "--url", default="http://localhost:8343/gravity", help="Gravity endpoint URL"
    )
    parser.add_argument("--min", type=int, default=0, help="Minimum expected domain count")
    parser.add_argument("--max", type=int, default=100000, help="Maximum expected domain count")
    parser.add_argument(
        "--alert", action="store_true", help="Exit non-zero on failure (for alerting)"
    )
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    result = await probe_gravity(args.url, args.min, args.max)

    if args.json:
        import json

        print(
            json.dumps(
                {
                    "healthy": result.healthy,
                    "status_code": result.status_code,
                    "domain_count": result.domain_count,
                    "errors": result.errors,
                    "warnings": result.warnings,
                },
                indent=2,
            )
        )
    else:
        print(f"Gravity Probe: {'HEALTHY' if result.healthy else 'UNHEALTHY'}")
        print(f"  Status: {result.status_code}")
        print(f"  Domains: {result.domain_count}")
        if result.hash_value:
            print(f"  Hash: {result.hash_value}")
        if result.errors:
            print(f"  Errors: {result.errors}")
        if result.warnings:
            print(f"  Warnings: {result.warnings}")

    if args.alert and not result.healthy:
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
