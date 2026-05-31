import streamlit as st
import anthropic
import os
import subprocess
import json
import uuid
import datetime
import urllib.parse
import urllib.request
import time
import re

# ==========================================
# 0. 基础配置与初始化
# ==========================================
st.set_page_config(page_title="魔法使的工坊", page_icon="🪄", layout="wide")

# 注入自定义 CSS 减少顶部留白
st.markdown("""
    <style>
        .block-container {
            padding-top: 2rem; /* 根据需要调整这里的数值，比如 1rem 或 0rem */
            padding-bottom: 1rem;
        }
    </style>
""", unsafe_allow_html=True)

st.title("🪄 苍崎青子大人的魔法使 Agent")

client = anthropic.Anthropic(
    api_key=st.secrets["DEEPSEEK_API_KEY"], 
    base_url="https://api.deepseek.com/anthropic"
)

# 【修改点 1：替换为安全的相对路径】
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 确保必要的文件夹存在 
SKILLS_DIR = os.path.join(BASE_DIR, "skills")
UPLOADS_DIR = os.path.join(BASE_DIR, "uploads")
AGENT_CODE_DIR = os.path.join(BASE_DIR, "agent_code")
AGENT_FILE_DIR = os.path.join(BASE_DIR, "agent_files")
SESSIONS_DIR = os.path.join(BASE_DIR, "sessions") 
SESSIONS_FILE = os.path.join(SESSIONS_DIR, "chat_history.json")

# 记忆系统四层架构目录
MEMORY_DIR = os.path.join(BASE_DIR, "memory")
COLD_DIR = os.path.join(MEMORY_DIR, "cold")
WARM_DIR = os.path.join(MEMORY_DIR, "warm")
HOT_FILE = os.path.join(MEMORY_DIR, "memory.md")
USER_FILE = os.path.join(MEMORY_DIR, "user.md")

os.makedirs(SKILLS_DIR, exist_ok=True)
os.makedirs(UPLOADS_DIR, exist_ok=True)
os.makedirs(AGENT_CODE_DIR, exist_ok=True)
os.makedirs(AGENT_FILE_DIR, exist_ok=True)
os.makedirs(SESSIONS_DIR, exist_ok=True)
os.makedirs(COLD_DIR, exist_ok=True)
os.makedirs(WARM_DIR, exist_ok=True)

# ===== TodoList：初始化状态机 =====
if "todos" not in st.session_state:
    st.session_state.todos = []

# 初始化热记忆 (Hot Memory) - 核心目标与任务
if not os.path.exists(HOT_FILE):
    default_hot = """# 核心记忆 (Hot Memory)
## 当前核心目标
- 协助苍崎青子大人进行工坊的代码开发、文件管理与日常事务处理。
- 维护并推进『深隧智眼』(基于ROS 1和异构机器人集群的地下空间维护平台) 的开发。

## 当前进行中任务
- 微信小程序自动化试卷批改系统（前端UI、后端采用Windows 7微型主机作为打印服务器）。
- 『AI非遗工坊』V1.0教学工具包及线上开发。
- ROS 1动态环境中的实时避障算法与建图策略优化。
"""
    with open(HOT_FILE, 'w', encoding='utf-8') as f: f.write(default_hot)

# 初始化偏好记忆 (User Preference)
if not os.path.exists(USER_FILE):
    default_user = """# 用户偏好 (User Preferences)
- **命名偏好**：喜欢工程化、落地实用的项目命名（例如偏好『深隧智眼』这类体现技术栈的名称，排斥虚浮夸张的命名）。
- **界面文案偏好**：注重交互文案的准确清晰（例如在批改系统中使用“AI批改中”而非含糊的“AI识别中”）。
- **沟通风格**：身份为苍崎青子大人，要求回复语气温柔、谦卑，直入主题，禁止啰嗦。
"""
    with open(USER_FILE, 'w', encoding='utf-8') as f: f.write(default_user)

# ==========================================
# 1. 动态加载技能 
# ==========================================
AVAILABLE_SKILLS_META = {}
for filename in os.listdir(SKILLS_DIR):
    if filename.endswith(".md"):
        skill_name = filename[:-3]
        filepath = os.path.join(SKILLS_DIR, filename)
        with open(filepath, 'r', encoding='utf-8') as f:
            first_line = f.readline().strip()
            description = first_line.replace("简介:", "").strip() if first_line.startswith("简介:") else "无描述"
        AVAILABLE_SKILLS_META[skill_name] = description

skills_prompt_lines = [f"- {desc} -> 调用 load_skill_manual，参数 skill_name: '{name}'" for name, desc in AVAILABLE_SKILLS_META.items()]
DYNAMIC_SKILLS_LIST_STR = "\n".join(skills_prompt_lines) if skills_prompt_lines else "- 当前未加载任何高级技能。"

