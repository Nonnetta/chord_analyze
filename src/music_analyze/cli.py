"""
命令行入口
"""

import sys
import os
import argparse
import time
import json
from pathlib import Path

from .core.beat import run_beat_analysis
from .core.chord import run_chord_analysis
from .core.lyrics import run_lyrics_analysis
from .core.merge import merge_results, save_merged
from .utils import load_config, find_output_path


def main():
    parser = argparse.ArgumentParser(
        description='音乐分析工具 - 分析音频的节拍/和弦/歌词',
    )
    parser.add_argument('input', help='输入的音频文件路径')
    parser.add_argument('output', nargs='?', help='输出 JSON 路径（默认: 输入文件名.analysis.json）')
    parser.add_argument('--config', '-c', help='配置文件路径', default=None)
    parser.add_argument('--no-lyrics', action='store_true', help='跳过歌词分析')
    parser.add_argument('--no-cleanup', action='store_true', help='保留中间文件')
    parser.add_argument('--chord-overlay', help='输出叠加和弦的 MP3 路径（可选）')

    args = parser.parse_args()
    config = load_config(args.config)

    if not os.path.exists(args.input):
        print(f"错误: 文件不存在: {args.input}")
        sys.exit(1)

    output_path = args.output or find_output_path(args.input, '.analysis.json')

    # 1. 节拍分析
    beat_cfg = config.get('beat', {})
    beat_path = run_beat_analysis(
        args.input,
        model=beat_cfg.get('model', 'final0'),
        device=beat_cfg.get('device', 'cpu'),
    )
    if not beat_path:
        sys.exit(1)
    time.sleep(1)

    # 2. 和弦分析
    chord_cfg = config.get('chord', {})
    chord_path = run_chord_analysis(
        args.input,
        roll_on=chord_cfg.get('roll_on', 0.8),
    )
    if not chord_path:
        sys.exit(1)
    time.sleep(1)

    # 3. 歌词分析（可选）
    lyrics_path = None
    if not args.no_lyrics:
        asr_cfg = config.get('asr', {})
        lyrics_path = run_lyrics_analysis(
            args.input,
            model_name=asr_cfg.get('model', 'FunAudioLLM/Fun-ASR-Nano-2512'),
            vad_model=asr_cfg.get('vad_model', 'fsmn-vad'),
            device=asr_cfg.get('device', 'cuda'),
            hub=asr_cfg.get('hub', 'ms'),
            language=asr_cfg.get('language', 'zh'),
            itn=asr_cfg.get('itn', True),
        )

    # 4. 合并
    merged = merge_results(beat_path, chord_path, lyrics_path)
    save_merged(merged, output_path)

    # 5. 和弦叠加（可选）
    if args.chord_overlay:
        from .core.chord import create_audio_with_chords
        with open(chord_path, 'r', encoding='utf-8') as f:
            chords = json.load(f)['chords']
        create_audio_with_chords(args.input, args.chord_overlay, chords)

    # 清理中间文件
    if not args.no_cleanup:
        for p in [beat_path, chord_path, lyrics_path]:
            if p and os.path.exists(p):
                try:
                    os.remove(p)
                except Exception:
                    pass

    print(f"\n=== 分析完成: {output_path} ===")

if __name__ == '__main__':
    main()
