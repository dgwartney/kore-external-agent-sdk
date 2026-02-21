"""Abstract base class for Kore.ai external agent handler logic."""
import abc

from kore_external_agent_sdk.logger import AgentLogger
from kore_external_agent_sdk.models import AgentRequest, AgentResponse, DebugItem


class BaseAgentHandler(abc.ABC):
    """Abstract base for Kore.ai external agent implementations.

    Subclass and implement :meth:`process`.  All infrastructure (session
    validation, ID generation, logging, response assembly) is managed by
    ``AgentRouter``.  The handler only fills in ``response.output`` and
    optionally ``response.debug``.

    A logger is created as an instance attribute at construction time,
    named after the concrete subclass.  ``AgentRouter.register()`` replaces
    it with the router's shared logger so all agents funnel through a single
    logging configuration.

    Override :meth:`on_startup` and :meth:`on_shutdown` for async lifecycle
    hooks (database connections, model loading, etc.).

    Example::

        from kore_external_agent_sdk import BaseAgentHandler
        from kore_external_agent_sdk.models import AgentRequest, AgentResponse, OutputItem

        class MyAgent(BaseAgentHandler):
            async def process(
                self, request: AgentRequest, response: AgentResponse
            ) -> AgentResponse:
                response.output = [
                    OutputItem(type="text", content=request.input[0].content)
                ]
                return response
    """

    def __init__(self) -> None:
        """Initialise with a per-class logger available immediately."""
        self.logger: AgentLogger = AgentLogger(name=type(self).__name__)

    @abc.abstractmethod
    async def process(
        self, request: AgentRequest, response: AgentResponse
    ) -> AgentResponse:
        """Fill the pre-populated response with the agent's output.

        ``response`` arrives pre-populated with ``messageId``, ``sessionInfo``
        (all IDs generated), and empty ``output`` / ``debug`` lists.
        The implementation **must** set ``response.output`` to a non-empty
        list.  It may also set ``response.debug``; the router clears it if
        the caller did not request debug output.

        Args:
            request:  Validated incoming ``AgentRequest``.
            response: Pre-populated ``AgentResponse`` (empty output/debug).

        Returns:
            The same ``AgentResponse`` with ``output`` populated.
        """

    def get_debug_thoughts(self, content: str) -> list[DebugItem]:
        """Return fallback debug thoughts when ``process()`` leaves debug empty.

        The router calls this when debug mode is active but the handler did
        not populate ``response.debug``.  Override to provide custom output.
        Return ``[]`` to suppress all fallback thoughts.

        Args:
            content: Raw text from the first input payload item.

        Returns:
            List of :class:`~kore_external_agent_sdk.models.DebugItem`.
        """
        return [
            DebugItem(type="thought", content="Analyzing the query..."),
            DebugItem(type="thought", content="Processing data..."),
        ]

    async def on_startup(self) -> None:
        """Called when the handler starts (override for async initialisation).

        Invoked by ``AgentRouter.startup()`` during FastAPI's lifespan
        startup.  Use for async setup: connecting databases, loading models,
        warming caches.  The default implementation logs an INFO message
        using the concrete subclass name.
        """
        self.logger.info(f"{type(self).__name__} on_startup called")

    async def on_shutdown(self) -> None:
        """Called when the handler stops (override for async cleanup).

        Invoked by ``AgentRouter.shutdown()`` during FastAPI's lifespan
        shutdown.  Use for async teardown: closing connections, flushing
        buffers.  The default implementation logs an INFO message using
        the concrete subclass name.
        """
        self.logger.info(f"{type(self).__name__} on_shutdown called")
