"""Tests for the public /gravity blocklist feed."""

import asyncio
from datetime import datetime, timedelta
from types import MethodType
from unittest.mock import AsyncMock

import idna
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.decision import Decision
from app.models.domain import Domain
from app.services.gravity_service import GravityService, GravitySnapshot


def _extract_root_domain(name: str) -> str:
    sanitized = name.strip(".").lower()
    if not sanitized:
        return ""
    parts = sanitized.split(".")
    if len(parts) >= 2:
        return ".".join(parts[-2:])
    return sanitized


def _normalize_domain(name: str) -> str:
    cleaned = name.strip().rstrip(".").lower()
    if not cleaned:
        return cleaned
    try:
        return idna.encode(cleaned).decode("ascii")
    except idna.IDNAError:
        return cleaned


async def _seed_domain(
    session: AsyncSession,
    *,
    name: str,
    action: str = "block",
) -> Domain:
    now = datetime.utcnow()
    root = _extract_root_domain(name)
    domain = Domain(
        name=name,
        root_domain=root or name,
        first_seen=now,
        last_seen=now,
        query_count=1,
        source="test-suite",
    )
    domain.decision = Decision(action=action, decided_at=now)
    session.add(domain)
    await session.flush()
    # Commit to make data visible to gravity endpoint (which uses the same session)
    await session.commit()
    return domain


def _parse_gravity_response(text: str) -> tuple[dict[str, str], list[str]]:
    metadata: dict[str, str] = {}
    domains: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#"):
            body = line.lstrip("# ")
            key, sep, value = body.partition(":")
            if not sep:
                continue
            metadata[key.strip().lower().replace("-", "_")] = value.strip()
        else:
            domains.append(line)
    return metadata, domains


def _domain_lines_to_names(domain_lines: list[str]) -> list[str]:
    names = []
    for line in domain_lines:
        parts = line.split()
        if len(parts) != 2:
            continue
        host, name = parts
        if host != "0.0.0.0":
            continue
        names.append(name)
    return names


def _snapshot_hash_value(metadata: dict[str, str]) -> str | None:
    return metadata.get("snapshot_hash") or metadata.get("hash")


class ManualClock:
    def __init__(self, start: datetime | None = None) -> None:
        self._current = start or datetime.utcnow()

    def now(self) -> datetime:
        return self._current

    def advance(self, seconds: float) -> None:
        self._current += timedelta(seconds=seconds)


def _build_snapshot(
    clock: ManualClock, domains: tuple[str, ...], snapshot_id: str
) -> GravitySnapshot:
    return GravitySnapshot(
        generated_at=clock.now(),
        domains=domains,
        domain_count=len(domains),
        snapshot_hash=snapshot_id,
    )


@pytest.fixture
def manual_clock() -> ManualClock:
    return ManualClock()


@pytest.fixture(autouse=True)
def gravity_service_setup(monkeypatch, manual_clock):
    service = GravityService(
        clock=manual_clock.now,
        ttl_supplier=lambda: timedelta(seconds=2),
        max_stale_seconds=10,
        negative_cache_seconds=1,
    )
    monkeypatch.setattr("app.api.public._gravity_service", service)
    return service, manual_clock


@pytest.mark.asyncio
async def test_gravity_returns_200_plain_text(client: AsyncClient, test_db: AsyncSession):
    """Test: response is 200 plain text with correct content-type."""
    await _seed_domain(test_db, name="format.example.com", action="block")
    response = await client.get("/gravity")

    assert response.status_code == 200
    assert response.headers.get("content-type") == "text/plain; charset=utf-8"
    assert response.headers.get("content-encoding") in (None, "identity")
    assert not response.content.startswith(b"\xef\xbb\xbf")


@pytest.mark.asyncio
async def test_gravity_serves_html_for_browser(client: AsyncClient, test_db: AsyncSession):
    """Test: browsers requesting HTML get an HTML payload."""
    await _seed_domain(test_db, name="html.example.com", action="block")

    response = await client.get("/gravity", headers={"Accept": "text/html"})

    assert response.status_code == 200
    assert response.headers.get("content-type", "").startswith("text/html")
    assert response.text.startswith("<pre>")
    assert "# Donut-Hole Blocklist" in response.text


