"""Обход страниц рекламных кампаний (issue #8): неполный список нельзя выдать за полный."""

import time

import httpx
import pytest

from ozon_mcp import shaping
from ozon_mcp.client import PERF_BASE, OzonPerformanceClient


def _client(handler):
    client = OzonPerformanceClient("id", "secret")
    client._token, client._token_at = "t", time.monotonic()
    client._http = httpx.AsyncClient(base_url=PERF_BASE, transport=httpx.MockTransport(handler))
    return client


def _ozon(total, after_last=400, cap=None, fail=None):
    """Кабинет с total кампаниями; after_last — статус за последней страницей (200 = пустой list)."""
    calls = []

    def handler(request):
        q = request.url.params
        page, size = int(q["page"]), int(q["pageSize"])
        calls.append(page)
        if fail and page == fail[0]:
            if isinstance(fail[1], int):
                return httpx.Response(fail[1], json={"error": "fail"})
            raise fail[1]
        size = min(size, cap or size)
        rows = [{"id": str(i)} for i in range(total)][(page - 1) * size:page * size]
        if not rows and page > 1 and after_last != 200:
            return httpx.Response(after_last, json={"error": "no such page"})
        return httpx.Response(200, json={"list": rows})

    return handler, calls


async def _run(handler, **kwargs):
    client = _client(handler)
    try:
        return await client.campaigns_list_all(**kwargs)
    finally:
        await client.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("total,after_last,cap", [
    (0, 200, None), (3, 200, None), (3, 400, None), (3, 404, None),
    (100, 200, None), (250, 200, None), (250, 400, None),
    (130, 400, 50),  # Ozon молча урезал pageSize: первая же страница неполная
])
async def test_all_pages_collected(total, after_last, cap):
    handler, _ = _ozon(total, after_last, cap)
    data = await _run(handler)
    assert [c["id"] for c in data["list"]] == [str(i) for i in range(total)]
    assert data["pagination"]["complete"] is True


@pytest.mark.asyncio
@pytest.mark.parametrize("total,fail", [
    (200, None),  # ошибка сразу после полной страницы — конец не подтверждён
    (250, (2, 429)), (250, (3, 500)), (3, (2, 500)), (3, (2, 403)),
    (250, (2, httpx.ReadTimeout("slow"))),
])
async def test_unconfirmed_end_is_reported(total, fail):
    handler, _ = _ozon(total, 400, fail=fail)
    data = await _run(handler)
    assert data["list"], "собранное не теряем"
    assert data["pagination"]["complete"] is False and data["pagination"]["reason"]
    _, notes = shaping.shape("ozon_ad_campaigns", {}, data)
    assert any("неполным" in n for n in notes)


@pytest.mark.asyncio
async def test_first_page_error_is_raised():
    handler, _ = _ozon(5, fail=(1, 400))
    with pytest.raises(httpx.HTTPStatusError):
        await _run(handler)


@pytest.mark.asyncio
async def test_repeating_page_stops_the_loop():
    def handler(request):
        return httpx.Response(200, json={"list": [{"id": str(i)} for i in range(100)]})

    data = await _run(handler)
    assert len(data["list"]) == 100
    assert data["pagination"]["complete"] is False and data["pagination"]["pages"] == 2


@pytest.mark.asyncio
async def test_page_limit_is_reported():
    handler, calls = _ozon(1000)
    data = await _run(handler, max_pages=3)
    assert len(data["list"]) == 300 and calls == [1, 2, 3]
    assert data["pagination"]["complete"] is False


@pytest.mark.asyncio
async def test_requested_ids_need_no_extra_request():
    handler, calls = _ozon(2)
    data = await _run(handler, campaign_ids=[0, 1])
    assert data["pagination"]["complete"] is True and calls == [1]


def test_size_guard_revokes_completeness():
    """Собрали всё, но ответ урезан по размеру — complete обязан стать false."""
    data = {"list": [{"id": str(i), "title": "x" * 500} for i in range(300)],
            "pagination": {"complete": True, "pages": 4}}
    shaped, notes = shaping.shape("ozon_ad_campaigns", {"view": "full"}, data)
    assert len(shaped["list"]) < 300 and notes
    assert shaped["pagination"]["complete"] is False
