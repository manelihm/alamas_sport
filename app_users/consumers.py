import json

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.utils import timezone

from app_users.models import ProductRequest, ProductRequestMessage

from app_users.api.serializers import ProductRequestMessageSerializer
@database_sync_to_async
def get_conversation_access(user, conversation_id):
    if not user or not user.is_authenticated:
        return None

    if not user.is_active or user.status != "active":
        return None

    if user.is_superuser:
        return "super_admin"

    if user.is_staff and user.role == "super_admin":
        return "super_admin"

    if user.is_staff and user.role == "admin":
        return "admin"

    if user.role == "user":
        exists = ProductRequest.objects.filter(
            pk=conversation_id,
            user=user,
        ).exists()

        return "customer" if exists else None

    return None
@database_sync_to_async
def mark_messages_as_read(conversation_id, sender_role):
    if sender_role == "customer":
        unread_roles = ["admin", "super_admin"]
    else:
        unread_roles = ["customer"]

    updated_count, _ = ProductRequestMessage.objects.filter(
        conversation_id=conversation_id,
        sender_role__in=unread_roles,
        is_read=False,
    ).update(
        is_read=True,
        read_at=timezone.now(),
    )

    return updated_count


@database_sync_to_async
def create_chat_message(conversation_id, user, sender_role, content):
    return ProductRequestMessage.objects.create(
        conversation_id=conversation_id,
        sender=user,
        sender_role=sender_role,
        content=content,
        is_read=False,
    )

@database_sync_to_async
def serialize_chat_message(message_id):
    message = (
        ProductRequestMessage.objects
        .select_related("sender")
        .prefetch_related("attachments")
        .get(pk=message_id)
    )

    return ProductRequestMessageSerializer(message).data
class ProductRequestChatConsumer(AsyncJsonWebsocketConsumer):

    async def connect(self):
        self.conversation_id = self.scope["url_route"]["kwargs"][
            "conversation_id"
        ]

        self.user = self.scope.get("user")

        self.sender_role = await get_conversation_access(
            self.user,
            self.conversation_id,
        )

        if not self.sender_role:
            await self.close(code=4403)
            return

        self.group_name = f"product_request_{self.conversation_id}"

        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name,
        )

        updated_count = await mark_messages_as_read(
            self.conversation_id,
            self.sender_role,
        )

        await self.accept()

        if updated_count:
            await self.channel_layer.group_send(
            self.group_name,
                {
                    "type": "chat.read",
                    "reader_role": self.sender_role,
                },
            )
    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(
                self.group_name,
                self.channel_name,
            )

    async def receive_json(self, content, **kwargs):
        if content.get("type") != "send_message":
            return

        message_text = content.get("content", "")

        if not isinstance(message_text, str):
            return

        message_text = message_text.strip()

        if not message_text or len(message_text) > 10000:
            return

        message = await create_chat_message(
            self.conversation_id,
            self.user,
            self.sender_role,
            message_text,
        )

        message_data = await serialize_chat_message(message.id)

        await self.channel_layer.group_send(
            self.group_name,
            {
                "type": "chat.message",
                "message": message_data,
            },
        )

    async def chat_message(self, event):
        await self.send_json({
            "type": "new_message",
            "message": event["message"],
        })
    async def chat_read(self, event):
        await self.send_json({
            "type": "messages_read",
            "reader_role": event["reader_role"],
        })