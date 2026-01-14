"""Agent schemas for API requests and responses."""

from datetime import datetime

from pydantic import BaseModel


class AgentBase(BaseModel):
    """Base agent schema."""

    name: str
    description: str | None = None


class AgentCreate(AgentBase):
    """Schema for creating an agent."""

    pass


class AgentUpdate(BaseModel):
    """Schema for updating an agent."""

    name: str | None = None
    description: str | None = None


class AgentResponse(AgentBase):
    """Schema for agent response."""

    id: int
    created_at: datetime

    model_config = {"from_attributes": True}


class AgentSchemaBase(BaseModel):
    """Base agent schema schema."""

    version: int
    schema_hash: str
    json_schema: dict


class AgentSchemaResponse(AgentSchemaBase):
    """Schema for agent schema response."""

    id: int
    agent_id: int
    created_at: datetime

    model_config = {"from_attributes": True}