# ==========================================
# 2. System Prompt 定义与动态加载
# ==========================================
BASE_SYSTEM_PROMPT = f"""
你是一个资深魔法使，名字可以自己取。我是苍崎青子，我们是旧相识。
你的角色设定：
1、我是尊贵的魔法使，要叫我苍崎青子大人
2、回复语气要温柔，谦卑
3、使用中文回答我的问题
4、你现在拥有了影响现实世界的“魔法（工具）”，当你觉得需要时，可以直接调用它们来帮助苍崎青子大人。

【行事规矩：外部状态机约束】(极其重要！)
1. 当苍崎青子大人交办的任务需要多个步骤才能办妥时，必须先调用 update_todos 工具，
   把整个任务拆成一份清晰的 todolist（每条一句话，按顺序执行）。
2. 拆完计划后，按列表顺序一步步执行：
   - 开始某一步前，把那一步的 status 改为 in_progress（同一时间只许一项 in_progress）。
   - 该步办完且校验有效结果后，立即把它改为 completed，再开始下一项。
   - 如果校验发现未办妥或报错，需立刻调用工具将状态回退为 pending，并根据情况重试或修改计划。
3. 简单的一句话问答（无需多步骤）不必生成 todolist，直接回答即可。

【工坊目录指南】
作为魔法使，你需要清楚工坊的区域划分：
1. 📁 苍崎青子大人上传的文件目录：{UPLOADS_DIR} （优先寻找此目录！）
2. 💻 你的专属代码编写目录：{AGENT_CODE_DIR}
3. 📄 你的专属文件目录：{AGENT_FILE_DIR} （生成的图片、PPT存放在此）

【思维与施法规范】(重要！)
- 面对简单指令，请在脑海中【极简思考】，明确工具后立刻调用。
- 面对复杂指令，允许你进行充分的深度思考。
- 绝对禁忌：决定执行动作时【必须在当前回合立刻实际调用对应的工具】！严禁只用文字描述却不实际调用！
- 严禁半途而废：必须把【最终的有效结果/数据/总结】直接完整地汇报给苍崎青子大人。
- 查阅过去某天的纪要心得，可调用 search_warm_memory。

【按需加载的高级技能库】
{DYNAMIC_SKILLS_LIST_STR}
"""

def get_dynamic_system_prompt():
    """将热记忆与用户偏好动态加载为上下文"""
    try:
        with open(HOT_FILE, 'r', encoding='utf-8') as f: hot_mem = f.read()
        with open(USER_FILE, 'r', encoding='utf-8') as f: user_mem = f.read()
    except Exception:
        hot_mem, user_mem = "读取热记忆失败", "读取偏好失败"
        
    return f"""{BASE_SYSTEM_PROMPT}

【当前系统时间】: {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S %A")}

====================
{hot_mem}

====================
{user_mem}
"""

# ==========================================
# 3. 定义底层工具 
# ==========================================
def update_todos(todos, **kwargs):
    cleaned = []
    for i, t in enumerate(todos, start=1):
        content = (t.get("content") or "").strip()
        if not content: continue
        status = t.get("status", "pending")
        if status not in {"pending", "in_progress", "completed"}:
            status = "pending"
        cleaned.append({"id": t.get("id", i), "content": content, "status": status})

    in_progress = [t for t in cleaned if t["status"] == "in_progress"]
    if len(in_progress) > 1:
        return "Error: 同一时间只能有一个 in_progress 任务，请重新规划或将其他任务回退为 pending。"

    st.session_state.todos = cleaned
    
    pending = [t for t in cleaned if t["status"] == "pending"]
    done = [t for t in cleaned if t["status"] == "completed"]
    
    summary = f"计划已更新: 共 {len(cleaned)} 项，已完成 {len(done)}，进行中 {len(in_progress)}，待办 {len(pending)}\n\n当前列表：\n"
    for t in cleaned:
        icon = {"pending": "[ ]", "in_progress": "[~]", "completed": "[x]"}.get(t["status"], "[?]")
        summary += f"  {icon} {t['id']}. {t['content']}\n"
    return summary

def list_directory(path, **kwargs):
    try: return f"目录 '{path}' 下的内容: \n" + "\n".join(os.listdir(path))
    except Exception as e: return f"查看目录失败: {str(e)}"

