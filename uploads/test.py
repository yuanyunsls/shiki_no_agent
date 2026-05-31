import os
import requests
from openai import OpenAI, OpenAIError

# 1. 初始化客户端
client = OpenAI(
    api_key="sk-q7Kn6JiCiVwFd9CSPPakB9uoP0DoPQO9pvJeBMLA5SmLJqQQ",  # ⚠️ 务必换成你新生成的 Key！
    base_url="https://uiuiapi.com/v1"
)

def generate_and_save_image(prompt: str, save_filename: str):
    """
    调用 DALL-E 画图接口，并将图片下载保存到本地
    """
    try:
        print("正在请求生成图片，这可能需要十几秒钟，请稍候...")
        
        # 2. 调用图片生成接口
        response = client.images.generate(
            model="dall-e-3",     # 标准的画图模型名称
            prompt=prompt,        # 你的画面描述词
            n=1,                  # 生成图片的数量
            size="1024x1024"      # 图片尺寸
        )

        # 3. 提取 API 返回的图片 URL
        image_url = response.data[0].url
        print(f"图片已生成！云端链接: {image_url}")

        # 4. 下载图片到本地
        print("正在下载图片到本地文件夹...")
        img_data = requests.get(image_url).content
        
        # 将二进制数据写入文件
        with open(save_filename, 'wb') as handler:
            handler.write(img_data)

        # 获取文件的绝对路径方便你寻找
        full_path = os.path.abspath(save_filename)
        print(f"✅ 成功！图片已保存至: {full_path}")

    except OpenAIError as e:
        print(f"❌ API 调用失败：{e}")
    except Exception as e:
        print(f"❌ 程序运行出错：{e}")

if __name__ == "__main__":
    # 提示词建议用英文，或者详细描述你想要的画面
    # 大模型画图通常无法直接输出非常精准的大段英文文本，但可以表现出“批改”的意象
    my_prompt = "A realistic close-up photo of an English essay written on lined paper. The paper has red ink correction marks and a prominent grade '95/100' written in the top right corner."
    
    # 调用的函数，指定保存的文件名为 corrected_essay.png
    generate_and_save_image(my_prompt, "corrected_essay.png")