#!/usr/bin/env python3
"""
TopicMind 启动脚本
"""
import sys
import asyncio
from pathlib import Path

# 添加src到路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.main import app
import uvicorn

if __name__ == "__main__":
    print("=" * 50)
    print("TopicMind - AI话题记忆系统")
    print("=" * 50)
    print()
    print("启动服务...")
    print("访问地址: http://localhost:8000")
    print()
    print("请确保:")
    print("1. LM Studio 已启动并加载了模型")
    print("2. LM Studio API 服务已开启 (默认端口: 1234)")
    print()
    
    uvicorn.run(
        "src.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
