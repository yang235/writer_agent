import time
from abc import ABC, abstractmethod

import requests


class ModelClient(ABC):
    """模型客户端基类，统一 chat 接口。"""

    def __init__(self, retries=3, retry_delay=2.0):
        self.retries = retries
        self.retry_delay = retry_delay
        self.total_tokens = 0

    @abstractmethod
    def _do_chat(self, prompt: str) -> str:
        """子类实现：单次调用模型，返回文本。"""
        ...

    def chat(self, prompt: str) -> str:
        last_exc = None
        for attempt in range(self.retries):
            try:
                return self._do_chat(prompt)
            except (requests.ConnectionError, requests.Timeout) as e:
                last_exc = e
                if attempt < self.retries - 1:
                    time.sleep(self.retry_delay)
        raise ConnectionError(f"模型调用失败 ({self.retries} 次重试后): {last_exc}")


class OllamaClient(ModelClient):
    """本地 Ollama 模型客户端。"""

    def __init__(self, model="qwen3.5:9b", base_url="http://localhost:11434",
                 retries=3, retry_delay=2.0):
        super().__init__(retries, retry_delay)
        self.base_url = base_url.rstrip("/")
        self.model = model

    def _do_chat(self, prompt: str) -> str:
        url = f"{self.base_url}/api/chat"
        body = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        }
        resp = requests.post(url, json=body, timeout=120)
        if resp.status_code >= 400:
            if resp.status_code < 500:
                resp.raise_for_status()
            else:
                raise requests.ConnectionError(f"HTTP {resp.status_code}")
        data = resp.json()
        self.total_tokens += data.get("eval_count", 0)
        self.total_tokens += data.get("prompt_eval_count", 0)
        return data["message"]["content"]


class APIClient(ModelClient):
    """OpenAI 兼容 API 客户端（支持 DeepSeek、智谱、硅基流动等）。"""

    def __init__(self, model, api_key, base_url="https://api.deepseek.com/v1",
                 retries=3, retry_delay=2.0):
        super().__init__(retries, retry_delay)
        self.model = model
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    def _do_chat(self, prompt: str) -> str:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
        }
        resp = requests.post(url, json=body, headers=headers, timeout=120)
        if resp.status_code >= 400:
            if resp.status_code < 500:
                resp.raise_for_status()
            else:
                raise requests.ConnectionError(f"HTTP {resp.status_code}")
        data = resp.json()
        usage = data.get("usage", {})
        self.total_tokens += usage.get("total_tokens", 0)
        return data["choices"][0]["message"]["content"]


# ── 预置 API 提供商配置 ──────────────────────────────────────
PROVIDERS = {
    "deepseek": {
        "base_url": "https://api.deepseek.com/v1",
        "default_model": "deepseek-chat",
        "api_key": "****",
    },
    "zhipu": {
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "default_model": "glm-4-flash",
        "api_key": "****",
    },
    "mimo": {
        "base_url": "https://token-plan-cn.xiaomimimo.com/v1",
        "default_model": "mimo-v2.5-pro",
        "api_key": "****",
    },
}


def create_client(
    provider: str = "ollama",
    model: str | None = None,
    api_key: str | None = None,
    base_url: str | None = None,
) -> ModelClient:
    """工厂函数：根据 provider 创建对应的模型客户端。

    provider:
        "ollama"       → 本地 Ollama
        "deepseek"     → DeepSeek API
        "zhipu"        → 智谱 GLM API
        "siliconflow"  → 硅基流动 API
        "api"          → 自定义 OpenAI 兼容 API（需指定 base_url）
    """
    if provider == "ollama":
        return OllamaClient(
            model=model or "qwen3.5:9b",
            base_url=base_url or "http://localhost:11434",
        )

    if provider in PROVIDERS:
        cfg = PROVIDERS[provider]
        resolved_key = api_key or cfg.get("api_key")
        if not resolved_key:
            raise ValueError(f"使用 {provider} 需要通过 --api-key 或环境变量提供 API Key")
        return APIClient(
            model=model or cfg["default_model"],
            api_key=resolved_key,
            base_url=base_url or cfg["base_url"],
        )

    if provider == "api":
        if not api_key:
            raise ValueError("使用自定义 API 需要提供 --api-key")
        if not base_url:
            raise ValueError("使用自定义 API 需要提供 --base-url")
        return APIClient(
            model=model or "deepseek-chat",
            api_key=api_key,
            base_url=base_url,
        )

    raise ValueError(f"未知 provider: {provider}，可选: ollama, {', '.join(PROVIDERS)}, api")
