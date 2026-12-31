"""Контракт запросов к Ozon Seller API: пути и поля тела.

Сверено с OpenAPI-схемой docs.ozon.ru от 29.12.2026. Ozon молча игнорирует
незнакомые поля, поэтому ошибка в имени фильтра выглядит как успешный ответ
с неверными данными — ловить её приходится здесь.
"""

import asyncio
import json
import pathlib
import re

import httpx
import pytest

from ozon_mcp import server
from ozon_mcp.client import SELLER_BASE, OzonSellerClient

RETIRED = (
    "/v3/posting/fbs/list", "/v2/posting/fbo/list", "/v3/posting/fbs/unfulfilled/list",
    "/v2/posting/fbs/act/create", "/v3/finance/transaction/list", "/v3/finance/transaction/totals",
    "/v1/actions/candidates", "/v1/actions/products", "/v1/actions/products/activate",
    "/v1/actions/products/deactivate", "/v1/actions/auto-add/products/list",
    "/v1/actions/auto-add/products/candidates", "/v1/actions/auto-add/products/delete",
    "/v1/supply-order/timeslot/get", "/v1/product/pictures/import", "/v2/finance/realization",
    "/v1/finance/cash-flow-statement/list", "/v1/review/list", "/v1/review/count",
    "/v1/review/comment/delete",
)


def call(method, *args, answers=None, **kwargs):
    """Вызвать метод клиента на подставном транспорте: (результат, [(путь, тело)])."""
    sent = []

    def handler(request):
        sent.append((request.url.path, json.loads(request.content or b"{}")))
        return httpx.Response(200, json=(answers or {}).get(request.url.path, {}))

    async def run():
        client = OzonSellerClient("1", "k")
        await client._http.aclose()
        client._http = httpx.AsyncClient(base_url=SELLER_BASE, transport=httpx.MockTransport(handler))
        try:
            return await getattr(client, method)(*args, **kwargs)
        finally:
            await client._http.aclose()

    return asyncio.run(run()), sent


def test_retired_endpoints_are_not_called():
    root = pathlib.Path(server.__file__).parent
    for name in ("client.py", "diagnostics.py"):
        called = set(re.findall(r'"(?:POST |GET )?(/v\d+/[a-z0-9/_-]+)', (root / name).read_text()))
        assert not called & set(RETIRED), name


def test_fbs_list_filters_by_statuses():
    _, sent = call("posting_fbs_list", "A", "B", limit=500, status="delivering", cursor="c")
    path, body = sent[0]
    assert path == "/v4/posting/fbs/list"
    assert body["filter"] == {"since": "A", "to": "B", "statuses": ["delivering"]}
    assert body["sort_dir"] == "DESC" and "dir" not in body
    assert body["limit"] == 100 and body["cursor"] == "c"


def test_unfulfilled_uses_its_own_endpoint_with_cutoff():
    _, sent = call("posting_fbs_unfulfilled")
    path, body = sent[0]
    assert path == "/v4/posting/fbs/unfulfilled/list"
    assert body["filter"]["statuses"] == ["awaiting_packaging", "awaiting_deliver"]
    assert body["filter"]["cutoff_from"] < body["filter"]["cutoff_to"]
    assert set(body["filter"]) == {"statuses", "cutoff_from", "cutoff_to"}


@pytest.mark.parametrize("method,args,path", [
    ("posting_fbo_list", ("A", "B"), "/v3/posting/fbo/list"),
    ("delivery_method_list", (), "/v2/delivery-method/list"),
    ("carriage_delivery_list", (), "/v2/carriage/delivery/list"),
    ("product_info_stocks", (), "/v4/product/info/stocks"),
])
def test_cursor_pagination(method, args, path):
    _, sent = call(method, *args, cursor="next")
    assert sent[0][0] == path and sent[0][1]["cursor"] == "next"
    assert not {"offset", "last_id", "dir"} & set(sent[0][1])
    _, sent = call(method, *args)
    assert "cursor" not in sent[0][1]


def test_activate_sends_price_as_money():
    _, sent = call("actions_products_activate", 7, [
        {"product_id": 1, "action_price": 990},
        {"product_id": 2, "action_price": 15.5, "currency": "CNY", "stock": 3},
        {"product_id": 3, "action_price": {"amount": "5", "currency": "KZT"}},
    ])
    assert sent == [("/v1/actions/products/update", {"action_id": 7, "products": [
        {"product_id": 1, "action_price": {"amount": "990", "currency": "RUB"}},
        {"product_id": 2, "action_price": {"amount": "15.5", "currency": "CNY"}, "stock": 3},
        {"product_id": 3, "action_price": {"amount": "5", "currency": "KZT"}},
    ]})]


def test_deactivate_and_auto_add_delete():
    _, sent = call("actions_products_deactivate", 7, [1, 2])
    assert sent == [("/v2/actions/products/deactivate", {"action_id": 7, "product_ids": ["1", "2"]})]
    _, sent = call("action_auto_add_delete", 7, "2026-12-30T00:00:00Z", [1])
    assert sent == [("/v2/actions/auto-add/products/delete", {
        "action_id": 7, "auto_add_date": "2026-12-30T00:00:00Z", "product_ids": ["1"]})]


