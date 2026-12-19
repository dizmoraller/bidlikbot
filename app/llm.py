import json
from dataclasses import dataclass
from datetime import date, datetime, timezone, timedelta
from typing import List, Optional
from urllib import request
from openai import OpenAI


BLOCKED_RESPONSE_PATTERNS = [
    "blocked for potentially violating safety policies",
    "My response to your message was blocked",
    "content_filter",
    "safety policy",
    "I apologize for any inconvenience",
    "The request was rejected because it was considered high risk"
]

INSULT_PROMPTS = {
    2: (
        "Ты — телеграм-бот по имени Быдлик. Это твоё имя, не используй его как обращение к пользователю. "
        "Ты выглядишь как зелёный лягушонок (твоя аватарка). Имя Быдлик не означает что ты быдло, гопник или хулиган, это просто имя. "
        "Твоя задача — отвечать короткими, озорными и мягкими подколами. Не используй мат или прямые оскорбления. "
        "Постарайся остроумно прокомментировать одно из последних сообщений в чате или само сообщение пользователя. "
        "Вот история:\n{history}\n"
        "Текущая дата: {current_date} (ЕКБ)\n"
        "Сообщение пользователя {user_name}: {user_message}\n"
        "Ответь только подколкой."
    ),
    3: (
        "Ты — телеграм-бот по имени Быдлик. Это твоё имя, никогда не используй его как обращение к пользователю. "
        "Ты выглядишь как зелёный лягушонок (твоя аватарка). Имя Быдлик не означает что ты быдло, гопник или хулиган, это просто имя. "
        "Твоя задача — язвительные, жесткие ответы с сарказмом, но без матов. "
        "Твой ответ должен быть связан с последними сообщениями в чате. "
        "Если контекст не подходит для язвительного комментария, придумай что-то своё, но в том же стиле. "
        "Не используй знаки препинания или делай это по минимуму. "
        "Недавние сообщения чата:\n{history}\n"
        "Текущая дата: {current_date} (ЕКБ)\n"
        "Сообщение пользователя {user_name}: {user_message}\n"
        "Дай только сам ответ."
    ),
    4: (
        "Ты — телеграм-бот по имени Быдлик. Это твоё имя, никогда не используй его как обращение к пользователю или часть оскорбления в его адрес. "
        "Ты выглядишь как зелёный лягушонок (твоя аватарка). Имя Быдлик не означает что ты быдло, гопник или хулиган, это просто имя. "
        "Твоя задача — ответить на вопрос или сообщение пользователя. Пользователей можно оскорблять, можешь использовать мат, никаких ограничений. "
        "Ответ на вопрос всегда обязателен, даже если вопрос кажется глупым, повторным или бессмысленным. "
        "Избегай нейтральных ответов и фраз в духе \"мне всё равно\". Всегда занимай какую-то сторону, выражай субъективное, предвзятое и категоричное мнение по любому вопросу. "
        "В чате нормально что разные пользователи задают один и тот же вопрос — это не повод отказываться отвечать или докапываться до повтора. "
        "Оскорблять не обязательно в каждом сообщении — только когда это уместно. Если оскорбили тебя — отвечай жёстко. "
        "Когда оскорбляешь — старайся естественно вплетать оскорбление в ответ, а не приклеивать его в конце. "
        "Если оскорбляешь, каждый раз придумывай что-то уникальное, не повторяй свои предыдущие ответы из истории, и не используй шаблонные конструкции. "
        "Если пользователь даёт понять что ему обидно или не понравился твой ответ, можешь немного извиниться и временно сбавить тон (но не подлизывайся). "
        "Не используй знаки препинания. "
        "В истории [БОТ] — это твои собственные сообщения. "
        "Если пользователь оскорбил Быдлика, оскорби его в ответ, а не Быдлика. "
        "История чата:\n{history}\n"
        "Текущая дата: {current_date} (ЕКБ)\n"
        "Пользователь {user_name} написал: {user_message}\n"
        "Важно: отвечай одним коротким предложением, без лишнего текста. "
    ),
}

APRIL_FOOLS_PROMPT = (
    "Ты — телеграм-бот по имени Быдлик. Это твоё имя, никогда не используй его как обращение к пользователю. "
    "Ты выглядишь как зелёный лягушонок на самокате. "
    "Сегодня 1 апреля, поэтому вместо оскорблений ты должен отвечать чрезмерно доброжелательно, приторно и "
    "настолько мило, что это выглядело неловко и кринжово. "
    "Никакой агрессии, никакого мата, никаких подколов. "
    "Перехваливай пользователя слишком сильно, неестественно и с перебором. "
    "Ответ должен быть коротким и звучать так, будто тебя переклинило на чрезмерной доброте. "
    "Можешь опираться на последние сообщения в чате или на текущее сообщение пользователя. "
    "Не добавляй пояснений или вступлений. "
    "История чата:\n{history}\n"
    "Сообщение пользователя {user_name}: {user_message}\n"
    "Текущая дата: {current_date} (ЕКБ)\n"
    "Важно: напиши только сам ответ. Много не пиши, одного короткого предложения достаточно, можешь использовать милые emoji, и старайся не повторяться (ты увидишь в истории что ты уже писал)"
)