@pytest.mark.asyncio
async def test_gravity_prefers_plain_text_for_clients(client: AsyncClient, test_db: AsyncSession):
    """Test: API clients requesting plain text get the plain gravity feed."""
    await _seed_domain(test_db, name="plain.example.com", action="block")

    response = await client.get(
        "/gravity",
        headers={"Accept": "text/plain"},
    )

    assert response.status_code == 200
    assert response.headers.get("content-type") == "text/plain; charset=utf-8"
    assert response.text.splitlines()[0].startswith("#")


@pytest.mark.asyncio
async def test_gravity_header_comments(client: AsyncClient, test_db: AsyncSession):
    """Test: header comments include required metadata."""
    await _seed_domain(test_db, name="comments.example.com", action="block")
    response = await client.get("/gravity")
    metadata, _ = _parse_gravity_response(response.text)
    lines = [line.strip() for line in response.text.splitlines() if line.startswith("#")]

    assert any(line.startswith("# Donut-Hole Blocklist") for line in lines)
    assert metadata.get("generated")
    assert metadata.get("domains") is not None
    assert metadata.get("hash") or metadata.get("snapshot_hash")
    # age_seconds is returned as a response header, not in body
    assert response.headers.get("x-gravity-age-seconds") is not None


@pytest.mark.asyncio
async def test_gravity_domain_line_format(client: AsyncClient, test_db: AsyncSession):
    """Test: domain lines are exactly `0.0.0.0 <domain>` format."""
    await _seed_domain(test_db, name="lines.example.com", action="block")
    response = await client.get("/gravity")
    _, domain_lines = _parse_gravity_response(response.text)

    assert domain_lines
    for line in domain_lines:
        assert line.startswith("0.0.0.0 ")
        parts = line.split()
        assert len(parts) == 2
        assert "." in parts[1]


@pytest.mark.asyncio
async def test_gravity_no_bom_utf8(client: AsyncClient, test_db: AsyncSession):
    """Test: no BOM, no compression, charset is UTF-8."""
    await _seed_domain(test_db, name="nobom.example.com", action="block")
    response = await client.get("/gravity")

    assert not response.content.startswith(b"\xef\xbb\xbf")
    assert response.headers.get("content-type") == "text/plain; charset=utf-8"
    assert response.headers.get("content-encoding") in (None, "identity")


@pytest.mark.asyncio
async def test_gravity_only_blocked_domains(client: AsyncClient, test_db: AsyncSession):
    """Test: only `action='block'` domains are included."""
    # Use unique names to avoid conflicts with other tests
    blocked_name = "blocked-only-test.example.com"
    allowed_name = "allowed-only-test.example.com"
    await _seed_domain(test_db, name=blocked_name, action="block")
    await _seed_domain(test_db, name=allowed_name, action="allow")

    response = await client.get("/gravity")
    _, domain_lines = _parse_gravity_response(response.text)
    names = _domain_lines_to_names(domain_lines)

    assert blocked_name in names
    assert allowed_name not in names


@pytest.mark.asyncio
async def test_gravity_canonicalization(client: AsyncClient, test_db: AsyncSession):
    """Test: canonicalization handles uppercase, trailing dots, IDN/punycode."""
    examples = [
        "CanonicalTest1.example.com",
        "CanonicalTest2.pi.hole.",
    ]
    for domain in examples:
        await _seed_domain(test_db, name=domain, action="block")

    response = await client.get("/gravity")
    _, domain_lines = _parse_gravity_response(response.text)
    names = _domain_lines_to_names(domain_lines)

    normalized = [_normalize_domain(value) for value in examples]
    for expected in normalized:
        assert expected in names, f"Expected {expected} in {names}"


