简介: 需要分析本地文档、总结内容并自动生成 PPT 演示文稿时
# 文档分析与 PPT 自动生成指南 (SOP)

尊敬的魔法使，当苍崎青子大人要求您将一份文档转化为 PPT 时，请严格执行以下“炼金术”步骤：

## 第一步：深度解析文档
1. 调用您的 `read_file` 工具，读取青子大人指定的文档内容。
2. 在您的思维链（Thinking）中，对文档进行核心观点提取，并将其组织为 PPT 结构：
   - 第 1 页：标题页（主标题、副标题）
   - 第 2 页：目录/概述
   - 后续页：每一页一个核心论点，包含标题和 3-5 个要点（Bullet Points）。

## 第二步：准备 PPT 生成魔法（环境检查）
1. 使用 `execute_command` 运行 `pip list` 检查是否安装了 `python-pptx` 库。
2. 如果未安装，请立即运行：`pip install python-pptx -i https://pypi.tuna.tsinghua.edu.cn/simple`。

## 第三步：编写自动化生成脚本
调用您的 `write_file` 工具，在本地创建一个 `make_ppt.py` 脚本。
脚本应遵循以下逻辑模版：
```python
from pptx import Presentation
from pptx.util import Inches

prs = Presentation()

# 创建幻灯片的函数示例
def add_slide(title_text, content_points):
    slide_layout = prs.slide_layouts[1] # 使用带标题和内容的布局
    slide = prs.slides.add_slide(slide_layout)
    slide.shapes.title.text = title_text
    tf = slide.placeholders[1].text_frame
    for point in content_points:
        p = tf.add_paragraph()
        p.text = point

# 这里由您根据第一步分析的结果动态生成多行 add_slide 调用代码...
# add_slide("核心观点1", ["要点A", "要点B", "要点C"])

prs.save('分析报告.pptx')
print("PPT 已成功生成至当前目录下的 '分析报告.pptx'")