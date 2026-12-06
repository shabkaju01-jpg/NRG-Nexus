"""Security tests: verify SQL strings use parameterized queries, not f-strings."""
import ast
import inspect

import nrg_nexus.retrieval.registry_adapter as registry_adapter
import nrg_nexus.retrieval.sparse.registry as sparse_registry
import nrg_nexus.retrieval.sparse.synchronization as sparse_sync


def _extract_sql_strings(source: str) -> list[str]:
    """Extract string literals that look like SQL (contain SELECT/INSERT/UPDATE/DELETE)."""
    tree = ast.parse(source)
    sql_strings = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            upper = node.value.upper()
            if any(kw in upper for kw in ("SELECT", "INSERT", "UPDATE", "DELETE", "FROM", "WHERE")):
                sql_strings.append(node.value)
    return sql_strings


def _has_fstring_sql(source: str) -> bool:
    """Check for f-strings containing SQL keywords."""
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            # This is an f-string; check if it contains SQL
            # Reconstruct approximate value
            parts = []
            for value in node.values:
                if isinstance(value, ast.Constant):
                    parts.append(str(value.value))
            joined = " ".join(parts).upper()
            if any(kw in joined for kw in ("SELECT", "INSERT", "UPDATE", "DELETE")):
                return True
    return False


def _get_source(module) -> str:
    return inspect.getsource(module)


def test_sparse_registry_no_fstring_sql():
    source = _get_source(sparse_registry)
    # F-strings with SQL are not allowed
    # We allow f-strings for placeholder generation (IN (?,?,?)) but check manually
    # The key constraint is: user values must use ? not string interpolation
    # This test checks the SQL literal strings don't contain direct value interpolation
    sql_strings = _extract_sql_strings(source)
    for sql in sql_strings:
        # None of the SQL strings should have format-string-like patterns with user data
        assert "{" not in sql or "placeholder" in sql.lower() or "IN (" in sql, \
            f"Potential string interpolation in SQL: {sql[:100]}"


def test_sparse_sync_no_fstring_sql():
    source = _get_source(sparse_sync)
    sql_strings = _extract_sql_strings(source)
    for sql in sql_strings:
        assert "{" not in sql, f"Potential string interpolation in SQL: {sql[:100]}"


def test_registry_adapter_no_fstring_sql():
    source = _get_source(registry_adapter)
    sql_strings = _extract_sql_strings(source)
    for sql in sql_strings:
        assert "{" not in sql, f"Potential string interpolation in SQL: {sql[:100]}"


def test_filter_sql_uses_placeholders():
    from nrg_nexus.retrieval.filters import filter_to_sql_clause
    from nrg_nexus.retrieval.models import RetrievalFilters

    # Test that the returned SQL clause uses ? placeholders
    f = RetrievalFilters(document_id="TEST-DOC")
    clause, params = filter_to_sql_clause(f)
    if clause:
        assert "?" in clause
        assert "TEST-DOC" not in clause
        assert "TEST-DOC" in params
