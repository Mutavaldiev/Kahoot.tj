### 3. `games/consumers.py`
import json
from channels.generic.websocket import AsyncWebsocketConsumer


class GameConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.pin = self.scope["url_route"]["kwargs"]["pin"]
        self.group_name = f"game_{self.pin}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data):
        data = json.loads(text_data or "{}")
        if data.get("type") == "sticker":
            await self.channel_layer.group_send(
                self.group_name,
                {
                    "type": "game_sticker",
                    "emoji": str(data.get("emoji", "🔥"))[:16],
                    "sender": str(data.get("sender", "Player"))[:50],
                    "phase": str(data.get("phase", "playing"))[:10],
                    "question_index": int(data.get("question_index", 0) or 0),
                },
            )

    async def game_sticker(self, event):
        await self.send(
            text_data=json.dumps(
                {
                    "type": "sticker",
                    "emoji": event["emoji"],
                    "sender": event["sender"],
                    "phase": event["phase"],
                    "question_index": event["question_index"],
                }
            )
        )