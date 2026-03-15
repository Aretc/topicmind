"""
LM Studio 客户端
支持本地LLM API调用
"""
import httpx
import json
from datetime import datetime
from typing import List, Dict, Any, Optional, AsyncGenerator


class LMStudioClient:
    """LM Studio API客户端"""
    
    def __init__(
        self, 
        base_url: str = "http://localhost:1234/v1",
        model: str = "local-model",
        timeout: float = 60.0
    ):
        self.base_url = base_url.rstrip('/')
        self.model = model
        self.timeout = timeout
        self.client = httpx.AsyncClient(timeout=timeout)
    
    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2000,
        stream: bool = False
    ) -> Dict[str, Any]:
        """
        聊天完成API
        
        Args:
            messages: 消息列表，格式 [{"role": "user", "content": "..."}]
            temperature: 温度参数
            max_tokens: 最大token数
            stream: 是否流式输出
        
        Returns:
            API响应
        """
        url = f"{self.base_url}/chat/completions"
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": stream
        }
        
        try:
            response = await self.client.post(url, json=payload)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as e:
            raise Exception(f"LM Studio API调用失败: {e}")
    
    async def generate_text(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000
    ) -> str:
        """
        简单文本生成
        
        Args:
            prompt: 用户提示
            system_prompt: 系统提示
            temperature: 温度参数
            max_tokens: 最大token数
        
        Returns:
            生成的文本
        """
        messages = []
        
        if system_prompt:
            messages.append({
                "role": "system",
                "content": system_prompt
            })
        
        messages.append({
            "role": "user",
            "content": prompt
        })
        
        response = await self.chat_completion(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens
        )
        
        # 提取生成的文本
        if "choices" in response and len(response["choices"]) > 0:
            return response["choices"][0]["message"]["content"]
        
        return ""
    
    async def generate_topic_metadata(
        self,
        conversation: str
    ) -> Dict[str, Any]:
        """
        生成话题元数据
        
        Args:
            conversation: 对话内容
        
        Returns:
            话题元数据 {title, summary, tags}
        """
        prompt = f"""请分析以下对话，提取话题信息：

对话内容：
{conversation}

请生成以下信息（JSON格式）：
{{
    "title": "话题标题（10字以内，简洁明了）",
    "summary": "话题简介（50字以内，概括主要讨论内容）",
    "tags": ["标签1", "标签2", "标签3"]
}}

要求：
1. 标题要能准确概括对话的核心主题
2. 简介要包含讨论的主要内容和关键结论
3. 标签3-5个，涵盖技术领域、主题类型等维度
4. 如果对话涉及多个主题，选择最主要的一个

请直接返回JSON，不要包含其他内容。"""

        system_prompt = "你是一个专业的对话分析助手，擅长提取和总结对话主题。请只返回JSON格式，不要添加任何解释或markdown标记。"
        
        try:
            print(f"[TopicMind] 正在调用LLM生成话题元数据...")
            response = await self.generate_text(
                prompt=prompt,
                system_prompt=system_prompt,
                temperature=0.3,
                max_tokens=500
            )
            
            print(f"[TopicMind] LLM原始响应: {response[:200]}...")
            
            # 解析JSON响应
            response_cleaned = response.strip()
            
            # 清理可能的markdown代码块
            if response_cleaned.startswith("```json"):
                response_cleaned = response_cleaned[7:]
            elif response_cleaned.startswith("```"):
                response_cleaned = response_cleaned[3:]
            
            if response_cleaned.endswith("```"):
                response_cleaned = response_cleaned[:-3]
            
            response_cleaned = response_cleaned.strip()
            
            # 尝试找到JSON部分
            try:
                # 直接解析
                metadata = json.loads(response_cleaned)
            except json.JSONDecodeError:
                # 尝试提取JSON部分
                start_idx = response_cleaned.find('{')
                end_idx = response_cleaned.rfind('}')
                if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                    json_str = response_cleaned[start_idx:end_idx+1]
                    metadata = json.loads(json_str)
                else:
                    raise
            
            # 验证必需字段
            if not all(k in metadata for k in ["title", "summary", "tags"]):
                raise ValueError(f"响应缺少必需字段: {metadata.keys()}")
            
            # 确保tags是列表
            if not isinstance(metadata["tags"], list):
                metadata["tags"] = [str(metadata["tags"])]
            
            print(f"[TopicMind] 成功生成话题: {metadata['title']}")
            return metadata
            
        except json.JSONDecodeError as e:
            print(f"[TopicMind] JSON解析失败: {e}")
            print(f"[TopicMind] 原始响应: {response}")
            return {
                "title": f"话题_{datetime.now().strftime('%m%d_%H%M')}",
                "summary": "对话内容总结",
                "tags": ["一般讨论"]
            }
        except Exception as e:
            print(f"[TopicMind] 生成话题元数据失败: {e}")
            return {
                "title": f"话题_{datetime.now().strftime('%m%d_%H%M')}",
                "summary": "对话内容总结",
                "tags": ["一般讨论"]
            }
    
    async def check_connection(self) -> bool:
        """检查LM Studio连接"""
        try:
            url = f"{self.base_url}/models"
            response = await self.client.get(url)
            return response.status_code == 200
        except:
            return False
    
    async def close(self):
        """关闭客户端"""
        await self.client.aclose()


# 全局客户端实例
_llm_client: Optional[LMStudioClient] = None


def get_llm_client() -> LMStudioClient:
    """获取LLM客户端实例"""
    global _llm_client
    if _llm_client is None:
        _llm_client = LMStudioClient()
    return _llm_client


def set_llm_client(client: LMStudioClient):
    """设置LLM客户端实例"""
    global _llm_client
    _llm_client = client
