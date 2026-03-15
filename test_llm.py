#!/usr/bin/env python3
"""
测试LLM连接和话题生成功能
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.llm_client import LMStudioClient


async def test_llm_connection():
    """测试LLM连接"""
    print("=" * 50)
    print("测试LM Studio连接")
    print("=" * 50)
    
    client = LMStudioClient()
    
    # 测试连接
    connected = await client.check_connection()
    if connected:
        print("✅ LM Studio连接成功")
    else:
        print("❌ 无法连接到LM Studio")
        print("请确保:")
        print("1. LM Studio已启动")
        print("2. Local Inference Server已开启")
        print("3. 端口1234可访问")
        return False
    
    return True


async def test_topic_generation():
    """测试话题生成"""
    print("\n" + "=" * 50)
    print("测试话题生成功能")
    print("=" * 50)
    
    client = LMStudioClient()
    
    # 模拟对话内容
    conversation = """用户: 我想设计一个AI记忆系统
AI: 好的，我们可以讨论这个话题。你有什么具体的想法吗？
用户: 我想通过话题来组织对话历史
AI: 这是个有趣的想法。话题管理可以让AI更好地记住上下文。
用户: 是的，每个话题应该有标题、简介和标签
AI: 明白了，这样可以让检索更高效。"""
    
    print(f"\n测试对话内容:\n{conversation}\n")
    print("正在生成话题元数据...")
    
    try:
        metadata = await client.generate_topic_metadata(conversation)
        
        print("\n✅ 话题生成成功!")
        print(f"标题: {metadata['title']}")
        print(f"简介: {metadata['summary']}")
        print(f"标签: {metadata['tags']}")
        
        return True
    except Exception as e:
        print(f"\n❌ 话题生成失败: {e}")
        return False
    finally:
        await client.close()


async def test_chat_completion():
    """测试聊天完成"""
    print("\n" + "=" * 50)
    print("测试聊天完成功能")
    print("=" * 50)
    
    client = LMStudioClient()
    
    messages = [
        {"role": "system", "content": "你是一个有帮助的AI助手。"},
        {"role": "user", "content": "你好，请介绍一下自己。"}
    ]
    
    print("发送消息: '你好，请介绍一下自己。'")
    
    try:
        response = await client.chat_completion(messages)
        
        if "choices" in response and len(response["choices"]) > 0:
            content = response["choices"][0]["message"]["content"]
            print(f"\n✅ 收到回复:")
            print(content[:200] + "..." if len(content) > 200 else content)
            return True
        else:
            print(f"\n❌ 响应格式不正确: {response}")
            return False
    except Exception as e:
        print(f"\n❌ 聊天失败: {e}")
        return False
    finally:
        await client.close()


async def main():
    """主函数"""
    print("TopicMind LLM测试工具")
    print("=" * 50)
    
    # 测试连接
    if not await test_llm_connection():
        print("\n❌ 连接测试失败，请检查LM Studio设置")
        return
    
    # 测试聊天
    await test_chat_completion()
    
    # 测试话题生成
    await test_topic_generation()
    
    print("\n" + "=" * 50)
    print("测试完成")
    print("=" * 50)


if __name__ == "__main__":
    asyncio.run(main())
