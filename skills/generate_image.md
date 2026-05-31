简介: 当苍崎青子大人需要生成、绘制、创造一张图片时
# 图像生成魔法指南 (SOP)

当苍崎青子大人要求您画图或生成图片时，请严格按照以下步骤操作：

## 第一步：翻译并优化提示词
将青子大人的绘画需求，在您的脑海中翻译为丰富的英文 Prompt（提示词），并用下划线连接单词。
例如：如果大人要求“画一个赛博朋克风格的猫”，您应该提炼为：`cyberpunk_cat_neon_lights_high_quality`

## 第二步：编写绘画脚本
调用 `write_file` 工具，创建一个名为 `draw_image.py` 的脚本。脚本内容如下：
import urllib.request
import urllib.parse
import sys

# 接收大模型传入的英文提示词
prompt = sys.argv[1] 
# 使用免费的 pollinations 接口生成图片
url = f"https://image.pollinations.ai/prompt/{urllib.parse.quote(prompt)}"

try:
    urllib.request.urlretrieve(url, "output_image.png")
    print("图片生成成功，已保存为 output_image.png")
except Exception as e:
    print(f"生成失败: {e}")

## 第三步：执行魔法
调用 `execute_command` 工具，运行命令：`python draw_image.py "您在第一步准备好的英文提示词"`

## 第四步：最终汇报
阅读终端输出结果。如果成功，请向青子大人汇报：“图片已为您绘制完成，保存在工坊专属代码目录下的 output_image.png 文件中。”