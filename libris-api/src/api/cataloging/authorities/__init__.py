"""Persistência de autoridades bibliográficas."""

from api.cataloging.authorities.models import Agent, Authority, AuthorityIdentifier, AuthorityLabel
from api.cataloging.authorities.commands import (
    AuthorityIdentifierInput,
    AuthorityLabelInput,
    CreateAgentCommand,
    UpdateAgentCommand,
)
from api.cataloging.authorities.service import (
    AgentReference,
    create_agent,
    get_agent,
    resolve_agents,
    update_agent,
)

__all__ = ["Agent", "Authority", "AuthorityIdentifier", "AuthorityLabel", "AuthorityIdentifierInput",
           "AuthorityLabelInput", "CreateAgentCommand", "UpdateAgentCommand", "AgentReference",
           "create_agent", "get_agent", "resolve_agents", "update_agent"]
