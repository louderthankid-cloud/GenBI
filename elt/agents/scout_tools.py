from langchain.tools import tool
import httpx
from bs4 import BeautifulSoup
import json
import re
from bs4 import MarkupResemblesLocatorWarning
import warnings

warnings.filterwarnings("ignore", category=MarkupResemblesLocatorWarning)


@tool
def inspect_json(json_str: str) -> str:
    """анализ json"""
    try:
        data = json.loads(json_str)
    except Exception:
        return "Error: Not valid JSON"

    def describe(obj, depth=0):
        if depth > 2:
            return "..."
        if isinstance(obj, dict):
            return {k: describe(v, depth + 1) for k, v in list(obj.items())[:8]}
        if isinstance(obj, list):
            return (
                {"_array_length": len(obj), "_first_item": describe(obj[0], depth + 1)}
                if obj
                else []
            )
        return type(obj).__name__

    return json.dumps(describe(data), ensure_ascii=False, indent=2)


@tool
def parse_html_tables(url: str, headers_json: str = "{}") -> str:
    """
    извлекает таблицы и заголовки из html по юрл
    """
    try:
        headers = json.loads(headers_json)
        if "User-Agent" not in headers:
            headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

        r = httpx.get(url, headers=headers, timeout=15, follow_redirects=True)
        soup = BeautifulSoup(r.text, "html.parser")

        tables_info = []
        tables = soup.find_all("table", class_="wikitable")
        if not tables:
            tables = soup.find_all("table")

        for i, t in enumerate(tables[:30]):
            headers_list = [
                th.get_text(strip=True)
                for th in t.find_all(["th", "td"], limit=20)
                if th.name == "th"
            ]

            if not headers_list:
                first_row = t.find("tr")
                if first_row:
                    headers_list = [
                        th.get_text(strip=True)
                        for th in first_row.find_all(["th", "td"])
                    ]

            if not headers_list or len(headers_list) < 2:
                continue

            first_data_row = []
            rows = t.find_all("tr")
            if len(rows) > 1:
                for row in rows[1:3]:
                    tds = row.find_all("td")
                    if tds:
                        first_data_row = [
                            td.get_text(strip=True)[:50] for td in tds[:8]
                        ]
                        break

            tables_info.append(
                {
                    "table_index": i,
                    "headers": headers_list[:10],
                    "first_row_sample": first_data_row,
                }
            )

        if not tables_info:
            return "Tables not found or they are empty."

        return json.dumps(tables_info[:15], ensure_ascii=False)

    except Exception as e:
        return json.dumps({"error": str(e)})


@tool
def http_request(
    url: str,
    method: str = "GET",
    params_json: str = "{}",
    headers_json: str = "{}",
    body_json: str = "{}",
) -> str:
    """
    HTTP запрос
    """
    try:
        params = json.loads(params_json)
        headers = json.loads(headers_json)
        body = json.loads(body_json)

        request_kwargs = {
            "params": params,
            "headers": headers,
            "timeout": 15,
            "follow_redirects": True,
        }
        if body and method.upper() in ["POST", "PUT", "PATCH"]:
            request_kwargs["json"] = body

        r = httpx.request(method, url, **request_kwargs)
        content_type = r.headers.get("content-type", "")

        return json.dumps(
            {
                "status": r.status_code,
                "content_type": content_type,
                "is_json": "json" in content_type,
                "body": r.text[:],
            },
            ensure_ascii=False,
        )

    except Exception as e:
        return json.dumps({"error": str(e), "hint": "Check URL, syntax or try again."})


@tool
def find_json_in_html(html: str) -> str:
    """
    Ищет скрытые JSON-объекты на веб-страницах
    """
    soup = BeautifulSoup(html, "html.parser")
    results = []

    for script in soup.find_all(
        "script", type=["application/json", "application/ld+json"]
    ):
        if script.string:
            results.append(script.string.strip()[:2000])

    for script in soup.find_all("script"):
        text = script.string or ""
        matches = re.findall(
            r"(?:window\.\w+|var \w+)\s*=\s*([{\[].*)", text, re.DOTALL
        )
        for m in matches:
            results.append(m[:2000])

    return (
        json.dumps(results[:3], ensure_ascii=False)
        if results
        else "No embedded JSON found"
    )


