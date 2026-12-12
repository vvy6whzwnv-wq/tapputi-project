import os
from collections import defaultdict
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
import httpx

app = FastAPI(title="CosmoTips API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://vvy6whzwnv-wq.github.io",
        "*",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

CATEGORIES = [
    {
        "key": "skin-acne",
        "name_ar": "حب الشباب والبثور",
        "name_en": "Acne & Blemishes",
        "desc_ar": "تنظيم إفراز الدهون وتقليل التهابات البشرة",
        "desc_en": "Regulate sebum production and reduce skin inflammation",
    },
    {
        "key": "skin-pigmentation",
        "name_ar": "التصبغات وآثار الحبوب",
        "name_en": "Pigmentation & Dark Spots",
        "desc_ar": "توحيد لون البشرة وإزالة التصبغات بالمكونات الفعالة",
        "desc_en": "Even out skin tone and eliminate dark spots with actives",
    },
    {
        "key": "skin-barrier",
        "name_ar": "تضرر حاجز البشرة",
        "name_en": "Skin Barrier Repair",
        "desc_ar": "إصلاح وترطيب وحماية طبقات الجلد الحيوية",
        "desc_en": "Repair, moisturize and protect vital skin layers",
    },
    {
        "key": "hair-loss",
        "name_ar": "تساقط الشعر وفروة الرأس",
        "name_en": "Hair Loss & Scalp",
        "desc_ar": "تحفيز بصيلات الشعر وعلاج مشاكل فروة الرأس",
        "desc_en": "Stimulate hair follicles and treat scalp issues",
    },
]

CATEGORY_MAP = {c["key"]: c for c in CATEGORIES}
CHAT_HISTORY: dict[str, list[dict[str, str]]] = defaultdict(list)

AI_BASE_URL = os.environ.get("AI_BASE_URL", "https://router.huggingface.co/v1").rstrip("/")
AI_MODEL = os.environ.get("AI_MODEL", "Qwen/Qwen2.5-7B-Instruct")
AI_API_KEY = os.environ.get("AI_API_KEY") or os.environ.get("HF_TOKEN", "")


class ConsultRequest(BaseModel):
    query: str = Field(..., min_length=1, description="سؤال المستخدم أو وصف الحالة/المنتج")
    category_key: Optional[str] = Field(default=None, description="مفتاح الفئة مثل skin-acne")
    ingredients: Optional[str] = Field(default=None, description="قائمة المكونات إن وجدت")
    language: str = Field(default="ar", pattern="^(ar|en)$")


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    session_id: str = "default"
    lang: str = Field(default="ar", pattern="^(ar|en)$")
    product_context: Optional[str] = None


async def call_ai_model(messages: list[dict[str, str]]) -> str:
    if not AI_API_KEY:
        return "لم يتم ضبط AI_API_KEY أو HF_TOKEN في إعدادات Render بعد."

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {AI_API_KEY}",
    }
    payload = {
        "model": AI_MODEL,
        "messages": messages,
        "temperature": 0.4,
        "max_tokens": 550,
    }

    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                f"{AI_BASE_URL}/chat/completions",
                headers=headers,
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"تعذر الاتصال بنموذج الذكاء الاصطناعي ({AI_MODEL}): {exc}",
        )
    except (KeyError, IndexError) as exc:
        raise HTTPException(
            status_code=500,
            detail=f"استجابة غير متوقعة من النموذج: {exc}",
        )


@app.get("/")
def read_root():
    return FileResponse("index.html")


@app.get("/api/categories")
def get_categories():
    return {"categories": CATEGORIES}


@app.post("/api/chat")
async def chat_endpoint(req: ChatRequest):
    system_prompt = (
        "أنت Cosmo، المساعد الصيدلاني والجلدي الذكي لمنصة CosmoTips. "
        "أجب بلغة المستخدم بوضوح ودقة، واربط إجابتك بمنتجات العناية بالبشرة والشعر عند توفر سياق، "
        "مع تنويه مختصر بأن المعلومات تثقيفية وليست تشخيصاً طبياً."
        if req.lang == "ar"
        else (
            "You are Cosmo, the smart skincare and pharmacy assistant for CosmoTips. "
            "Reply clearly and concisely, connect to product context when provided, "
            "and add a brief note that this is educational guidance rather than medical diagnosis."
        )
    )

    user_content = (
        f"[سياق المنتج: {req.product_context}]\n{req.message.strip()}"
        if req.product_context
        else req.message.strip()
    )

    history = CHAT_HISTORY[req.session_id][-6:]
    messages = [
        {"role": "system", "content": system_prompt},
        *history,
        {"role": "user", "content": user_content},
    ]

    reply = await call_ai_model(messages)

    CHAT_HISTORY[req.session_id].append({"role": "user", "content": user_content})
    CHAT_HISTORY[req.session_id].append({"role": "assistant", "content": reply})
    CHAT_HISTORY[req.session_id] = CHAT_HISTORY[req.session_id][-8:]

    return {"reply": reply, "model": AI_MODEL}


@app.post("/api/consult")
async def consult_ai(req: ConsultRequest):
    cat_info = CATEGORY_MAP.get(req.category_key) if req.category_key else None

    system_prompt = (
        "أنت Cosmo، مساعد علمي منظم لمنصة CosmoTips للعناية بالبشرة والشعر وتصنيف المنتجات. "
        "قدّم إجابة واضحة ومختصرة ومنطقية، واذكر المكونات المفيدة أو التحذيرات المحتملة "
        "مع تنويه بسيط عند الحاجة لاستشارة مختص دون ادعاء تشخيص طبي نهائي."
        if req.language == "ar"
        else (
            "You are Cosmo, a structured assistant for CosmoTips skincare/haircare guidance and product categorization. "
            "Provide clear, concise, practical points, mention relevant ingredients or irritation notes, "
            "and avoid definitive medical diagnosis."
        )
    )

    user_parts = []
    if cat_info:
        user_parts.append(
            f"Category: {cat_info['name_ar']} ({cat_info['name_en']}) - {cat_info['desc_ar']}"
        )
    if req.ingredients:
        user_parts.append(f"Ingredients: {req.ingredients}")
    user_parts.append(f"User Query: {req.query}")

    reply = await call_ai_model(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": "\n".join(user_parts)},
        ]
    )

    return {
        "category": cat_info,
        "model": AI_MODEL,
        "reply": reply,
    }


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 10000))
    uvicorn.run("main:app", host="0.0.0.0", port=port)
