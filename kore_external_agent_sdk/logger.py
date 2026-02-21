"""
Structured logger for the Kore.ai external agent SDK.

Provides ``AgentLogger``, a thin wrapper around Python's stdlib ``logging``
module that appends ``key=value`` pairs to every log line and formats
timestamps in ISO-8601 style.
"""

import logging


class AgentLogger:
    """Class-based logger wrapping stdlib logging with key=value extra fields.

    Each instance wraps a named ``logging.Logger``.  Handlers are added only
    once per name, so constructing multiple ``AgentLogger`` instances with the
    same name is safe and produces no duplicate output.

    Args:
        name: The logger name (used as the ``%(name)s`` field). Defaults to
            ``"agent_api"``.
        level: The initial logging level (e.g. ``logging.INFO``). Defaults to
            ``logging.INFO``.

    Example::

        logger = AgentLogger(name="my_service", level=logging.DEBUG)
        logger.info("Server started", host="0.0.0.0", port=8000)
        # → 2026-02-21T12:00:00 INFO     my_service Server started host=0.0.0.0 port=8000
    """

    def __init__(self, name: str = "agent_api", level: int = logging.INFO) -> None:
        self._logger = logging.getLogger(name)
        self._logger.setLevel(level)
        self._logger.propagate = False
        if not self._logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                fmt="%(asctime)s %(levelname)-8s %(name)s %(message)s",
                datefmt="%Y-%m-%dT%H:%M:%S",
            )
            handler.setFormatter(formatter)
            self._logger.addHandler(handler)

    def _format_message(self, message: str, **extra) -> str:
        """Append ``key=value`` pairs to *message*.

        Args:
            message: The base log message.
            **extra: Arbitrary keyword arguments appended as ``key=value`` pairs.

        Returns:
            The formatted string, e.g. ``"msg key1=v1 key2=v2"``.
        """
        if extra:
            pairs = " ".join(f"{k}={v}" for k, v in extra.items())
            return f"{message} {pairs}"
        return message

    def debug(self, message: str, **extra) -> None:
        """Emit a DEBUG-level log message.

        Args:
            message: The log message text.
            **extra: Arbitrary keyword arguments appended as ``key=value`` pairs.
        """
        self._logger.debug(self._format_message(message, **extra))

    def info(self, message: str, **extra) -> None:
        """Emit an INFO-level log message.

        Args:
            message: The log message text.
            **extra: Arbitrary keyword arguments appended as ``key=value`` pairs.
        """
        self._logger.info(self._format_message(message, **extra))

    def warning(self, message: str, **extra) -> None:
        """Emit a WARNING-level log message.

        Args:
            message: The log message text.
            **extra: Arbitrary keyword arguments appended as ``key=value`` pairs.
        """
        self._logger.warning(self._format_message(message, **extra))

    def error(self, message: str, **extra) -> None:
        """Emit an ERROR-level log message.

        Args:
            message: The log message text.
            **extra: Arbitrary keyword arguments appended as ``key=value`` pairs.
        """
        self._logger.error(self._format_message(message, **extra))