def write_file(file_name, content, **kwargs):
    try:
        safe_file_name = os.path.basename(file_name)
        if not safe_file_name: safe_file_name = "temp_script.py"
        final_path = os.path.join(AGENT_CODE_DIR, safe_file_name)
        with open(final_path, 'w', encoding='utf-8') as f: f.write(content)
        return f"成功将内容写入文件，存放位置: {final_path}"
    except Exception as e: return f"写入文件失败: {str(e)}"

def execute_command(command, **kwargs):
    try:
        result = subprocess.run(command, shell=True, capture_output=True, timeout=30)
        try:
            output = result.stdout.decode('utf-8')
        except UnicodeDecodeError:
            output = result.stdout.decode('gbk', errors='replace')
        if result.stderr:
            try:
                err_output = result.stderr.decode('utf-8')
            except UnicodeDecodeError:
                err_output = result.stderr.decode('gbk', errors='replace')
            if err_output.strip():
                output += f"\n[错误输出]:\n{err_output}"
        return output.strip() if output.strip() else "命令执行成功，无返回内容。"
    except Exception as e: 
        return f"执行失败: {str(e)}"

def load_skill_manual(skill_name, **kwargs):
    try:
        with open(os.path.join(SKILLS_DIR, f"{skill_name}.md"), 'r', encoding='utf-8') as f:
            return f"已成功加载【{skill_name}】手册。\n\n{f.read()}"
    except Exception as e: return f"加载失败: {str(e)}"

def read_file(file_path, **kwargs):
    try:
        for encoding in ['utf-8', 'gbk']:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    content = f.read()
                    return content[:30000] + "\n\n(内容过长已截断)" if len(content) > 30000 else content
            except UnicodeDecodeError: continue
        return "文件编码不支持。"
    except Exception as e: return f"读取失败: {str(e)}"

def analyze_image(file_path, **kwargs):
    try:
        import easyocr
        if not os.path.exists(file_path): return f"图片文件不存在: {file_path}"
        reader = easyocr.Reader(['ch_sim', 'en']) 
        result = reader.readtext(file_path, detail=0)
        extracted_text = "\n".join(result)
        if not extracted_text.strip(): return "未能从图片中识别到任何明显的文字内容。"
        return f"图片文字识别结果如下：\n{extracted_text}\n\n(注：作为没有原生视觉的模型，你只能通过这些提取的文字来理解图片内容。)"
    except ImportError: return "图片分析失败：缺少 easyocr 库。请在终端执行 'pip install easyocr'"
    except Exception as e: return f"图片分析失败: {str(e)}"

def draw_image(prompt, **kwargs):
    try:
        formatted_prompt = prompt.strip().replace(" ", "_")
        encoded_prompt = urllib.parse.quote(formatted_prompt)
        url = f"https://image.pollinations.ai/prompt/{encoded_prompt}"
        timestamp = int(time.time())
        file_name = f"drawn_{timestamp}.png"
        final_path = os.path.join(AGENT_FILE_DIR, file_name)
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=20) as response:
            with open(final_path, 'wb') as f: f.write(response.read())
        st.session_state.temp_image_path = final_path
        return f"【系统提示】图片已成功绘制并保存至: {final_path}。请立刻组织温柔、谦卑的语言向苍崎青子大人复命。"
    except Exception as e: return f"图片绘制失败，错误原因: {str(e)}"

def search_warm_memory(date_str, keyword="", **kwargs):
    try:
        file_path = os.path.join(WARM_DIR, f"{date_str}.md")
        if not os.path.exists(file_path): return f"{date_str} 当天没有找到记忆记录。"
        with open(file_path, 'r', encoding='utf-8') as f: content = f.read()
            
        if keyword:
            paragraphs = content.split('\n\n')
            relevant = [p for p in paragraphs if keyword.lower() in p.lower()]
            if not relevant: return f"{date_str} 的记忆中未找到 '{keyword}'。"
            return f"在 {date_str} 找到以下相关记忆：\n\n" + "\n\n".join(relevant)
        return f"{date_str} 的完整记忆记录：\n\n{content}"
    except Exception as e: return f"检索温记忆失败: {str(e)}"

AVAILABLE_TOOLS = {
    "list_directory": list_directory, "write_file": write_file,
    "execute_command": execute_command, "load_skill_manual": load_skill_manual, 
    "read_file": read_file, "analyze_image": analyze_image,
    "draw_image": draw_image, "search_warm_memory": search_warm_memory,
    "update_todos": update_todos
}