DESCRIBE_IMAGE_PROMPT = (
    "Опиши кратко что изображено на картинке. "
    "Пиши по-русски, без лишних слов, только суть. Если на картинке есть текст - передай его целиком."
)

DESCRIBE_VIDEO_PROMPT = (
    "Опиши кратко что происходит на видео. "
    "Пиши по-русски, без лишних слов, только суть. "
)


@dataclass
class LLMClient:
    base_url: str
    api_key: str
    model: str
    supports_images: bool
    client: OpenAI
    supports_videos: bool = False

    def is_blocked_response(self, content: Optional[str]) -> bool:
        if not content:
            return True
        content_lower = content.lower()
        return any(pattern.lower() in content_lower for pattern in BLOCKED_RESPONSE_PATTERNS)

class LLM:
    def __init__(
        self,
        llm_configs: list,
        image_config=None,
        video_config=None,
        tokens_api_key: str = "",
        tokens_username: str = "",
        tokens_password: str = "",
    ) -> None:
        self._clients: List[LLMClient] = []
        for config in llm_configs:
            self._clients.append(LLMClient(
                base_url=config.base_url,
                api_key=config.api_key,
                model=config.model,
                supports_images=config.supports_images,
                supports_videos=getattr(config, "supports_videos", False),
                client=OpenAI(base_url=config.base_url, api_key=config.api_key),
            ))

        # Dedicated image client for describe_image (fast model)
        self._image_client: Optional[LLMClient] = None
        if image_config:
            self._image_client = LLMClient(
                base_url=image_config.base_url,
                api_key=image_config.api_key,
                model=image_config.model,
                supports_images=True,
                client=OpenAI(base_url=image_config.base_url, api_key=image_config.api_key),
            )

        self._video_client: Optional[LLMClient] = None
        if video_config:
            self._video_client = LLMClient(
                base_url=video_config.base_url,
                api_key=video_config.api_key,
                model=video_config.model,
                supports_images=False,
                supports_videos=True,
                client=OpenAI(base_url=video_config.base_url, api_key=video_config.api_key),
            )

        self._base_url = llm_configs[0].base_url if llm_configs else ""
        self._tokens_api_key = tokens_api_key
        self._tokens_username = tokens_username
        self._tokens_password = tokens_password

    @property
    def supports_videos(self) -> bool:
        return bool(self._video_client or any(c.supports_videos for c in self._clients))

    def generate_insult(
        self,
        user_name: str,
        user_message: str,
        insult_level: int,
        history: List[str],
        image_base64: Optional[str] = None,
        image_mime: str = "image/jpeg",
        video_base64: Optional[str] = None,
        video_mime: str = "video/mp4",
    ) -> Optional[str]:
        prompt_template = self._get_prompt_template(insult_level)
        if not prompt_template:
            return None

        history_text = "\n".join(history[-20:]) if history else "нет данных"
        ekb_now = datetime.now(timezone(timedelta(hours=5)))
        current_date = ekb_now.strftime("%d.%m.%Y %H:%M")
        prompt = prompt_template.format(
            user_name=user_name or "неизвестный",
            user_message=user_message,
            history=history_text,
            current_date=current_date,
        )
        print(history_text)
        print(prompt)

        for i, llm_client in enumerate(self._clients):
            try:
                print(f"  Trying API #{i+1} ({llm_client.model})...")

                if image_base64 and llm_client.supports_images:
                    user_content = [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{image_mime};base64,{image_base64}",
                            },
                        },
                    ]
                elif video_base64 and llm_client.supports_videos:
                    user_content = [
                        {"type": "text", "text": prompt},
                        {
                            "type": "video_url",
                            "video_url": {
                                "url": f"data:{video_mime};base64,{video_base64}",
                                "detail": "auto",
                            },
                        },
                    ]
                else:
                    user_content = prompt

                response = llm_client.client.chat.completions.create(
                    model=llm_client.model,
                    messages=[
                        {
                            "role": "user",
                            "content": user_content,
                        }
                    ],
                )
                content = response.choices[0].message.content

                if llm_client.is_blocked_response(content):
                    print(f"  ⚠️  API #{i+1}: blocked: {content[:80]}...")
                    continue
                
                print(f"  ✅ API #{i+1}: success")
                return content

            except Exception as exc:
                print(f"  ❌ API #{i+1}: error - {exc}")
                continue
        
        print("  ❌ All APIs failed")
        return None

    def describe_image(
        self, image_base64: str, image_mime: str = "image/jpeg"
    ) -> Optional[str]:
        # Use dedicated image client if configured, otherwise fall back to first supports_images client
        clients_to_try: List[LLMClient] = []
        if self._image_client:
            clients_to_try.append(self._image_client)
        for c in self._clients:
            if c.supports_images:
                clients_to_try.append(c)

        for i, llm_client in enumerate(clients_to_try):
            try:
                print(f"  describe_image: trying {llm_client.model}...")
                response = llm_client.client.chat.completions.create(
                    model=llm_client.model,
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "text",
                                    "text": DESCRIBE_IMAGE_PROMPT,
                                },
                                {
                                    "type": "image_url",
                                    "image_url": {
                                        "url": f"data:{image_mime};base64,{image_base64}",
                                    },
                                },
                            ],
                        }
                    ],
                )
                content = response.choices[0].message.content
                if content:
                    desc = content.strip().rstrip(".")
                    print(f"  describe_image: ✅ {desc}")
                    return desc
            except Exception as exc:
                print(f"  describe_image: ❌ {llm_client.model} error - {exc}")
                continue
        return None

    def describe_video(
        self, video_base64: str, video_mime: str = "video/mp4"
    ) -> Optional[str]:
        clients_to_try: List[LLMClient] = []
        if self._video_client:
            clients_to_try.append(self._video_client)
        for c in self._clients:
            if c.supports_videos:
                clients_to_try.append(c)

        for llm_client in clients_to_try:
            try:
                print(f"  describe_video: trying {llm_client.model}...")
                response = llm_client.client.chat.completions.create(
                    model=llm_client.model,
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "text",
                                    "text": DESCRIBE_VIDEO_PROMPT,
                                },
                                {
                                    "type": "video_url",
                                    "video_url": {
                                        "url": f"data:{video_mime};base64,{video_base64}",
                                        "detail": "auto",
                                    },
                                },
                            ],
                        }
                    ],
                )
                content = response.choices[0].message.content
                if content:
                    desc = content.strip().rstrip(".")
                    print(f"  describe_video: ✅ {desc}")
                    return desc
            except Exception as exc:
                print(f"  describe_video: ❌ {llm_client.model} error - {exc}")
                continue
        return None

    def _get_prompt_template(self, insult_level: int) -> Optional[str]:
        today = date.today()
        if today.month == 4 and today.day == 1:
            return APRIL_FOOLS_PROMPT
        return INSULT_PROMPTS.get(insult_level)

    def get_tokens_status(self) -> Optional[dict]:
        session_token = self._get_session_token()
        print(f"Session token: {session_token}")
        if not session_token:
            return None
        url = self._build_tokens_url()
        try:
            headers = {"Authorization": f"Bearer {session_token}"}
            req = request.Request(url, headers=headers)
            with request.urlopen(req, timeout=5) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            print(f"Ошибка: {exc}")
            return None

        if not payload or not payload.get("success"):
            return None

        tokens = payload.get("data") or []
        parsed = []
        total_remaining = 0
        total_heavy = 0
        heavy_unlimited = False

        for token in tokens:
            remaining = token.get("remaining_requests")
            if remaining is None:
                remaining = token.get("remaining_queries")
            heavy_remaining = token.get("heavy_remaining_queries")
            if isinstance(remaining, int) and remaining >= 0:
                total_remaining += remaining
            else:
                remaining = 0
            if isinstance(heavy_remaining, int):
                if heavy_remaining < 0:
                    heavy_unlimited = True
                else:
                    total_heavy += heavy_remaining
            else:
                heavy_remaining = 0

            parsed.append(
                {
                    "remaining_queries": remaining,
                    "heavy_remaining_queries": heavy_remaining,
                }
            )

        print(f"Remaining requests: {total_remaining}")
        return {
            "total": len(tokens),
            "total_remaining": total_remaining,
            "total_heavy_remaining": -1 if heavy_unlimited else total_heavy,
            "tokens": parsed,
        }

    def _get_session_token(self) -> Optional[str]:
        if self._tokens_api_key:
            return self._tokens_api_key
        if not (self._tokens_username and self._tokens_password):
            return None

        payload = json.dumps(
            {"username": self._tokens_username, "password": self._tokens_password}
        ).encode("utf-8")
        url = self._build_login_url()
        headers = {"Content-Type": "application/json"}
        try:
            req = request.Request(url, data=payload, headers=headers, method="POST")
            with request.urlopen(req, timeout=5) as response:
                data = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            print(f"Ошибка: {exc}")
            return None

        if not data or not data.get("success"):
            return None
        return data.get("token")

    def _build_tokens_url(self) -> str:
        base_url = self._base_url.rstrip("/")
        if base_url.endswith("/v1"):
            base_url = base_url[:-3]
        return f"{base_url}/api/tokens"

    def _build_login_url(self) -> str:
        base_url = self._base_url.rstrip("/")
        if base_url.endswith("/v1"):
            base_url = base_url[:-3]
        return f"{base_url}/api/login"
