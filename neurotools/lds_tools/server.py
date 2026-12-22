from fastmcp import FastMCP
from .api import TOOLS

mcp = FastMCP("LDS-RNN")
for f in TOOLS:
    mcp.tool(f)


def main():
    mcp.run(transport="stdio", show_banner=False)


if __name__ == "__main__":
    main()
