from typing import Annotated, TypedDict, Optional, List, Any
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    user_message: str
    messages: Annotated[List[Any], add_messages]
    tool_results: Optional[List[Any]]
    final_response: Optional[str]