#!/usr/bin/env python3
"""Minimal stdio MCP server for this project's local SearXNG instance."""

import json
import sys
from urllib.parse import urlencode
from urllib.request import urlopen

BASE_URL = "http://127.0.0.1:8081/search"

TOOLS = [
    {
        "name": "search",
        "description": "Search the web through this project's SearXNG instance.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search terms.",
                },
                "language": {
                    "type": "string",
                    "description": "Optional language or region code, such as es-ES or en-US.",
                },
                "categories": {
                    "type": "string",
                    "description": "Optional SearXNG categories, e.g. general or news.",
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of results to return (1-20; default 10).",
                },
            },
            "required": ["query"],
        },
    }
]


def search(arguments):
    query = str(arguments.get("query", "")).strip()
    if not query:
        raise ValueError("query must not be empty")

    limit = max(1, min(int(arguments.get("limit", 10)), 20))
    params = {"q": query, "format": "json"}
    if arguments.get("language"):
        params["language"] = str(arguments["language"])
    if arguments.get("categories"):
        params["categories"] = str(arguments["categories"])

    request_url = f"{BASE_URL}?{urlencode(params)}"
    with urlopen(request_url, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))

    results = []
    for item in payload.get("results", [])[:limit]:
        results.append(
            {
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "content": item.get("content", ""),
                "engine": item.get("engine", ""),
                "publishedDate": item.get("publishedDate"),
            }
        )
    return {"query": payload.get("query", query), "results": results}


def send(message):
    sys.stdout.write(json.dumps(message, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def handle(message):
    method = message.get("method")
    request_id = message.get("id")

    if method == "initialize":
        send(
            {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "protocolVersion": message.get("params", {}).get(
                        "protocolVersion", "2025-11-25"
                    ),
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "searxng", "version": "1.0.0"},
                },
            }
        )
    elif method == "ping":
        send({"jsonrpc": "2.0", "id": request_id, "result": {}})
    elif method == "tools/list":
        send({"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}})
    elif method == "tools/call":
        params = message.get("params", {})
        try:
            if params.get("name") != "search":
                raise ValueError(f"Unknown tool: {params.get('name')}")
            result = search(params.get("arguments", {}))
            send(
                {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "content": [
                            {"type": "text", "text": json.dumps(result, ensure_ascii=False)}
                        ],
                        "structuredContent": result,
                    },
                }
            )
        except Exception as error:
            send(
                {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "isError": True,
                        "content": [{"type": "text", "text": str(error)}],
                    },
                }
            )
    elif request_id is not None:
        send(
            {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }
        )


def main():
    for line in sys.stdin:
        try:
            handle(json.loads(line))
        except Exception as error:
            print(f"Invalid MCP message: {error}", file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
