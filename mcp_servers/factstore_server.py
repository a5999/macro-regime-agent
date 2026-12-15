"""Fact Store MCP 서버: 에이전트가 산출물에 쓰는 숫자는 반드시 여기서 꺼낸다.
숫자를 새로 '쓰는' 도구는 없다. 숫자는 코드(백테스트)만 기록한다."""
import os

from mcp.server.mcpserver import MCPServer

from mra.factstore import FactStore

mcp = MCPServer("factstore")
store = FactStore(os.environ.get("FACTSTORE_DB", "data/factstore.sqlite"))


@mcp.tool()
def list_facts() -> dict:
    """사용 가능한 fact_id와 값 전체."""
    return store.all_facts()


@mcp.tool()
def get_fact(fact_id: str) -> dict:
    """fact_id 하나의 값·단위·설명. 없으면 오류 → 에이전트는 그 숫자를 쓸 수 없다."""
    return store.fact(fact_id)


if __name__ == "__main__":
    mcp.run()
