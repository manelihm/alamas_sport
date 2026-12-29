from django.urls import path

from app_users.consumers import ProductRequestChatConsumer


websocket_urlpatterns = [
    path(
        "ws/product-requests/<int:conversation_id>/",
        ProductRequestChatConsumer.as_asgi(),
    ),
]