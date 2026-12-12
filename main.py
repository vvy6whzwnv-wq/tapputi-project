import os
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import httpx

app = FastAPI(title="Cosmetics & Care API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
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

AI_BASE_URL = os.environ.get("AI_BASE_URL", "http://localhost:11434/v1").rstrip("/")
AI_MODEL = os.environ.get("AI_MODEL", "qwen2.5:7b")
AI_API_KEY = os.environ.get("AI_API_KEY", "")


class ConsultRequest(BaseModel):
    query: str = Field(..., min_length=1, description="سؤال المستخدم أو وصف الحالة/المنتج")
    category_key: Optional[str] = Field(default=None, description="مفتاح الفئة مثل skin-acne")
    ingredients: Optional[str] = Field(default=None, description="قائمة المكونات إن وجدت")
    language: str = Field(default="ar", pattern="^(ar|en)$")


@app.get("/")
def read_root():
    return FileResponse("index.html")


@app.get("/api/categories")
def get_categories():
    return {"categories": CATEGORIES}


@app.post("/api/consult")
async def consult_ai(req: ConsultRequest):
    cat_info = CATEGORY_MAP.get(req.category_key) if req.category_key else None

    system_prompt = (
        "أنت مساعد علمي منظم لمجال العناية بالبشرة والشعر وتصنيف المنتجات. "
        "قدّم إجابة واضحة ومختصرة ومنطقية، واذكر المكونات المفيدة أو التحذيرات المحتملة "
        "مع تنويه بسيط عند الحاجة لاستشارة مختص دون ادعاء تشخيص طبي نهائي."
        if req.language == "ar"
        else (
            "You are a structured assistant for skincare/haircare guidance and product categorization. "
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
    user_prompt = "\n".join(user_parts)

    headers = {"Content-Type": "application/json"}
    if AI_API_KEY:
        headers["Authorization"] = f"Bearer {AI_API_KEY}"

    payload = {
        "model": AI_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.4,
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
            reply = data["choices"][0]["message"]["content"]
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

    return {
        "category": cat_info,
        "model": AI_MODEL,
        "reply": reply,
    }


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 10000))
    uvicorn.run("main:app", host="0.0.0.0", port=port)
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://vvy6whzwnv-wq.github.io",
        # أو مؤقتاً أثناء الاختبار: "*"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
