"""
合并模块：将节拍、和弦、歌词分析结果合并为统一 JSON
"""

import json
from pathlib import Path


def _find_closest_beat(beats, timestamp, first_beat_check_window=2.0):
    """找最接近 timestamp 的节拍，优先匹配第一拍"""
    best = None
    best_diff = float('inf')

    for beat in beats:
        diff = abs(beat['time'] - timestamp)

        # 特殊处理：首拍宽容度更高
        if timestamp <= first_beat_check_window and beat['beat'] == 1:
            effective = diff - 0.5
        elif beat['beat'] == 1:
            effective = diff - 0.2
        else:
            effective = diff

        if effective < best_diff:
            best_diff = effective
            best = beat

    return best


def _map_chords_to_beats(all_beats, chord_data):
    """将和弦映射到最近的节拍上"""
    chord_mapping = {}

    # 找到第一个非 N 和弦
    first_real = next((c for c in chord_data.get('chords', []) if c['chord'] != 'N'), None)

    for chord in chord_data.get('chords', []):
        closest = _find_closest_beat(all_beats, chord['timestamp'])
        if not closest:
            continue
        beat_id = f"{closest['time']}_{closest['beat']}"

        # 首拍优化
        if (
            closest['beat'] == 1
            and closest['time'] <= 1.0
            and chord['chord'] == 'N'
            and first_real
            and first_real['timestamp'] <= 2.0
        ):
            chord['chord'] = first_real['chord']

        if beat_id not in chord_mapping:
            chord_mapping[beat_id] = {'chord': chord['chord']}

    return chord_mapping


def _assign_lyrics_to_bars(bars, lyrics_list, bpm):
    """将字级歌词按时间戳分配到所在小节"""
    # 计算每个小节的时间范围
    bar_ranges = []
    for i, bar in enumerate(bars):
        start = bar[0]['time']
        if i + 1 < len(bars):
            end = bars[i + 1][0]['time']
        else:
            end = start + (60.0 / max(bpm, 1) * 4)
        bar_ranges.append((start, end))

    bar_lyrics = [[] for _ in bars]
    for lyric in lyrics_list:
        t = lyric['time']
        for i, (bs, be) in enumerate(bar_ranges):
            if bs <= t < be:
                bar_lyrics[i].append({
                    'text': lyric['text'],
                    'time': t,
                    'rel_pos': round((t - bs) / (be - bs), 2) if be > bs else 0,
                    'type': 'normal',
                })
                break

    return bar_lyrics


def _post_process_chords(merged_bars):
    """后处理：清除相邻小节间重复和弦、前向填充缺失和弦"""
    # 前向填充
    prev = None
    for bar in merged_bars:
        for beat in bar['beats']:
            if beat['chord'] == '-':
                beat['chord'] = prev
            elif beat['chord']:
                prev = beat['chord']
            elif beat['beat'] == 1 and prev:
                beat['chord'] = prev

    # 清除相邻小节间相同的最后一拍和弦
    for i in range(len(merged_bars) - 1):
        cur_beats = merged_bars[i]['beats']
        nxt_beats = merged_bars[i + 1]['beats']
        if cur_beats and nxt_beats:
            lc = cur_beats[-1].get('chord')
            fc = nxt_beats[0].get('chord')
            if lc and fc and lc == fc and lc != '-':
                cur_beats[-1]['chord'] = None


def _extract_lyrics(lyrics_data: dict) -> list:
    """
    从 FunASR 原始输出中提取字级歌词

    只使用 timestamps 字段（字符级、绝对时间戳、单位：秒）：
        {"token": "字", "start_time": 绝对秒, "end_time": 绝对秒}
    每个字映射为一条歌词条目，不做聚合、断句等任何加工。

    注意:
    - 绝不能使用 ctc_timestamps —— 它是 VAD 段内相对时间（未加偏移）
    - start_time 单位是秒，不要做 >100 视为毫秒的启发式转换
      （歌曲 100s+ 的字会被误判为 0.1s）

    Returns:
        [{"time": 绝对秒, "text": 字}, ...]
    """
    if not isinstance(lyrics_data, dict):
        return []

    result = []

    # 字符级绝对时间戳（秒）
    timestamps = lyrics_data.get('timestamps')
    if isinstance(timestamps, list) and timestamps:
        for ts in timestamps:
            if not isinstance(ts, dict):
                continue
            token = (ts.get('token') or '').strip()
            start = ts.get('start_time')
            if not token or start is None:
                continue
            # start_time 单位是绝对秒，直接使用
            result.append({'time': round(float(start), 3), 'text': token})

    return result


def merge_results(beat_path: str, chord_path: str, lyrics_path: str | None) -> dict:
    """
    合并节拍/和弦/歌词分析结果

    Returns:
        合并后的数据结构 dict
    """
    with open(beat_path, 'r', encoding='utf-8') as f:
        beat_data = json.load(f)
    with open(chord_path, 'r', encoding='utf-8') as f:
        chord_data = json.load(f)

    lyrics_list = []
    if lyrics_path:
        try:
            with open(lyrics_path, 'r', encoding='utf-8') as f:
                lyrics_data = json.load(f)
            lyrics_list = _extract_lyrics(lyrics_data)
        except (FileNotFoundError, json.JSONDecodeError):
            pass

    # 元数据
    key = chord_data.get('global_info', {}).get('key', '')
    conf = chord_data.get('global_info', {}).get('key_confidence', 0)
    key_str = f"{key}（{round(conf)}%概率）" if key and conf else key
    bpm = beat_data.get('bpm', 0)
    ts = beat_data.get('time_signature', 4)

    merged = {
        'metadata': {
            'name': beat_data.get('name', ''),
            'bpm': bpm,
            'key': key_str,
            'time_signature': f"{ts}/4",
        },
        'bars': [],
    }

    all_beats = [beat for bar in beat_data.get('bars', []) for beat in bar]
    chord_map = _map_chords_to_beats(all_beats, chord_data)
    bars = beat_data.get('bars', [])
    bar_lyrics = _assign_lyrics_to_bars(bars, lyrics_list, bpm)

    # 组装小节
    for i, bar in enumerate(bars):
        start = bar[0]['time']
        if i + 1 < len(bars):
            end = bars[i + 1][0]['time']
        else:
            end = start + (60.0 / max(bpm, 1) * 4)

        merged_bar = {
            'start_time': round(start, 4),
            'end_time': round(end, 4),
            'beats': [],
            'lyrics': bar_lyrics[i].copy(),
        }

        for beat in bar:
            bid = f"{beat['time']}_{beat['beat']}"
            chord = chord_map.get(bid, {}).get('chord')
            merged_bar['beats'].append({
                'beat': beat['beat'],
                'time': beat['time'],
                'chord': chord,
            })

        merged['bars'].append(merged_bar)

    _post_process_chords(merged['bars'])
    return merged


def save_merged(merged: dict, output_path: str):
    """保存合并结果到 JSON"""
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(merged, f, ensure_ascii=False, indent=2)
    print(f"[merge] 结果保存至: {output_path}")
