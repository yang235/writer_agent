import json
import re
from client import ModelClient


class _SafeDict(dict):
    """format_map 兼容：缺 key 时返回占位符原文而非报错。"""
    def __missing__(self, key):
        return f"{{{key}}}"


class WriterAgent:
    """解析角色设定，使用自定义模板 + Ollama 模型进行扩写/续写。"""

    def __init__(self, role_file: str, client: ModelClient):
        self.roles = self._load_roles(role_file)
        self.client = client
        self.templates: dict[str, str] = {}
        self._template_descs: dict[str, str] = {}

    # ── 角色加载 ──────────────────────────────────────────────
    def _load_roles(self, path: str) -> dict:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        # 支持顶层 key 为 "角色属性" 或直接是角色名
        if "角色属性" in raw:
            return raw["角色属性"]
        # 直接返回，外面可能就是用角色名做 key 的扁平结构
        return raw

    # ── 模板管理 ──────────────────────────────────────────────
    def register_template(self, name: str, template: str, desc: str = ""):
        self.templates[name] = template
        self._template_descs[name] = desc

    def load_templates(self, path: str):
        """从 JSON 文件批量加载模板。

        格式：
            {"模板名": {"desc": "说明", "prompt": "字符串 或 [行数组]"}}
        兼容旧格式：
            {"模板名": "字符串"}
        """
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        for name, value in raw.items():
            if isinstance(value, dict):
                prompt = value["prompt"]
                if isinstance(prompt, list):
                    prompt = "\n".join(prompt)
                self.templates[name] = prompt
                self._template_descs[name] = value.get("desc", "")
            else:
                self.templates[name] = value

    def describe_templates(self) -> dict[str, str]:
        """返回 {模板名: 说明}。"""
        return dict(self._template_descs)

    def list_templates(self) -> list[str]:
        return list(self.templates.keys())

    # ── 核心方法 ──────────────────────────────────────────────
    def _build_role_desc(self) -> str:
        """把所有角色信息格式化为文本描述。"""
        lines = []
        for name, attrs in self.roles.items():
            parts = [f"{name}："]
            for key, val in attrs.items():
                parts.append(f"  {key}：{val}")
            lines.append("\n".join(parts))
        return "\n\n".join(lines)

    def _resolve_placeholders(self, template: str, **kwargs) -> str:
        """解析模板中的 {role.角色名.属性名} 占位符。"""
        def _replacer(match):
            key_path = match.group(1)
            parts = key_path.split(".", 1)  # 只切一次: role_name.attr
            if len(parts) == 2:
                role_name, attr = parts
                role = self.roles.get(role_name, {})
                return str(role.get(attr, match.group(0)))
            return match.group(0)

        result = re.sub(r"\{role\.([^}]+)\}", _replacer, template)
        return result

    def build_prompt(self, template_name: str, context: str, **kwargs) -> str:
        """用指定模板构建完整 prompt。

        参数:
            template_name: 模板名（内置或自定义）
            context: 当前剧情/上下文
            kwargs: 额外占位符，如 character="汪霸天"
        """
        template = self.templates[template_name]
        role_desc = self._build_role_desc()

        # 先解析 {role.xxx} 占位符
        prompt = self._resolve_placeholders(template)

        # 再填入通用占位符
        defaults = {"role_desc": role_desc, "context": context}
        defaults.update(kwargs)

        # 安全格式化：忽略未提供的占位符，保留原样
        prompt = prompt.format_map(_SafeDict(defaults))
        return prompt

    def continue_writing(
        self, template_name: str, context: str, **kwargs
    ) -> str:
        """根据模板和上下文调用 Ollama 生成续写内容。"""
        prompt = self.build_prompt(template_name, context, **kwargs)
        return self.client.chat(prompt)


class RunTxt:
    """读取大纲，根据角色属性逐章扩写，输出 第X章.txt。"""

    def __init__(
        self,
        role_file: str = "role.json",
        client: ModelClient | None = None,
        **client_kwargs,
    ):
        self.client = client or create_client(**client_kwargs)
        self.agent = WriterAgent(role_file, self.client)

    # ── 大纲解析 ──────────────────────────────────────────────
    def parse_outline(self, outline_file: str) -> list[tuple[int, str]]:
        """解析大纲文件，返回 [(章号, 剧情概要), ...]。

        支持格式：
            第一章：xxx
            第1章：xxx
            1. xxx
        """
        chapters = []
        with open(outline_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                match = re.match(
                    r"第\s*([\d一二三四五六七八九十百千]+)\s*章[：:]\s*(.+)", line
                )
                if match:
                    num_str = match.group(1)
                    synopsis = match.group(2)
                    num = self._parse_chapter_num(num_str)
                    chapters.append((num, synopsis))
                    continue
                match = re.match(r"(\d+)[\.\、]\s*(.+)", line)
                if match:
                    num = int(match.group(1))
                    synopsis = match.group(2)
                    chapters.append((num, synopsis))
        return chapters

    def _parse_chapter_num(self, s: str) -> int:
        """中文数字 → int，已是阿拉伯数字则直接转换。"""
        if s.isdigit():
            return int(s)
        map_cn = {
            "一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
            "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
            "百": 100, "千": 1000,
        }
        if s in map_cn:
            return map_cn[s]
        # "十一" → 11, "二十" → 20 等
        if s.startswith("十"):
            return 10 + map_cn.get(s[1], 0)
        if "十" in s:
            a, b = s.split("十", 1)
            return map_cn.get(a, 0) * 10 + map_cn.get(b, 0)
        return int(s) if s.isdigit() else 0

    # ── 扩写执行 ──────────────────────────────────────────────
    def run(
        self,
        outline_file: str,
        template: str,
        start_chapter: int | None = None,
        end_chapter: int | None = None,
    ) -> list[str]:
        """读取大纲，逐章扩写，输出 第X章.txt。

        Args:
            outline_file: 大纲文件路径
            template: 使用的模板名
            start_chapter: 从第几章开始（None=全部）
            end_chapter: 到第几章结束（None=全部）

        Returns:
            各章输出文件路径列表
        """
        chapters = self.parse_outline(outline_file)
        if not chapters:
            raise ValueError(f"未解析到任何章节，请检查 {outline_file} 格式")

        output_files = []
        for num, synopsis in chapters:
            if start_chapter is not None and num < start_chapter:
                continue
            if end_chapter is not None and num > end_chapter:
                continue

            print(f"正在扩写第{num}章...")
            result = self.agent.continue_writing(template, synopsis)

            filename = f"第{num}章.txt"
            with open(filename, "w", encoding="utf-8") as f:
                f.write(result)
            output_files.append(filename)
            print(f"  已保存 → {filename}")

        return output_files

    def expand_single(
        self, chapter_synopsis: str, template: str
    ) -> str:
        """扩写单个章节剧情（不读文件，直接传入概要）。"""
        return self.agent.continue_writing(template, chapter_synopsis)

    def register_template(self, name: str, template: str, desc: str = ""):
        self.agent.register_template(name, template, desc)

    def load_templates(self, path: str):
        self.agent.load_templates(path)

    def describe_templates(self) -> dict[str, str]:
        return self.agent.describe_templates()

    def list_templates(self) -> list[str]:
        return self.agent.list_templates()

