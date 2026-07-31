"""
公共工具函数
"""

import os
import yaml
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# music_analyze_v2/config.yaml
DEFAULT_CONFIG = Path(__file__).parent.parent.parent / "config.yaml"


def load_config(path: str | None = None) -> dict:
    """加载 YAML 配置文件"""
    file = path or str(DEFAULT_CONFIG)
    if not os.path.exists(file):
        logger.warning(f"配置文件不存在: {file}，使用默认值")
        return {}
    with open(file, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f) or {}


def check_binary(name: str) -> bool:
    """检查外部二进制工具是否可用"""
    import shutil
    return shutil.which(name) is not None


def ensure_dir(path: str):
    """确保目录存在"""
    os.makedirs(path, exist_ok=True)


def find_output_path(input_path: str, suffix: str) -> str:
    """自动生成输出文件路径"""
    return os.path.splitext(input_path)[0] + suffix
