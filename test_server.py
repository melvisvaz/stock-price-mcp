from mcp.shared.memory import create_connected_server_and_client_session
import server
import httpx
import asyncio
import json
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

YAHOO_OK = {"chart": {"result": [{"meta": {"regularMarketPrice": 191.25, "chartPreviousClose": 190.0,
                                           "currency": "USD", "longName": "Apple Inc.", "fullExchangeName": "NasdaqGS", "regularMarketTime": 1764633600}}], "error": None}}
STOOQ_OK = "Symbol,Date,Time,Close\nAAPL.US,2026-12-01,22:00:05,191.10\n"

REAL = httpx.AsyncClient


def make(handler):
    real = REAL

    class Patched(real):
        def __init__(self, *a, **k):
            k["transport"] = httpx.MockTransport(handler)
            super().__init__(*a, **k)
    server.httpx.AsyncClient = Patched


async def call(t):
    async with create_connected_server_and_client_session(server.mcp._mcp_server) as s:
        tools = await s.list_tools()
        assert [x.name for x in tools.tools] == [
            "get_current_stock_price"], tools
        r = await s.call_tool("get_current_stock_price", {"ticker": t})
        return json.loads(r.content[0].text)


async def main():

    # 1 Yahoo ok
    make(lambda req: httpx.Response(200, json=YAHOO_OK))
    r = await call("AAPL")
    print(r["price"])

    print("ALL TESTS PASSED")
asyncio.run(main())
