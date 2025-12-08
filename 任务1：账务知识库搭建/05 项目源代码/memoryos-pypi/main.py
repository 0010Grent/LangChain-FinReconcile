import os
from memoryos import Memoryos

# --- 基本配置 ---
USER_ID = "demo_user"
ASSISTANT_ID = "demo_assistant"
API_KEY = os.environ["DASHSCOPE_API_KEY"]
BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"  # 可选：如果使用自定义 OpenAI 端点
DATA_STORAGE_PATH = "./simple_demo_data"
LLM_MODEL = "qwen-turbo"

def multi_turn_chat():
    print("🤖 MemoryOS 多轮对话演示")
    print("提示：输入 exit 退出对话。\n")

    # 1️⃣ 初始化 MemoryOS（只初始化一次）
    try:
        memo = Memoryos(
            user_id=USER_ID,
            openai_api_key=API_KEY,
            openai_base_url=BASE_URL,
            data_storage_path=DATA_STORAGE_PATH,
            llm_model=LLM_MODEL,
            assistant_id=ASSISTANT_ID,
            short_term_capacity=7,
            mid_term_heat_threshold=5,
            retrieval_queue_capacity=7,
            long_term_knowledge_capacity=100,
            embedding_model_name="all-MiniLM-L6-v2"
        )
        print("✅ MemoryOS 初始化成功！")
    except Exception as e:
        print(f"❌ 初始化错误: {e}")
        return

    # 2️⃣ 检查是否已有历史记忆
    print("💾 记忆存储路径：", os.path.abspath(DATA_STORAGE_PATH))
    print("（系统会自动检索以往记忆）\n")

    # 3️⃣ 进入循环，实现多轮对话
    while True:
        user_input = input("你：").strip()
        if user_input.lower() in ["exit", "quit", "退出"]:
            print("👋 再见！记忆已保存，下次运行依然记得。")
            break

        # 让 MemoryOS 根据以往记忆生成回答
        response = memo.get_response(query=user_input)
        print(f"助手：{response}\n")

        # 将这轮对话保存到记忆系统中
        memo.add_memory(
            user_input=user_input,
            agent_response=response
        )

if __name__ == "__main__":
    multi_turn_chat()