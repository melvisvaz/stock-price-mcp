# stock-price-mcp

A small MCP server with one tool, `get_current_stock_price(ticker)`. No API key or subscription.
Sources: Yahoo Finance public chart endpoint, with Stooq as a fallback (US tickers). Quotes are delayed ~15 min.

## Run
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python test_server.py                                # offline tests (mocked HTTP)
npx @modelcontextprotocol/inspector python server.py # try it interactively
```

## Add to Claude Desktop (`claude_desktop_config.json`)
```json
{
  "mcpServers": {
    "stock-price": {
      "command": "/absolute/path/to/.venv/bin/python",
      "args": ["/absolute/path/to/server.py"]
    }
  }
}
```

## Add to Claude Code
```bash
claude mcp add stock-price -- /absolute/path/to/.venv/bin/python /absolute/path/to/server.py
```

## Example result
```json
{"ticker": "AAPL", "name": "Apple Inc.", "price": 191.25, "currency": "USD",
 "previous_close": 190.0, "change": 1.25, "change_percent": 0.66,
 "exchange": "NasdaqGS", "as_of": "2025-12-02T00:00:00+00:00", "source": "Yahoo Finance"}
```

Notes: both endpoints are unofficial and can rate-limit or change without notice; informational use only, not trading.
