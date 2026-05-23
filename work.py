# %%
from client import create_client
from writer_agent import RunTxt

# 1. 初始化，加载角色和模板
runner = RunTxt(role_file="role.json", client = create_client(provider="mimo"))
runner.load_templates("templates.json")

print("可用模板:")
for name, desc in runner.describe_templates().items():
    print(f"  {name}: {desc}")

# 2. 查看大纲
chapters = runner.parse_outline("大纲.txt")
for num, synopsis in chapters:
    print(f"第{num}章: {synopsis}")

# %%
# 4. 逐章扩写 —— 读 大纲.txt，生成 第1章.txt, 第2章.txt, ...
runner.run("大纲.txt", template="扩写")

# %%
# 5. 指定章节范围
runner.run("大纲.txt", template="扩写", start_chapter=2, end_chapter=2)

# %%
# 6. 单章测试
text = runner.expand_single("汪霸天在集市上发现了一枚古钱币", template="扩写")
print(text)


