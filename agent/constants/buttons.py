"""Ids of the tappable answers under the agent's replies."""

from agent.constants.base import ConstantNamespace


class ButtonId(ConstantNamespace):
    """Ids carried by the tappable answers: "<action>:<message id>", so a tap can be traced back to its message.

    The action word must be a ButtonAction value; a pick also carries the option's number.
    """

    SEPARATOR = ":"
    UNDO = "undo:{}"
    YES = "yes:{}"
    NO = "no:{}"
    PICK = "pick:{}:{}"