def test_images_resolve_offer_id_from_product_id():
    result, sent = call("product_update_images", ["https://x/1.jpg"], product_id=5, answers={
        "/v3/product/info/list": {"items": [{"id": 5, "offer_id": "ART-5"}]},
        "/v2/product/pictures/import": {"task_id": 42},
    })
    assert result == {"task_id": 42}
    assert sent[-1] == ("/v2/product/pictures/import",
                        {"items": [{"offer_id": "ART-5", "images": ["https://x/1.jpg"]}]})


def test_images_do_not_touch_ozon_when_product_is_unknown():
    with pytest.raises(ValueError):
        call("product_update_images", ["https://x/1.jpg"])
    with pytest.raises(ValueError):
        call("product_update_images", ["https://x/1.jpg"], product_id=5)


def test_realization_walks_all_reports_of_the_month():
    result, sent = call("finance_realization", 2, 2028, answers={
        "/v1/report/finance/realization/list": {"reports": [{"number": "10"}, {"number": "11"}]},
        "/v1/report/finance/realization/number/create": {"code": "abc"},
        "/v1/report/info": {"result": {"status": "success", "file": "https://f.xlsx"}},
    })
    assert sent[0] == ("/v1/report/finance/realization/list", {"from": "2028-02-01", "to": "2028-02-29"})
    assert [r["number"] for r in result["reports"]] == ["10", "11"]
    assert result["reports"][0]["file"] == "https://f.xlsx" and result["reports"][0]["code"] == "abc"


def test_cash_flow_goes_to_balance_with_plain_dates():
    _, sent = call("finance_cash_flow", "2026-12-01T00:00:00Z", "2026-12-20T00:00:00Z")
    assert sent == [("/v1/finance/balance", {"date_from": "2026-12-01", "date_to": "2026-12-20"})]


def test_reviews_v2():
    _, sent = call("review_list", sku=[1], limit=500)
    assert sent == [("/v2/review/list", {"limit": 100, "sort_dir": "DESC", "filters": {"skus": ["1"]}})]
    _, sent = call("review_comment_delete", "c1", 77)
    assert sent == [("/v2/review/comment/delete", {"comment_id": "c1", "sku": 77})]


def test_supply_timeslots_v2():
    _, sent = call("supply_order_timeslots", 9)
    assert sent == [("/v2/supply-order/timeslot/list", {"order_id": 9})]


@pytest.mark.parametrize("tool,arguments,path", [
    ("ozon_actions_candidates", {"action_id": 1, "last_id": "z"}, "/v2/actions/candidates"),
    ("ozon_actions_products", {"action_id": 1}, "/v2/actions/products"),
    ("ozon_action_auto_add_delete",
     {"action_id": 1, "auto_add_date": "D", "product_ids": [1]}, "/v2/actions/auto-add/products/delete"),
    ("ozon_action_auto_add_products", {"action_id": 1, "auto_add_date": "D"}, "/v2/actions/auto-add/products/list"),
    ("ozon_product_update_images", {"offer_id": "A", "images": ["u"]}, "/v2/product/pictures/import"),
    ("ozon_product_stocks", {"cursor": "c"}, "/v4/product/info/stocks"),
    ("ozon_review_reply_delete", {"comment_id": "c", "sku": 1}, "/v2/review/comment/delete"),
    ("ozon_reviews", {"last_id": "z"}, "/v2/review/list"),
    ("ozon_orders_fbo", {"since": "A", "to": "B", "cursor": "c"}, "/v3/posting/fbo/list"),
    ("ozon_orders_fbs_unfulfilled", {}, "/v4/posting/fbs/unfulfilled/list"),
    ("ozon_delivery_methods", {"cursor": "c"}, "/v2/delivery-method/list"),
    ("ozon_carriage_delivery_list", {"cursor": "c"}, "/v2/carriage/delivery/list"),
    ("ozon_carriage_create", {"delivery_method_id": 5}, "/v1/carriage/create"),
    ("ozon_supply_order_timeslots", {"supply_order_id": 5}, "/v2/supply-order/timeslot/list"),
])
def test_tools_reach_the_new_endpoints(monkeypatch, tool, arguments, path):
    """Диспетчер передаёт аргументы инструмента в клиент под правильными именами."""
    sent = []

    async def fake_post(self, url, body=None):
        sent.append((url, body))
        return {}

    monkeypatch.setattr(OzonSellerClient, "_post", fake_post)
    monkeypatch.setattr(server, "_get_seller", lambda *a, **k: OzonSellerClient("1", "k"))
    asyncio.run(server._call_tool_impl(tool, {"shop_id": "a", **arguments}))
    assert sent and sent[0][0] == path
    for key in ("cursor", "last_id"):
        if key in arguments:
            assert sent[0][1][key] == arguments[key]
