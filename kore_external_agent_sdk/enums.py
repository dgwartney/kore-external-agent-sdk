"""
Enumerations for the Kore.ai external agent SDK.

Defines all typed enum constants used in request and response models
to enforce valid values at the Pydantic validation boundary.
"""

from enum import Enum


class DebugMode(str, Enum):
    """Controls the level of debug information returned in the agent response.

    Members:
        full: Return all debug output including thoughts and metadata.
        no: Suppress all debug output.
        thoughts: Return only thought-trace entries.
    """

    full = "full"
    no = "no"
    thoughts = "thoughts"


class StreamMode(str, Enum):
    """Specifies the streaming delivery mode for agent output.

    Members:
        tokens: Stream output token-by-token.
        messages: Stream output as complete messages.
    """

    tokens = "tokens"
    messages = "messages"


class InputType(str, Enum):
    """Describes the media type of an input payload item.

    Members:
        text: Plain-text input content.
    """

    text = "text"


class SessionIdentityType(str, Enum):
    """Identifies the role of a session identity entry.

    Members:
        session_reference: Identifies the conversation session.
        user_reference: Identifies the end user.
    """

    session_reference = "sessionReference"
    user_reference = "userReference"
