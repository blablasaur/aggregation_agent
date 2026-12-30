"""Serveur MCP exposant les outils de l'agent."""
from mcp.server.fastmcp import FastMCP
from agreg.corpus import Index
from agreg.hal import search_hal

mcp = FastMCP("agreg-tools")
_index = None


@mcp.tool()
def search_corpus(query: str, k: int = 4) -> str:
    """Cherche des passages historiques dans le corpus local."""
    global _index
    _index = _index or Index()
    hits = _index.search(query, k)
    return "\n\n".join(f"[{h['id']}] {h['text']}" for h in hits) or "Aucun résultat."


@mcp.tool()
def search_web(query: str, k: int = 3) -> str:
    """Cherche des résumés d'articles d'histoire sur HAL."""
    return search_hal(query, k) or "Aucun résultat."


if __name__ == "__main__":
    mcp.run()