"""Kimi 大模型调用封装。

只做一件事：把拼好的 messages 发给 Kimi，拿回解析好的 JSON。
API key 从环境变量 MOONSHOT_API_KEY 读取，绝不出现在代码或日志里。
"""
import os
import re
import json
import time
import httpx
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("MOONSHOT_API_KEY", "")
BASE_URL = "https://api.moonshot.cn/v1"
MODEL = "kimi-k2.6"
TIMEOUT = 40.0


class AiError(Exception):
    """带错误码的 AI 异常，前端按 code 显示对应文案。"""

    def __init__(self, code: str, message: str):
        self.code = code
        self.message = message
        super().__init__(message)


def is_configured() -> bool:
    return bool(API_KEY and API_KEY.strip())


def _parse_json(raw: str) -> dict:
    """模型偶尔会包一层 ```json 代码块，做兜底解析。"""
    text = (raw or "").strip()
    try:
        return json.loads(text)
    except Exception:
        pass
    # 去掉代码块围栏
    fenced = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE).strip()
    try:
        return json.loads(fenced)
    except Exception:
        pass
    # 截取首个 { 到末个 }
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except Exception:
            pass
    raise AiError("parse_failed", "AI 这次没说清楚，再问一次")


def _classify(status: int, body: dict) -> AiError:
    if status == 401 or status == 403:
        return AiError("ai_not_configured", "AI 密钥不对，检查一下 MOONSHOT_API_KEY")
    if status == 429:
        return AiError("rate_limited", "请求太频繁，歇一下再试")
    if status == 402 or "balance" in json.dumps(body, ensure_ascii=False).lower():
        return AiError("quota_exceeded", "AI 额度用完了，去 Kimi 平台充一下")
    msg = body.get("error", {}).get("message", "") if isinstance(body, dict) else ""
    return AiError("upstream_error", (msg or "AI 服务暂时不可用")[:120])


def chat_json(messages: list, max_tokens: int = 1500) -> dict:
    """调用 Kimi 并返回解析后的 JSON 对象。

    messages 形如 [{"role":"system","content":"..."}, {"role":"user","content":"..."}]
    选用 k2.6 并关闭思考过程：实测比 K3 高速版稳定（后者频繁引擎过载 429），
    关闭思考后响应约 2 秒，token 消耗只有开思考时的三分之一。
    temperature / top_p 走接口默认值，绝不显式传入。
    response_format 开启 JSON Mode。
    """
    if not is_configured():
        raise AiError("ai_not_configured", "还没开通 AI 功能，在后端配一下 MOONSHOT_API_KEY 就好")

    payload = {
        "model": MODEL,
        "messages": messages,
        "thinking": {"type": "disabled"},
        "response_format": {"type": "json_object"},
        "max_tokens": max_tokens,
    }
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    last_error = None
    for attempt in range(2):  # 最多重试一次
        try:
            with httpx.Client(timeout=TIMEOUT) as client:
                resp = client.post(f"{BASE_URL}/chat/completions", json=payload, headers=headers)
            if resp.status_code != 200:
                try:
                    body = resp.json()
                except Exception:
                    body = {}
                err = _classify(resp.status_code, body)
                # 限流和 5xx 才重试
                if err.code in ("rate_limited", "upstream_error") and attempt == 0:
                    last_error = err
                    time.sleep(1)
                    continue
                raise err
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            return _parse_json(content)
        except AiError:
            raise
        except httpx.TimeoutException:
            last_error = AiError("timeout", "AI 想太久没能回复，稍后再试")
            if attempt == 0:
                time.sleep(1)
                continue
            raise last_error
        except httpx.RequestError:
            last_error = AiError("timeout", "网络开小差了，点重试")
            if attempt == 0:
                time.sleep(1)
                continue
            raise last_error
        except (KeyError, IndexError, TypeError):
            raise AiError("parse_failed", "AI 这次没说清楚，再问一次")

    raise last_error or AiError("upstream_error", "AI 服务暂时不可用")
