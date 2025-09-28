from typing import List, Literal, Optional
from pydantic import BaseModel, Field, HttpUrl


class ConfigCreate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=128)
    api_url: HttpUrl
    api_key: str = Field(min_length=1)


class Config(BaseModel):
    id: str
    name: Optional[str] = None
    api_url: str
    api_key: str
    created_at: int
    slug: str
    model_id: str
    proxy_api_key: str


# OpenAI-compatible schemas (subset)

class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant", "tool"]
    content: str


class ChatCompletionRequest(BaseModel):
    model: str
    messages: List[ChatMessage]
    user: Optional[str] = None
    stream: Optional[bool] = False


class ChoiceMessage(BaseModel):
    role: Literal["assistant"]
    content: str


class Choice(BaseModel):
    index: int
    message: ChoiceMessage
    finish_reason: str = "stop"


class Usage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class ChatCompletionResponse(BaseModel):
    id: str
    object: str = "chat.completion"
    created: int
    model: str
    choices: List[Choice]
    usage: Usage
