import asyncio

from mra.factstore import FactStore


def test_factstore_mcp_lists_tools_and_refuses_unknown(tmp_path, monkeypatch):
    db = tmp_path / "f.sqlite"
    FactStore(str(db)).put_fact("holdout.hit_rate", 0.5, "", "x", "test", {}, "r")
    monkeypatch.setenv("FACTSTORE_DB", str(db))
    import importlib
    import mcp_servers.factstore_server as fs
    importlib.reload(fs)
    names = {t.name for t in asyncio.run(fs.mcp.list_tools())}
    assert {"list_facts", "get_fact"} <= names
    assert fs.get_fact("holdout.hit_rate")["value"] == 0.5
    try:
        fs.get_fact("made_up")
        assert False
    except KeyError:
        pass


def test_ecos_mcp_tools_registered():
    import mcp_servers.ecos_server as es
    names = {t.name for t in asyncio.run(es.mcp.list_tools())}
    assert {"search_tables", "list_items", "get_series"} <= names