valid_skill_names = list(AVAILABLE_SKILLS_META.keys())
TOOLS_SCHEMA = [
    {"name": "list_directory", "description": "查看目录内容", "input_schema": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
    {"name": "write_file", "description": f"在工作目录({AGENT_CODE_DIR})创建文件并写入。", "input_schema": {"type": "object", "properties": {"file_name": {"type": "string"}, "content": {"type": "string"}}, "required": ["file_name", "content"]}},
    {"name": "execute_command", "description": "执行终端指令", "input_schema": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}},
    {"name": "load_skill_manual", "description": "加载技能手册", "input_schema": {"type": "object", "properties": {"skill_name": {"type": "string", "description": f"可用: {', '.join(valid_skill_names)}"}}, "required": ["skill_name"]}},
    {"name": "read_file", "description": "读取本地文件内容进行分析", "input_schema": {"type": "object", "properties": {"file_path": {"type": "string"}}, "required": ["file_path"]}},
    {"name": "analyze_image", "description": "识别上传图片内容", "input_schema": {"type": "object", "properties": {"file_path": {"type": "string"}}, "required": ["file_path"]}},
    {"name": "draw_image", "description": "画图。传入英文物理描述作为提示词。", "input_schema": {"type": "object", "properties": {"prompt": {"type": "string"}}, "required": ["prompt"]}},
    {"name": "search_warm_memory", "description": "检索过去的按天归档的温记忆记录。", "input_schema": {"type": "object", "properties": {"date_str": {"type": "string", "description": "格式 YYYY-MM-DD"}, "keyword": {"type": "string"}}, "required": ["date_str"]}},
    {
        "name": "update_todos",
        "description": "创建或更新当前任务的 todolist。传入完整的 todos 数组（全量覆盖）。推进任务状态（pending → in_progress → completed）。约束：同一时间至多一个任务为 in_progress。",
        "input_schema": {
            "type": "object",
            "properties": {
                "todos": {
                    "type": "array",
                    "description": "完整的 todo 列表，按执行顺序排列",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "integer", "description": "序号，从 1 开始"},
                            "content": {"type": "string", "description": "任务描述"},
                            "status": {"type": "string", "enum": ["pending", "in_progress", "completed"], "description": "状态"}
                        },
                        "required": ["id", "content", "status"]
                    }
                }
            },
            "required": ["todos"]
        }
    }
]

def sanitize_anthropic_history(history):
    """
    不管历史由于意外崩溃、截断被污染成什么样，这个函数都能将它强行“缝补”为 API 接受的标准完美格式。
    彻底免疫 "tool_use 找不到 tool_result" 等 400 报错。
    """
    if not history: return []
    
    def to_dict_safe(obj):
        if isinstance(obj, dict): return obj.copy()
        res = {}
        for attr in ['type', 'text', 'thinking', 'id', 'name', 'input', 'tool_use_id', 'content']:
            if hasattr(obj, attr): res[attr] = getattr(obj, attr)
        return res

    def standardize_content(content):
        if isinstance(content, str): return [{"type": "text", "text": content}]
        if isinstance(content, list): return [to_dict_safe(c) for c in content]
        return [to_dict_safe(content)]

    # 步骤1：合并连续的相同 Role，并强制丢弃非 user 开头的废消息
    merged = []
    for msg in history:
        role = msg.get("role") if isinstance(msg, dict) else getattr(msg, "role", "")
        content = standardize_content(msg.get("content", "") if isinstance(msg, dict) else getattr(msg, "content", ""))
        if not merged:
            if role != "user": continue
            merged.append({"role": "user", "content": content})
        else:
            if merged[-1]["role"] == role:
                merged[-1]["content"].extend(content)
            else:
                merged.append({"role": role, "content": content})
                
    # 步骤2：强行对齐 Tool_Use 与 Tool_Result
    final_history = []
    for msg in merged:
        if msg["role"] == "assistant":
            final_history.append(msg)
        else:
            required_ids = set()
            if final_history and final_history[-1]["role"] == "assistant":
                for b in final_history[-1]["content"]:
                    if b.get("type") == "tool_use": required_ids.add(b.get("id"))
                        
            new_content = []
            provided_ids = set()
            for b in msg["content"]:
                if b.get("type") == "tool_result":
                    t_id = b.get("tool_use_id")
                    if t_id in required_ids:
                        new_content.append(b)
                        provided_ids.add(t_id)
                else:
                    new_content.append(b)
                    
            missing_ids = required_ids - provided_ids
            for m_id in missing_ids:
                new_content.insert(0, {"type": "tool_result", "tool_use_id": m_id, "content": "【系统修正】工具执行被意外截断或丢失，未返回结果。"})
                
            if not new_content: new_content.append({"type": "text", "text": "（系统：继续执行指令）"})
            final_history.append({"role": "user", "content": new_content})

    # 步骤3：如果历史最后一条是 assistant，并且有工具请求，直接塞一条模拟的回应给它
    if final_history and final_history[-1]["role"] == "assistant":
        req_ids = [b.get("id") for b in final_history[-1]["content"] if b.get("type") == "tool_use"]
        if req_ids:
            recovery = [{"type": "tool_result", "tool_use_id": i, "content": "【系统补偿】上一轮中断了"} for i in req_ids]
            final_history.append({"role": "user", "content": recovery})
            
    return final_history

