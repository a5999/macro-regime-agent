"""ECOS MCP 서버: 에이전트가 한국은행 통계를 검색·조회한다.
실행: python -m mcp_servers.ecos_server  (환경변수 ECOS_API_KEY 필요)"""
from mcp.server.mcpserver import MCPServer

from mra.sources import ecos

mcp = MCPServer("ecos")


@mcp.tool()
def search_tables(keyword: str) -> list[dict]:
    """통계표 이름에 keyword가 들어간 ECOS 통계표 목록(코드, 이름, 주기)."""
    return [{"code": r["STAT_CODE"], "name": r["STAT_NAME"], "cycle": r.get("CYCLE")}
            for r in ecos.table_list(keyword)]


@mcp.tool()
def list_items(stat_code: str) -> list[dict]:
    """통계표의 항목 코드 목록."""
    return [{"item": r["ITEM_CODE"], "name": r["ITEM_NAME"], "cycle": r.get("CYCLE"),
             "start": r.get("START_TIME"), "end": r.get("END_TIME")} for r in ecos.item_list(stat_code)]


@mcp.tool()
def get_series(stat_code: str, cycle: str, start: str, end: str, item: str = "") -> list[dict]:
    """시계열 조회. cycle D는 YYYYMMDD, M은 YYYYMM."""
    rows, _ = ecos.statistic_search(stat_code, cycle, start, end, item)
    return [{"time": r["TIME"], "value": r["DATA_VALUE"], "unit": r.get("UNIT_NAME")} for r in rows]


if __name__ == "__main__":
    mcp.run()
