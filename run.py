import argparse
import os

from client import create_client
from writer_agent import RunTxt


def main():
    parser = argparse.ArgumentParser(description="根据大纲和角色属性逐章扩写小说")
    parser.add_argument("outline", nargs="?", default="大纲.txt", help="大纲文件路径")
    parser.add_argument("-r", "--role", default="role.json", help="角色文件路径")
    parser.add_argument("-p", "--provider", default="ollama",
                        choices=["ollama", "deepseek", "zhipu", "siliconflow", "api"],
                        help="模型提供商 (默认: ollama)")
    parser.add_argument("-m", "--model", default=None, help="模型名 (留空用各提供商默认值)")
    parser.add_argument("--api-key", default=None,
                        help="API Key (也可通过环境变量 MODEL_API_KEY 设置)")
    parser.add_argument("--base-url", default=None, help="自定义 API 地址")
    parser.add_argument("-t", "--template", default="扩写", help="模板名")
    parser.add_argument("--start", type=int, default=None, help="起始章号")
    parser.add_argument("--end", type=int, default=None, help="结束章号")
    parser.add_argument("--list", action="store_true", help="列出可用模板后退出")

    args = parser.parse_args()

    api_key = args.api_key or os.environ.get("MODEL_API_KEY")
    client = create_client(
        provider=args.provider,
        model=args.model,
        api_key=api_key,
        base_url=args.base_url,
    )

    runner = RunTxt(role_file=args.role, client=client)
    runner.load_templates("templates.json")

    if args.list:
        for name, desc in runner.describe_templates().items():
            print(f"  {name}: {desc}")
        return

    chapters = runner.parse_outline(args.outline)
    print(f"解析到 {len(chapters)} 章:")
    for num, synopsis in chapters:
        print(f"  第{num}章: {synopsis[:40]}{'...' if len(synopsis) > 40 else ''}")

    runner.run(
        args.outline,
        template=args.template,
        start_chapter=args.start,
        end_chapter=args.end,
    )
    print("全部完成。")


if __name__ == "__main__":
    main()