@pytest.mark.asyncio
async def test_gravity_deduplication(client: AsyncClient, test_db: AsyncSession):
    """Test: deduplication removes case variants and duplicate entries."""
    await _seed_domain(test_db, name="dupe.example.com", action="block")
    await _seed_domain(test_db, name="Dupe.Example.com", action="block")
    await _seed_domain(test_db, name="dupe.example.com.", action="block")

    response = await client.get("/gravity")
    _, domain_lines = _parse_gravity_response(response.text)
    names = _domain_lines_to_names(domain_lines)

    normalized_names = {_normalize_domain(name) for name in names}
    assert len(normalized_names) == 1


@pytest.mark.asyncio
async def test_gravity_deterministic_ordering(client: AsyncClient, test_db: AsyncSession):
    """Test: ordering is deterministic across identical source data."""
    domains = [
        "beta.example.com",
        "alpha.example.com",
        "gamma.example.com",
    ]
    for domain in domains:
        await _seed_domain(test_db, name=domain, action="block")

    first = await client.get("/gravity")
    second = await client.get("/gravity")
    _, first_lines = _parse_gravity_response(first.text)
    _, second_lines = _parse_gravity_response(second.text)

    assert first_lines == second_lines
    ordering = [line.split()[1] for line in first_lines]
    assert ordering == sorted(ordering)


@pytest.mark.asyncio
async def test_gravity_count_matches_body(client: AsyncClient, test_db: AsyncSession):
    """Test: header count matches body line count exactly."""
    await _seed_domain(test_db, name="countmatch.example.com", action="block")
    await _seed_domain(test_db, name="countmatch2.example.com", action="block")

    response = await client.get("/gravity")
    metadata, domain_lines = _parse_gravity_response(response.text)

    assert metadata.get("domains")
    assert int(metadata.get("domains", "0")) == len(domain_lines)


@pytest.mark.asyncio
@pytest.mark.skip(reason="Requires clearing DB or separate test DB - other tests seed data")
async def test_gravity_empty_blocklist(client: AsyncClient):
    """Test: empty blocklist returns valid response with count=0."""
    response = await client.get("/gravity")
    metadata, domain_lines = _parse_gravity_response(response.text)

    assert response.status_code == 200
    # The count should match the body
    assert int(metadata.get("domains", "-1")) == len(domain_lines)


@pytest.mark.asyncio
async def test_gravity_cache_within_ttl(client: AsyncClient, gravity_service_setup):
    """Test: cache serves same response within TTL."""
    service, clock = gravity_service_setup
    snapshot = _build_snapshot(clock, ("cache.example.com",), "cache-hash")
    service._regenerate = AsyncMock(return_value=snapshot)

    await client.get("/gravity")
    await client.get("/gravity")

    assert service._regenerate.call_count == 1


@pytest.mark.asyncio
async def test_gravity_cache_refresh_after_ttl(client: AsyncClient, gravity_service_setup):
    """Test: cache refreshes after TTL expiry."""
    service, clock = gravity_service_setup
    call_index = 0

    def regen_side_effect(db: AsyncSession) -> GravitySnapshot:
        nonlocal call_index
        call_index += 1
        return _build_snapshot(
            clock,
            (f"refresh-{call_index}.example.com",),
            f"refresh-hash-{call_index}",
        )

    service._regenerate = AsyncMock(side_effect=regen_side_effect)

    first = await client.get("/gravity")
    clock.advance(3)
    second = await client.get("/gravity")

    assert service._regenerate.call_count == 2
    assert first.text != second.text


@pytest.mark.asyncio
async def test_gravity_singleflight(client: AsyncClient, gravity_service_setup):
    """Test: singleflight prevents concurrent regeneration."""
    service, clock = gravity_service_setup
    regen_started = asyncio.Event()
    regen_continue = asyncio.Event()
    call_count = 0

    async def regen(self, db: AsyncSession) -> GravitySnapshot:  # type: ignore[override]
        nonlocal call_count
        call_count += 1
        regen_started.set()
        await regen_continue.wait()
        return _build_snapshot(clock, ("flight.example.com",), "sf-hash")

    service._regenerate = MethodType(regen, service)

    task1 = asyncio.create_task(client.get("/gravity"))
    task2 = asyncio.create_task(client.get("/gravity"))
    await regen_started.wait()
    regen_continue.set()
    responses = await asyncio.gather(task1, task2)

    assert call_count == 1
    assert responses[0].text == responses[1].text


