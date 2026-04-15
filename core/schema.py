from typing import Literal, Optional

from pydantic import BaseModel, Field


class FinancialRoutingLogic(BaseModel):
    """
    Logic for routing a query to the appropriate financial agent
    or denying it if it is non-financial.
    """

    is_finance_related: bool = Field(
        ...,
        description="True if the user's query is about finance, markets, banking, or taxes. False otherwise.",
    )
    reasoning: str = Field(
        ...,
        description="Brief explanation of why the query was classified as finance-related or not.",
    )
    selected_agent: Optional[Literal["Brain", "Bookkeeper"]] = Field(
        None,
        description="The name of the sub-agent best suited for the task. Leave null if is_finance_related is False.",
    )
    message: Optional[str] = Field(
        None,
        description="""A polite message explaining that the request was denied because if it is not finance-related.
                    If is_finance_related is True, this should be None.""",
    )
