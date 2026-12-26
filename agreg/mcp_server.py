"""Serveur MCP exposant les outils de l'agent."""
from mcp.server.fastmcp import FastMCP
from agreg.corpus import Index

mcp = FastMCP("agreg-tools")
_index = None


@mcp.tool()
def search_corpus(query: str, k: int = 4) -> str:
    """Cherche des passages historiques en français. Renvoie 'identifiant | texte'."""
    global _index
    _index = _index or Index()
    hits = _index.search(query, k)
    return "\n\n".join(f"[{h['id']}] {h['text']}" for h in hits) or "Aucun résultat."


if __name__ == "__main__":
    mcp.run()
