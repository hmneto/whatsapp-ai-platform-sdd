from datetime import datetime
from pydantic import BaseModel, Field


class DemoUserResponse(BaseModel):
    id: str
    display_name: str


class DemoUserList(BaseModel):
    items: list[DemoUserResponse]


class ConversationResponse(BaseModel):
    id: str
    created_at: datetime
    updated_at: datetime


class ConversationList(BaseModel):
    items: list[ConversationResponse]


class SendMessageRequest(BaseModel):
    content: str = Field(max_length=4000)


class MessageResponse(BaseModel):
    id: str
    conversation_id: str
    sequence_number: int
    role: str
    content: str
    created_at: datetime


class MessageList(BaseModel):
    items: list[MessageResponse]


class SendMessageResponse(BaseModel):
    user_message: MessageResponse
    assistant_message: MessageResponse
