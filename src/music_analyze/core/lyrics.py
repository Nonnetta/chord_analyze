"""
歌词识别模块：使用 Fun-ASR-Nano 进行语音识别

保留 FunASR 的原始转写输出（text / timestamps / sentence_info / raw_text），
不做任何自创的聚合、断句或二次加工。
"""

import os
import json
import logging

logger = logging.getLogger(__name__)

# 默认模型与辅助模型
DEFAULT_ASR_MODEL = "FunAudioLLM/Fun-ASR-Nano-2512"
DEFAULT_VAD_MODEL = "fsmn-vad"  # 短名，funasr 内置映射


def run_lyrics_analysis(
    audio_path: str,
    output_path: str | None = None,
    model_name: str = DEFAULT_ASR_MODEL,
    device: str = "cuda",
    vad_model: str = DEFAULT_VAD_MODEL,
    hub: str = "ms",
    language: str = "zh",
    itn: bool = True,
) -> str | None:
    """
    使用 Fun-ASR-Nano 识别音频，输出原始转写结果 JSON

    输出格式 = FunASR 原始返回（原样保存）:
    {
      "key": ...,
      "text": "完整识别文本",
      "timestamps": [{"token": "字", "start_time": .., "end_time": ..}, ...],  # 字符级
      "ctc_timestamps": [...],
      "sentence_info": [{"text": "句", "start": .., "end": .., ...}, ...],     # 句级
      "raw_text": ...,
      ...
    }

    Args:
        audio_path: 音频文件路径
        output_path: 输出 JSON 路径
        model_name: FunASR 模型名（短名或本地路径）
        device: "cuda" / "cpu"
        vad_model: VAD 模型（提供句级分段 sentence_info）
        hub: 模型下载源 "ms"(ModelScope) / "hf"(HuggingFace)，本地路径时无效
        language: 语言 "zh"/"en"/"auto"
        itn: 逆文本正则化

    Returns:
        输出文件路径，失败返回 None
    """
    print(f"[lyrics] 识别: {audio_path}  (模型: {model_name}, device: {device})")

    if output_path is None:
        output_path = os.path.splitext(audio_path)[0] + '.lyrics.json'

    try:
        from funasr import AutoModel
    except ImportError:
        logger.error("请安装 funasr: pip install funasr")
        return None

    try:
        model = AutoModel(
            model=model_name,
            vad_model=vad_model,
            device=device,
            hub=hub,
            disable_pbar=False,
        )
    except Exception as e:
        logger.error(f"加载 FunASR 模型失败: {e}")
        return None

    try:
        result = model.generate(
            input=audio_path,
            language=language,
            itn=itn,
            batch_size_s=60,
        )
    except Exception as e:
        logger.error(f"语音识别失败: {e}")
        return None

    if not result:
        print("[lyrics] 未识别到内容")
        return None

    # 原样保存 FunASR 返回的第一条结果（单音频输入只返回一条）
    data = result[0]

    # 转 JSON 可序列化类型（numpy 等）
    data = _json_safe(data)

    # 过滤标点: 从 timestamps/ctc_timestamps 中剔除标点 token
    for key in ('timestamps', 'ctc_timestamps'):
        if isinstance(data.get(key), list):
            data[key] = [ts for ts in data[key]
                         if isinstance(ts, dict) and _strip_punct((ts.get('token') or '').strip())]

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    text_len = len(data.get('text', '') or '')
    n_ts = len(data.get('timestamps') or [])
    n_sent = len(data.get('sentence_info') or [])
    print(f"[lyrics] 完成 → {output_path}  (文本{text_len}字, 字级时间戳{n_ts}, 句子{n_sent})")
    return output_path


# 需要剔除的标点（中英文标点）
_PUNCT_CHARS = set('，。！？；：、,.!?;:…“”‘’《》（）【】[]()~～-—…')


def _strip_punct(token: str) -> str:
    """去除 token 中的标点，全部为标点则返回空字符串（将被过滤）"""
    if not token:
        return ''
    return ''.join(c for c in token if c not in _PUNCT_CHARS)


def _json_safe(obj):
    """将 numpy 等不可序列化类型递归转换为 Python 原生类型"""
    import numpy as np

    if isinstance(obj, dict):
        return {k: _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    if isinstance(obj, np.generic):
        return obj.item()
    if isinstance(obj, (np.ndarray,)):
        return obj.tolist()
    return obj