@tool
def probe_pagination(
    base_url: str, params_json: str = "{}", headers_json: str = "{}"
) -> str:
    """
    Разведывает стратегию пагинации API (page/offset).
    """
    try:
        params = json.loads(params_json)
        headers = json.loads(headers_json)
        hints = {}

        # Пробуем page=1 и page=2
        r1 = httpx.get(
            base_url, params={**params, "page": 1}, headers=headers, timeout=10
        )
        r2 = httpx.get(
            base_url, params={**params, "page": 2}, headers=headers, timeout=10
        )

        hints["link_header"] = r1.headers.get("Link", "")
        hints["total_count_header"] = r1.headers.get("X-Total-Count", "")

        # Считаем, что page работает, если оба статуса 200 и ответы отличаются
        hints["page_strategy_works"] = (
            r1.status_code == 200 and r2.status_code == 200 and r1.text != r2.text
        )

        # Пробуем offset
        r3 = httpx.get(
            base_url,
            params={**params, "offset": 0, "limit": 10},
            headers=headers,
            timeout=10,
        )
        hints["offset_strategy_works"] = r3.status_code == 200

        # Анализ структуры верхнего уровня
        try:
            body = r1.json()
            hints["json_keys_top_level"] = (
                list(body.keys()) if isinstance(body, dict) else "array"
            )
        except Exception:
            hints["json_keys_top_level"] = "not json"

        return json.dumps(hints, ensure_ascii=False)

    except Exception as e:
        return json.dumps({"error": f"Pagination probe failed: {str(e)}"})


@tool
def analyze_source_url(url: str, headers_json: str = "{}") -> str:
    """
    анализ и инструкция для ллм
    """
    try:
        headers = json.loads(headers_json)
        if "User-Agent" not in headers:
            headers["User-Agent"] = (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )

        r = httpx.get(url, headers=headers, timeout=15, follow_redirects=True)
        content_type = r.headers.get("content-type", "").lower()
        body = r.text

        report = {
            "status": r.status_code,
            "final_url": str(r.url),
            "content_type": content_type,
            "size_bytes": len(body),
        }

        # 1. Если это чистый JSON API
        if "json" in content_type:
            report["source_type"] = "REST_API_JSON"
            report["recommendation"] = (
                "This is a direct API. Use `probe_pagination` if it's a list, or `http_request` to fetch data. Use `inspect_json` to understand the schema."
            )
            return json.dumps(report, ensure_ascii=False)

        # 2. Если это HTML, парсим его
        soup = BeautifulSoup(body, "html.parser")

        # Проверяем наличие таблиц
        tables = soup.find_all("table")
        valid_tables = [
            t for t in tables if len(t.find_all("tr")) > 1
        ]  # Таблицы где больше 1 строки

        # Проверяем признаки SPA (React, Vue, Angular)
        spa_signals_attrs = ["root", "app", "__next"]
        is_spa = any(soup.find(id=s) for s in spa_signals_attrs) or any(
            s in body for s in ["__NEXT_DATA__", "__nuxt__", "ng-version"]
        )

        # Ищем потенциальные API-эндпоинты в теле страницы
        api_hints = list(
            set(
                re.findall(
                    r'["\'](/(?:api|rest|data|service|v\d+)/[a-zA-Z0-9/_-]{3,})["\']',
                    body,
                )
            )
        )

        if is_spa:
            report["source_type"] = "MODERN_WEB_APP_SPA"
            report["spa_detected"] = True
            report["embedded_json_count"] = len(
                soup.find_all(
                    "script", type=["application/json", "application/ld+json"]
                )
            )
            report["recommendation"] = (
                "This is a JavaScript-rendered app. BeautifulSoup won't see the data. "
                "ACTION 1: Use `find_json_in_html` to extract embedded data (Next.js/Nuxt state). "
                "ACTION 2: Look at `possible_api_endpoints` and use `http_request` to query them directly."
            )
            if api_hints:
                report["possible_api_endpoints"] = api_hints[:5]

        elif valid_tables:
            report["source_type"] = "CLASSIC_HTML_TABLES"
            report["tables_found"] = len(valid_tables)
            report["recommendation"] = (
                "This is a classic HTML page with data tables. Use `parse_html_tables` to extract the rows and headers."
            )

        else:
            report["source_type"] = "STATIC_HTML_UNKNOWN"
            report["recommendation"] = (
                "No obvious tables or SPA frameworks found. The data might be in lists <ul>/<li> or unstructured text. You may need to write custom BeautifulSoup logic in the Coder phase."
            )

        return json.dumps(report, ensure_ascii=False)

    except Exception as e:
        return json.dumps(
            {
                "error": f"Failed to analyze URL: {str(e)}",
                "recommendation": "Check if the URL is correct or requires authentication/VPN.",
            }
        )


SCOUT_TOOLS = [
    # analyze_source_url,
    http_request,
    inspect_json,
    # parse_html_tables,
    # find_json_in_html,
    probe_pagination,
]