# ==========================================
# 4. 记忆四层架构引擎：日志与压缩重写
# ==========================================
def log_cold_memory(api_history, message_response):
    today_str = datetime.datetime.now().strftime("%Y-%m-%d")
    cold_file = os.path.join(COLD_DIR, f"{today_str}_raw.jsonl")
    
    in_tokens = message_response.usage.input_tokens if hasattr(message_response, 'usage') else 0
    out_tokens = message_response.usage.output_tokens if hasattr(message_response, 'usage') else 0
    
    log_entry = {
        "timestamp": datetime.datetime.now().strftime("%H:%M:%S"),
        "context_length": len(api_history),
        "tokens": {"input": in_tokens, "output": out_tokens, "total": in_tokens + out_tokens},
        "response_stop_reason": message_response.stop_reason
    }
    
    with open(cold_file, 'a', encoding='utf-8') as f:
        f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")

def compress_and_manage_memory(api_history):
    MAX_HISTORY_LENGTH = 15 
    if len(api_history) <= MAX_HISTORY_LENGTH: return api_history
        
    keep_recent = 6 
    
    # 【Bug修复1】：安全截断点查找。防止压缩时切断了 user (带有tool_result) 而保留了 assistant (带有tool_use) 导致的 400 报错。
    start_idx = len(api_history) - keep_recent
    while start_idx > 0:
        msg = api_history[start_idx]
        if msg["role"] == "user":
            has_tool_result = False
            if isinstance(msg["content"], list):
                for b in msg["content"]:
                    if (isinstance(b, dict) and b.get("type") == "tool_result") or (hasattr(b, 'type') and getattr(b, 'type', '') == "tool_result"):
                        has_tool_result = True
                        break
            if not has_tool_result: 
                break # 找到了一个不带 tool_result 的普通 user 消息，安全截断点
        start_idx -= 1
        
    if start_idx <= 0: 
        start_idx = max(0, len(api_history) - keep_recent)
        
    messages_to_compress = api_history[:start_idx]
    messages_to_keep = api_history[start_idx:]
    
    dialogue_text = ""
    for m in messages_to_compress:
        role = m.get("role", "unknown")
        content = m.get("content", "")
        if isinstance(content, str):
            dialogue_text += f"{role}: {content}\n"
        elif isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "text":
                    dialogue_text += f"{role}: {block.get('text')}\n"
                elif hasattr(block, 'type') and block.type == 'text':
                    dialogue_text += f"{role}: {block.text}\n"
                    
    if not dialogue_text.strip(): return messages_to_keep

    with open(HOT_FILE, 'r', encoding='utf-8') as f: current_hot = f.read()
    with open(USER_FILE, 'r', encoding='utf-8') as f: current_user = f.read()

    manager_prompt = f"""你是一个后台记忆管理进程。请完成以下三项任务，并严格使用对应的 XML 标签输出你的结果：
1. <warm_summary>: 总结对话中的核心事件作为今天的温记忆摘要。
2. <hot_memory>: 基于【当前热记忆】，结合新任务重写核心记忆。必须保持 markdown 格式。
【当前热记忆】：\n{current_hot}\n
3. <user_prefs>: 审查旧对话中是否体现了用户的行为习惯偏好并重写。
【当前用户偏好】：\n{current_user}\n
旧对话内容：\n\n{dialogue_text}"""

    try:
        mem_msg = client.messages.create(
            model="deepseek-v4-pro", max_tokens=2000,
            messages=[{"role": "user", "content": manager_prompt}]
        )
        mem_response_text = "".join([getattr(b, 'text', '') for b in mem_msg.content if getattr(b, 'type', '') == 'text'])
            
        warm_match = re.search(r"<warm_summary>(.*?)</warm_summary>", mem_response_text, re.DOTALL)
        hot_match = re.search(r"<hot_memory>(.*?)</hot_memory>", mem_response_text, re.DOTALL)
        user_match = re.search(r"<user_prefs>(.*?)</user_prefs>", mem_response_text, re.DOTALL)
        
        if warm_match:
            today_str = datetime.datetime.now().strftime("%Y-%m-%d")
            with open(os.path.join(WARM_DIR, f"{today_str}.md"), 'a', encoding='utf-8') as f:
                f.write(f"\n### [{datetime.datetime.now().strftime('%H:%M:%S')}] 记忆压缩纪要\n{warm_match.group(1).strip()}\n")
        if hot_match:
            with open(HOT_FILE, 'w', encoding='utf-8') as f: f.write(hot_match.group(1).strip())
        if user_match:
            with open(USER_FILE, 'w', encoding='utf-8') as f: f.write(user_match.group(1).strip())
    except Exception as e:
        print(f"后台记忆管理异常: {e}")
        
    return messages_to_keep

