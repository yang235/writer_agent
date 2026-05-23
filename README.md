# Writer Agent

基于大语言模型的小说扩写工具。读取大纲文件，结合角色设定和自定义模板，逐章调用 AI 生成扩写内容。

支持本地 Ollama 模型和多种云端 API（DeepSeek、智谱、硅基流动等）。

## 项目结构

```
├── run.py              # 命令行入口
├── writer_agent.py     # 核心逻辑：角色加载、模板管理、大纲解析、扩写执行
├── ollama_client.py    # 模型客户端：Ollama / OpenAI 兼容 API
├── role.json           # 角色属性配置
├── templates.json      # 扩写模板
├── 大纲.txt            # 章节大纲
└── work.ipynb          # Jupyter 交互式笔记本
```

## 安装

```bash
pip install requests
```

## 快速开始

### 1. 准备文件

**大纲.txt** — 每行一章，支持中文/阿拉伯数字编号：

```
第一章：主角出门遇见劫匪，救下了学姐
第二章：主角在家休息，回忆昨天的经历
```

**role.json** — 角色属性：

```json
{
  "角色属性": {
    "汪霸天": {
      "性格": "勇敢、正义",
      "背景": "普通大学生"
    }
  }
}
```

**templates.json** — 扩写模板，支持 `{role_desc}`、`{context}` 等占位符：

```json
{
  "扩写": {
    "desc": "根据大纲扩写完整章节",
    "prompt": [
      "你是一个小说写手，根据以下角色设定和大纲扩写故事。",
      "角色设定：{role_desc}",
      "大纲：{context}",
      "请扩写为完整的小说章节，不少于2000字。"
    ]
  }
}
```
**work** — 运行项目内容：
**client** —配置api模板：

```json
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

```

### 2. 运行

```bash
# 使用本地 Ollama（默认）
python run.py 大纲.txt

# 使用 DeepSeek API
python run.py 大纲.txt -p deepseek --api-key sk-xxx

# 使用智谱 GLM
python run.py 大纲.txt -p zhipu --api-key xxx

# 指定章节范围
python run.py 大纲.txt -p deepseek --api-key sk-xxx --start 2 --end 5

# 列出可用模板
python run.py --list
```

## 命令行参数

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `outline` | 大纲文件路径 | `大纲.txt` |
| `-r, --role` | 角色文件路径 | `role.json` |
| `-p, --provider` | 模型提供商：`ollama`、`deepseek`、`zhipu`、`siliconflow`、`api` | `ollama` |
| `-m, --model` | 模型名 | 各提供商默认值 |
| `--api-key` | API Key（也可通过 `MODEL_API_KEY` 环境变量设置） | - |
| `--base-url` | 自定义 API 地址 | - |
| `-t, --template` | 模板名 | `扩写` |
| `--start` | 起始章号 | 全部 |
| `--end` | 结束章号 | 全部 |
| `--list` | 列出可用模板后退出 | - |

## Python API 使用

```python
from ollama_client import create_client
from writer_agent import RunTxt

# 创建客户端
client = create_client(provider="deepseek", api_key="sk-xxx")

# 初始化
runner = RunTxt(role_file="role.json", client=client)
runner.load_templates("templates.json")

# 逐章扩写
runner.run("大纲.txt", template="扩写")

# 单章扩写
text = runner.expand_single("主角在集市上发现了一枚古钱币", template="扩写")
```

## 模板占位符

| 占位符 | 说明 |
|--------|------|
| `{role_desc}` | 所有角色属性的文本描述 |
| `{context}` | 当前章节的剧情概要 |
| `{role.角色名.属性名}` | 指定角色的特定属性，如 `{role.汪霸天.性格}` |
