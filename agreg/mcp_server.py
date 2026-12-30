from mcp.server.fastmcp import FastMCP
from agreg.corpus import Index
from hal import search_hal
mcp = FastMCP("agreg-tools")
_index = None


@mcp.tool()
def search_corpus(query: str, k: int = 4) -> str:
    global _index
    _index = _index or Index()
    hits = _index.search(query, k)
    return "\n\n".join(f"[{h['id']}] {h['text']}" for h in hits) or "Aucun résultat."

@mcp.tool()
def search_web(query: str, k: int = 4) -> str:
    hits = search_hal(query,k)
    if len(hits) > 0:
        return hits
    else:
        return "Aucun Résultat"


if __name__ == "__main__":
    mcp.run()