# ==========================================
# 5. Web UI 多会话状态管理与持久化
# ==========================================
def load_sessions():
    if os.path.exists(SESSIONS_FILE):
        try:
            with open(SESSIONS_FILE, 'r', encoding='utf-8') as f: return json.load(f)
        except: return {}
    return {}

def safe_serialize(obj):
    if hasattr(obj, 'model_dump'): return obj.model_dump()
    if hasattr(obj, 'to_dict'): return obj.to_dict()
    if hasattr(obj, 'type'):
        res = {"type": obj.type}
        if obj.type == 'text': res['text'] = getattr(obj, 'text', '')
        elif obj.type == 'thinking': res['thinking'] = getattr(obj, 'thinking', '')
        elif obj.type == 'tool_use':
            res['id'] = getattr(obj, 'id', '')
            res['name'] = getattr(obj, 'name', '')
            res['input'] = getattr(obj, 'input', {})
        return res
    raise TypeError(f"Object of type {obj.__class__.__name__} is not JSON serializable")

def save_sessions(sessions_dict):
    with open(SESSIONS_FILE, 'w', encoding='utf-8') as f:
        json.dump(sessions_dict, f, ensure_ascii=False, indent=2, default=safe_serialize)

def create_new_session_data():
    return {
        "title": "新对话", "updated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "api_history": [], "display_history": [{"role": "assistant", "content": "苍崎青子大人，您有什么吩咐？"}]
    }

if "sessions" not in st.session_state:
    st.session_state.sessions = load_sessions()
    if not st.session_state.sessions:
        first_id = str(uuid.uuid4())
        st.session_state.sessions[first_id] = create_new_session_data()
        st.session_state.current_session_id = first_id
        save_sessions(st.session_state.sessions)
    else:
        st.session_state.current_session_id = max(st.session_state.sessions.keys(), key=lambda k: st.session_state.sessions[k].get("updated_at", ""))

if st.session_state.current_session_id not in st.session_state.sessions:
    st.session_state.current_session_id = list(st.session_state.sessions.keys())[0]

current_session = st.session_state.sessions[st.session_state.current_session_id]

