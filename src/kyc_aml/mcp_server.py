"""MCP server exposing the KYC tools.

MCP (Model Context Protocol) = a standard plug for tools. Any MCP client (Claude Desktop,
Claude Code, the Agent SDK, CrewAI, LangGraph via adapters) can use these tools without
custom glue.

Run (stdio):  python -m kyc_aml.mcp_server
Claude Code:  claude mcp add kyc -- python -m kyc_aml.mcp_server
"""
from mcp.server.fastmcp import FastMCP

from kyc_aml.rag.store import get_store
from kyc_aml.store.db import get_session
from kyc_aml.tools.kyc_tools import KycTools

mcp = FastMCP("kyc-aml-tools")
_tools = KycTools(get_session, None)


def _t() -> KycTools:
    if _tools.policy_store is None:
        _tools.policy_store = get_store()
    return _tools


@mcp.tool()
def get_transaction(transaction_id: str) -> dict:
    """Get one transaction by id (canonical model)."""
    return _t().get_transaction(transaction_id)


@mcp.tool()
def get_customer_profile(account_id: str) -> dict:
    """Get the KYC profile of the customer who owns an account."""
    return _t().get_customer_profile(account_id)


@mcp.tool()
def get_account_activity(account_id: str, days: int = 30) -> dict:
    """Summarize an account's recent transactions."""
    return _t().get_account_activity(account_id, days)


@mcp.tool()
def screen_sanctions(name: str) -> dict:
    """Fuzzy-screen a person or company name against the sanctions list."""
    return _t().screen_sanctions(name)


@mcp.tool()
def search_policy(question: str) -> dict:
    """Search the bank's AML policies to cite the rule you rely on."""
    return _t().search_policy(question)


if __name__ == "__main__":
    mcp.run()
