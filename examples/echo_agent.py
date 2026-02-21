"""
Echo agent example — the simplest possible BaseAgentHandler implementation.

Copy this file as a starting point for your own agent.
"""
from kore_external_agent_sdk import BaseAgentHandler
from kore_external_agent_sdk.models import AgentRequest, AgentResponse, OutputItem


class EchoAgentHandler(BaseAgentHandler):
    """Returns the caller's input content unchanged.

    Use this as the minimal reference implementation of ``BaseAgentHandler``.
    It demonstrates:
    - How to access request fields via ``request.input[0].content``.
    - How to set ``response.output`` with an ``OutputItem``.
    - That ``on_startup`` / ``on_shutdown`` and ``get_debug_thoughts`` can
      be omitted entirely when the defaults are sufficient.

    Registration::

        router = AgentRouter(app, logger)
        router.register("echo", EchoAgentHandler())
        # → POST /agents/echo
    """

    async def process(
        self, request: AgentRequest, response: AgentResponse
    ) -> AgentResponse:
        """Return the input content unchanged.

        Args:
            request:  Validated incoming ``AgentRequest``.
            response: Pre-populated ``AgentResponse`` (empty output/debug).

        Returns:
            The response with ``output`` set to the input text.
        """
        response.output = [
            OutputItem(type="text", content=request.input[0].content)
        ]
        return response