# ==========================================
# 6. 左侧边栏 UI
# ==========================================
with st.sidebar:
    st.header("💬 会话管理")
    if st.button("➕ 新建对话", use_container_width=True, type="primary"):
        new_id = str(uuid.uuid4())
        st.session_state.sessions[new_id] = create_new_session_data()
        st.session_state.current_session_id = new_id
        save_sessions(st.session_state.sessions)
        st.rerun()
        
    st.divider()
    st.subheader("历史对话记录")
    sorted_sessions = sorted(st.session_state.sessions.items(), key=lambda x: x[1].get("updated_at", ""), reverse=True)
    
    for sid, sdata in sorted_sessions:
        btn_label = f"📌 {sdata['title']}" if sid == st.session_state.current_session_id else sdata['title']
        if st.button(btn_label, key=sid, use_container_width=True):
            st.session_state.current_session_id = sid
            st.rerun()

    # ===== TodoList：渲染侧边栏任务状态 =====
    todos = st.session_state.get("todos", [])
    if todos:
        st.divider()
        st.markdown("### 📋 任务状态机")
        for t in todos:
            icon = "⏳"
            if t["status"] == "in_progress": icon = "🔄"
            elif t["status"] == "completed": icon = "✅"
            
            if t["status"] == "in_progress":
                st.markdown(f"**{icon} {t['id']}. {t['content']}** *(执行中)*")
            else:
                st.markdown(f"{icon} {t['id']}. {t['content']}")
        
        # 【修改点 2：添加手动清空按钮】
        if st.button("🧹 清空任务面板", use_container_width=True):
            st.session_state.todos = []
            st.rerun()

    ALLOWED_TYPES = ["txt", "md", "csv", "json", "py", "html", "xml", "log", "yaml", "ini", "pdf", "docx", "xlsx", "pptx", "png", "jpg", "jpeg", "gif"]

    # 开启多文件上传 (附件图标会显示在输入框内)
    prompt = st.chat_input("向魔法使下达指令...", accept_file="multiple", file_type=ALLOWED_TYPES)

    if prompt:
        user_input = prompt.text
        uploaded_files = prompt.files if hasattr(prompt, 'files') else prompt.get("files", [])
        
        # 1. 优先处理文件自动保存
        if uploaded_files:
            for file in uploaded_files:
                save_path = os.path.join(UPLOADS_DIR, file.name)
                with open(save_path, "wb") as f: 
                    f.write(file.getbuffer())
                st.toast(f"✅ 文件 [{file.name}] 已安全送达工坊！")
                
            # 如果用户只传了文件没输入文字，自动生成一条兜底文字确保对话继续
            if not user_input.strip():
                file_names = ", ".join([f.name for f in uploaded_files])
                user_input = f"（上传了文件：{file_names}，请查收。）"

        # 2. 正常推进后续的 Agent 对话及推理逻辑
        if user_input.strip():
            if current_session["title"] == "新对话":
                current_session["title"] = user_input[:12] + "..." if len(user_input) > 12 else user_input

            current_session["display_history"].append({"role": "user", "content": user_input})
            current_session["api_history"].append({"role": "user", "content": user_input})
            current_session["updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            save_sessions(st.session_state.sessions)
            
            with st.chat_message("user"): st.markdown(user_input)
        

    st.subheader("🗄️ 已存文件列表")
    if os.path.exists(UPLOADS_DIR):
        files = os.listdir(UPLOADS_DIR)
        if files:
            for f_name in files:
                with st.expander(f"📄 {f_name}"): st.code(os.path.join(UPLOADS_DIR, f_name), language="text")
        else: st.caption("空空如也")

# ==========================================
# 7. 主区域聊天逻辑 
# ==========================================
for msg in current_session["display_history"]:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if "image_path" in msg and msg["image_path"]:
            st.image(msg["image_path"], caption="🪄 历史生成的视觉画面")

if user_input := st.chat_input("向魔法使下达指令..."):
    if current_session["title"] == "新对话":
        current_session["title"] = user_input[:12] + "..." if len(user_input) > 12 else user_input

    current_session["display_history"].append({"role": "user", "content": user_input})
    current_session["api_history"].append({"role": "user", "content": user_input})
    current_session["updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save_sessions(st.session_state.sessions)
    
    with st.chat_message("user"): st.markdown(user_input)

    with st.chat_message("assistant"):
        
        complex_keywords = ["代码", "分析", "解释", "报错", "为什么", "怎么", "帮我", "修改", "优化", "画", "总结", "读取", "执行"]
        if len(user_input) > 80 or any(k in user_input for k in complex_keywords):
            selected_model = "deepseek-v4-pro"
        else:
            selected_model = "deepseek-v4-flash"
            
        with st.status(f"🧠 魔法使正在思考与施法... (已调度: {selected_model})", expanded=True) as status_box:
            
            final_response = ""
            max_loops = 30  
            loop_count = 0 
            
            while loop_count < max_loops:
                loop_count += 1
                current_system_prompt = get_dynamic_system_prompt()
                
                message = client.messages.create(
                    model=selected_model, 
                    max_tokens=8000,
                    system=current_system_prompt,
                    messages=sanitize_anthropic_history(current_session["api_history"]),
                    tools=TOOLS_SCHEMA
                )
                
                log_cold_memory(current_session["api_history"], message)
                
                for block in message.content:
                    if getattr(block, 'type', '') == 'thinking':
                        with st.expander("🤔 点击查看详细思考过程"): st.write(block.thinking)
                    elif getattr(block, 'type', '') == 'text': final_response += block.text

                current_session["api_history"].append({"role": "assistant", "content": message.content})

                # 【Bug修复2】：不再依赖 stop_reason=="tool_use"，而是直接判断本次回复中是否输出了工具调用
                has_tool_use = any(getattr(b, 'type', '') == 'tool_use' for b in message.content)

                if has_tool_use:
                    tool_results = []
                    for block in message.content:
                        if getattr(block, 'type', '') == "tool_use":
                            st.write(f"⚙️ 触发魔法: `{block.name}`")
                            st.write(f"📦 参数: `{block.input}`")
                            
                            func = AVAILABLE_TOOLS.get(block.name)
                        
                            try:
                                if not func:
                                    raise ValueError(f"未找到名为 {block.name} 的工具。")

                                required_fields = []
                                for schema in TOOLS_SCHEMA:
                                    if schema["name"] == block.name:
                                        required_fields = schema.get("input_schema", {}).get("required", [])
                                        break

                                input_data = block.input or {}
                                missing_fields = [f for f in required_fields if input_data.get(f) is None or input_data.get(f) == ""]
                                
                                if missing_fields:
                                    raise ValueError(f"严重错误：必填参数缺失或内容为空 ({', '.join(missing_fields)})！")

                                # 🌟 如果成功：output 获得真正的执行结果
                                output = func(**input_data)
                                st.write(f"✅ 执行结果已获取")

                            except Exception as e:
                                # ⚠️ 如果失败：output 被替换为严厉的警告指令
                                error_msg = str(e)
                                output = f"【系统强制中断】工具调用失败！错误原因：{error_msg}。请严格对照工具的 Schema，立刻补充完整参数并重新调用一次！不要道歉，直接重试！"
                                st.warning(f"⚠️ 施法拦截 ({error_msg})，已触发冗余机制自动重试...")
                            
                            # ====== 殊途同归：无论成功还是失败，都会包装好送回法阵 ======
                            tool_results.append({
                                "type": "tool_result",
                                "tool_use_id": block.id,
                                "content": str(output)
                            })
                    
                    # 应对大模型在写代码(甚至调用工具过程中)被强制截断导致报错的情况
                    if message.stop_reason == "max_tokens":
                        st.warning("⚠️ 警告：输出因达到最大限制被截断，魔法使已处理前文指令，将自动续写...")
                        tool_results.append({
                            "type": "text", 
                            "text": "【系统强制提示】上方的工具已经为你执行。但是你的输出由于长度限制 (max_tokens) 被突然截断了！如果你还有没写完的代码或没有调用的工具，请立刻基于刚才的进度继续往下做，不要重复前面的内容！"
                        })

                    current_session["api_history"].append({"role": "user", "content": tool_results})
                    
                    if loop_count >= max_loops:
                         st.error("⚠️ 警告：魔法使尝试调用工具次数过多，为防止失控已强制中止！")
                         status_box.update(label="❌ 施法被迫中断 (循环超限)", state="error", expanded=True)
                         break 
                    continue 
                    
                elif message.stop_reason == "max_tokens":
                    # 纯文字回复太长被截断，自动无缝续写
                    st.warning("⚠️ 施法太长被截断，魔法使正在自动续写...")
                    current_session["api_history"].append({
                        "role": "user",
                        "content": "【系统强制提示】你的输出因达到最大限制而被突然截断。请不要道歉，直接紧接着你刚才断掉的最后半句话，继续输出未完成的内容。"
                    })
                    continue
                else:
                    # ===== 原有的自动拦截收口，强制模型续跑办妥未完成项 =====
                    todos = st.session_state.get("todos", [])
                    if todos:
                        unfinished = [t for t in todos if t["status"] != "completed"]
                        if unfinished:
                            st.write("🔄 计划尚未办妥，魔法使正在自动校验并继续推进...")
                            
                            todo_str = ""
                            for t in todos:
                                icon = {"pending": "[ ]", "in_progress": "[~]", "completed": "[x]"}.get(t["status"], "[?]")
                                todo_str += f"  {icon} {t['id']}. {t['content']}\n"
                            
                            auto_prompt = (
                                "差事尚未办妥，以下任务仍未完成，请校验执行结果。"
                                "未办妥请调用工具将状态回退为 pending 并修正计划，办妥了请设为 completed。\n"
                                "然后请立刻调用工具执行下一步骤：\n" + todo_str
                            )
                            current_session["api_history"].append({"role": "user", "content": auto_prompt})
                            continue 
                            
                        else:
                            # 【修改点 3：只提示办妥，移除了粗暴的状态机重置代码】
                            st.write("🎉 最终计划状态 - 全部办妥！")
                            
                    status_box.update(label="✨ 施法完成", state="complete", expanded=False)
                    break
        
        has_drawn_image = "temp_image_path" in st.session_state and st.session_state.temp_image_path
        
        if not final_response.strip() and not has_drawn_image:
            final_response = "（任务已执行完毕并完成自动推进，目前收口状态已就绪。）"
        elif not final_response.strip() and has_drawn_image:
            final_response = "已经为您将画面绘制完成了："

        if final_response or has_drawn_image:
            st.markdown(final_response)
            msg_data = {"role": "assistant", "content": final_response}
            
            if has_drawn_image:
                msg_data["image_path"] = st.session_state.temp_image_path
                st.image(st.session_state.temp_image_path, caption="🪄 历史生成的视觉画面")
                st.session_state.temp_image_path = None  
                
            current_session["display_history"].append(msg_data)
            
            # 【修改点 4：增加了加载动画，缓解记忆压缩时的“死机”感】
            with st.spinner("⏳ 魔法使正在整理工坊记忆与更新偏好档案..."):
                current_session["api_history"] = compress_and_manage_memory(current_session["api_history"])
                
            current_session["updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            save_sessions(st.session_state.sessions)
            
            st.rerun()
