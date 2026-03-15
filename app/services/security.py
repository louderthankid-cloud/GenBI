import sqlparse
from sqlparse.sql import Statement, IdentifierList, Identifier
import sqlglot
from sqlglot import exp
from typing import List, Optional
import re


def validate_and_format_sql(sql: str, allowed_tables: List[str]) -> str:
    """
    Валидация SQL.
    """
    try:
        parsed = sqlglot.parse_one(sql, read="postgres")
    except Exception as e:
        raise ValueError(f"Invalid SQL syntax: {e}")

    if not isinstance(parsed, exp.Select):
        raise ValueError("Only SELECT statements allowed")

    allowed_set = {t.lower() for t in allowed_tables}

    cte_names = set()
    # Ищем все определения CTE в запросе
    for cte in parsed.find_all(exp.CTE):
        if cte.alias:
            cte_names.add(cte.alias.lower())

    # Находим все ссылки на таблицы в запросе
    for table in parsed.find_all(exp.Table):
        table_name = table.name.lower()

        if table_name in cte_names:
            continue

        if table_name not in allowed_set:
            raise ValueError(
                f"Access denied: Table '{table_name}' is not in the allowed list. "
                f"Allowed: {list(allowed_set)[:3]}..."
            )

    if not parsed.args.get("limit"):
        parsed = parsed.limit(100)
    else:
        limit_node = parsed.args["limit"]
        current_limit = 1001

        try:
            limit_expr = limit_node.this
            if limit_expr:
                current_limit = int(limit_expr.name)
        except (ValueError, AttributeError):
            pass

        if current_limit > 1000:
            parsed = parsed.limit(1000)

    return parsed.sql(dialect="postgres", pretty=True)