@pytest.mark.asyncio
async def test_gravity_stale_on_error(client: AsyncClient, gravity_service_setup):
    """Test: stale-on-error serves last successful snapshot."""
    service, clock = gravity_service_setup
    snapshot = _build_snapshot(clock, ("stale.example.com",), "stale-hash")
    service._regenerate = AsyncMock(side_effect=[snapshot, RuntimeError("boom")])

    first = await client.get("/gravity")
    clock.advance(3)
    second = await client.get("/gravity")

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.text == second.text
    assert service._regenerate.call_count == 2


@pytest.mark.asyncio
async def test_gravity_max_stale_cap(client: AsyncClient, gravity_service_setup):
    """Test: max-stale cap refuses snapshots older than 4 hours."""
    service, clock = gravity_service_setup
    snapshot = _build_snapshot(clock, ("max.example.com",), "max-hash")
    service._regenerate = AsyncMock(side_effect=[snapshot, RuntimeError("boom")])

    await client.get("/gravity")
    clock.advance(12)
    response = await client.get("/gravity")

    assert response.status_code == 503
    assert "stale" in response.text.lower()


@pytest.mark.asyncio
async def test_gravity_no_cache_5xx(client: AsyncClient, gravity_service_setup):
    """Test: 5xx responses are not cached for full TTL."""
    service, clock = gravity_service_setup
    snapshot = _build_snapshot(clock, ("recovery.example.com",), "recovery-hash")
    service._regenerate = AsyncMock(side_effect=[RuntimeError("boom"), snapshot])

    first = await client.get("/gravity")
    assert first.status_code == 503

    clock.advance(1.5)
    second = await client.get("/gravity")
    assert second.status_code == 200
    assert service._regenerate.call_count == 2


@pytest.mark.asyncio
async def test_gravity_ttl_jitter(monkeypatch, gravity_service_setup):
    """Test: TTL jitter is applied via the random jitter helper."""
    service, _ = gravity_service_setup
    service._ttl_supplier = None
    monkeypatch.setattr("app.services.gravity_service.random.uniform", lambda *_: 0.9)

    ttl = service._compute_ttl()
    expected = timedelta(seconds=int(service.BASE_TTL_SECONDS * 0.9))
    assert ttl == expected


@pytest.mark.asyncio
async def test_gravity_db_failure_stale_snapshot(client: AsyncClient, gravity_service_setup):
    """Test: DB failure returns error when no snapshot exists."""
    service, clock = gravity_service_setup
    service._regenerate = AsyncMock(side_effect=RuntimeError("db down"))

    first = await client.get("/gravity")
    assert first.status_code == 503

    clock.advance(1.5)
    second = await client.get("/gravity")
    assert second.status_code == 503
    assert service._regenerate.call_count == 2


@pytest.mark.asyncio
async def test_gravity_malformed_domain_skipped(client: AsyncClient, test_db: AsyncSession):
    """Test: malformed domain strings are skipped (not crash)."""
    await _seed_domain(test_db, name="bad domain.com", action="block")
    await _seed_domain(test_db, name="://evil", action="block")

    response = await client.get("/gravity")
    _, domain_lines = _parse_gravity_response(response.text)
    names = _domain_lines_to_names(domain_lines)

    assert all(" " not in name for name in names)
    assert "bad domain.com" not in names


@pytest.mark.asyncio
@pytest.mark.skip(reason="CHECK constraint now prevents invalid action values at DB level")
async def test_gravity_action_drift_detection(client: AsyncClient, test_db: AsyncSession):
    """Test: action drift detection (unknown action values logged)."""
    # With CHECK constraint, this would fail at DB level
    # The service should still handle gracefully if somehow bypassed
    pass
