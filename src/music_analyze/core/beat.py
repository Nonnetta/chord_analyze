"""
节拍分析模块：使用 beat_this (ISMIR 2024) 进行节拍和下拍检测
"""

import os
import json
import statistics


def _downbeats_to_beats_with_numbers(beats: list[float], downbeats: list[float]):
    """
    将 beat_this 的 (beats, downbeats) 输出转换为 (time, beat_number) 列表

    beats:     所有节拍时间戳 (秒)  可能是 list 或 numpy 数组
    downbeats: 只有第一拍（下拍）的时间戳
    """
    if beats is None or len(beats) == 0:
        return []

    beats = list(beats)
    downbeats = list(downbeats) if downbeats is not None else []

    downbeats_set = set(round(d, 4) for d in downbeats)
    result = []

    # 对每个节拍，找到它属于哪个小节，分配拍号
    for i, t in enumerate(beats):
        t_rounded = round(t, 4)
        if t_rounded in downbeats_set:
            beat_num = 1
        else:
            # 找到最近的前一个 downbeat 位置
            prev_downbeat_idx = 0
            for j in range(len(downbeats)):
                if downbeats[j] > t:
                    break
                prev_downbeat_idx = j
            # 计算从 downbeat 到当前节拍之间的节拍数
            prev_db = downbeats[prev_downbeat_idx]
            beat_count = sum(1 for b in beats if prev_db <= b <= t)
            beat_num = min(beat_count, 16)  # 保守上限 16

        result.append((round(t, 4), beat_num))

    return result


def _calc_bpm(beats: list[tuple[float, int]]):
    """从节拍序列估算 BPM"""
    if len(beats) < 2:
        return 0
    intervals = []
    for i in range(1, len(beats)):
        dt = beats[i][0] - beats[i - 1][0]
        if 0.1 < dt < 2.0:
            intervals.append(dt)
    if not intervals:
        return 0
    median_interval = statistics.median(intervals)
    return round(60.0 / median_interval, 1) if median_interval > 0 else 0


def _infer_time_signature(beats: list[tuple[float, int]]):
    """从节拍序号推断拍号"""
    if not beats:
        return 4
    beat_nums = [b[1] for b in beats]
    from itertools import groupby
    bar_lengths = []
    current_len = 0
    for beat_num in beat_nums:
        if beat_num == 1:
            if current_len > 0:
                bar_lengths.append(current_len)
            current_len = 1
        else:
            current_len += 1
    if current_len > 0:
        bar_lengths.append(current_len)
    if bar_lengths:
        try:
            return int(statistics.mode(bar_lengths))
        except statistics.StatisticsError:
            return max(set(bar_lengths), key=bar_lengths.count)
    return 4


def _resolve_checkpoint_path(model: str) -> str:
    """
    解析 beat_this 模型路径

    - 如果已是本地 .ckpt 路径(.ckpt 结尾或存在该文件)，直接返回
    - 如果是短名(final0/small0等)，检查 torch hub 缓存目录，存在则返回缓存路径
    - 否则原样返回短名，让 beat_this 自行下载
    """
    # 直接是文件路径
    if os.path.exists(model):
        return model
    if model.endswith('.ckpt'):
        return model

    # 检查 torch hub 缓存目录
    cache_dir = os.path.expanduser('~/.cache/torch/hub/checkpoints')
    cached = os.path.join(cache_dir, f'beat_this-{model}.ckpt')
    if os.path.exists(cached):
        print(f"[beat] 使用本地缓存模型: {cached}")
        return cached

    # 项目本地 model 目录
    local_model = os.path.join(os.path.dirname(__file__), '..', '..', '..', '..', 'model', f'{model}.ckpt')
    if os.path.exists(local_model):
        print(f"[beat] 使用项目 model 目录: {local_model}")
        return local_model

    return model


def run_beat_analysis(
    audio_path: str,
    output_path: str | None = None,
    model: str = "final0",
    device: str = "cpu",
):
    """
    使用 beat_this 运行节拍分析，输出 beats.json

    Args:
        audio_path:  音频文件路径
        output_path: 输出 JSON 路径 (默认: 输入文件名.beats.json)
        model:       beat_this 模型: 短名(final0/small0) 或本地 .ckpt 文件路径
        device:      "cpu" / "cuda" / "cuda:0"

    Returns:
        输出文件路径，失败返回 None
    """
    print(f"[beat] 分析: {audio_path}  (模型: {model})")

    if output_path is None:
        output_path = os.path.splitext(audio_path)[0] + '.beats.json'

    try:
        from beat_this.inference import File2Beats
    except ImportError:
        print("[beat] 错误: 请安装 beat-this: pip install beat-this")
        return None

    # 模型路径解析: 短名 → 查找本地缓存, 找不到回退给 beat_this 自动下载
    checkpoint = _resolve_checkpoint_path(model)

    try:
        file2beats = File2Beats(checkpoint_path=checkpoint, device=device)
    except Exception as e:
        print(f"[beat] 加载 beat_this 模型失败: {e}")
        return None

    try:
        beat_times, downbeat_times = file2beats(audio_path)
    except Exception as e:
        print(f"[beat] 分析失败: {e}")
        return None

    if len(beat_times) == 0:
        print("[beat] 未检测到节拍")
        return None

    # 转换为带拍号的时间序列
    beats = _downbeats_to_beats_with_numbers(beat_times, downbeat_times)

    bpm = _calc_bpm(beats)
    ts = _infer_time_signature(beats)

    # 组装小节
    bars = []
    current_bar = []
    for t, b in beats:
        if b == 1 and current_bar:
            bars.append(current_bar)
            current_bar = []
        current_bar.append({'time': t, 'beat': b})
    if current_bar:
        bars.append(current_bar)

    data = {
        'name': os.path.splitext(os.path.basename(audio_path))[0],
        'bpm': bpm,
        'time_signature': ts,
        'bars': bars,
    }

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"[beat] 完成 → {output_path}  (BPM={bpm}, {ts}/4, {len(bars)}小节)")
    return output_path
