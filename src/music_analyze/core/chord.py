"""
和弦分析模块：Chordino + 调性检测
"""

import os
import json
import numpy as np
import librosa
import soundfile as sf
from pydub import AudioSegment
from chord_extractor.extractors import Chordino

from ..theory import MusicTheory


def _generate_chord_audio(theory: MusicTheory, chord_name: str, duration=2.0, sr=22050):
    """合成单个和弦的音频波形"""
    if not chord_name or chord_name == 'N':
        return np.zeros(int(duration * sr))

    freqs = theory.get_chord_frequencies(chord_name)
    if not freqs:
        return np.zeros(int(duration * sr))

    t = np.linspace(0, duration, int(duration * sr), False)
    wave = sum(
        np.sin(2 * np.pi * f * t) * 0.3
        + np.sin(4 * np.pi * f * t) * 0.15
        + np.sin(6 * np.pi * f * t) * 0.1
        for f in freqs
    )

    # ADSR 包络
    attack  = int(0.05 * sr)
    decay   = int(0.1 * sr)
    release = int(0.3 * sr)
    sustain = 0.8

    if len(wave) > attack + decay + release:
        wave[:attack] *= np.linspace(0, 1, attack)
        wave[attack:attack + decay] *= np.linspace(1, sustain, decay)
        wave[-release:] *= np.linspace(sustain, 0, release)

    return wave


def create_audio_with_chords(
    input_path: str,
    output_path: str,
    chords: list[dict],
    theory: MusicTheory | None = None,
):
    """叠加和弦声音到原音频，输出 MP3"""
    print("[chord] 生成和弦叠加音频...")
    if theory is None:
        theory = MusicTheory()

    y, sr = librosa.load(input_path, sr=22050)
    chord_track = np.zeros_like(y)

    for i, chord in enumerate(chords):
        dur = chords[i + 1]['timestamp'] - chord['timestamp'] if i + 1 < len(chords) else 2.0
        ca = _generate_chord_audio(theory, chord['chord'], max(dur, 0.1), sr)
        start = int(chord['timestamp'] * sr)
        end = min(start + len(ca), len(chord_track))
        chord_track[start:end] += ca[:end - start]

    mixed = y + chord_track * 1.2
    peak = np.max(np.abs(mixed))
    if peak > 1.0:
        mixed /= peak

    tmp = 'temp_chord_mix.wav'
    sf.write(tmp, mixed, sr)
    try:
        AudioSegment.from_wav(tmp).export(output_path, format='mp3', bitrate='128k')
        print(f"[chord] 叠加完成 → {output_path}")
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def run_chord_analysis(
    audio_path: str,
    output_path: str | None = None,
    roll_on: float = 0.8,
    theory: MusicTheory | None = None,
):
    """
    运行和弦分析，输出 chords.json

    Returns:
        输出文件路径，失败返回 None
    """
    print(f"[chord] 分析: {audio_path}")
    if theory is None:
        theory = MusicTheory()

    if output_path is None:
        output_path = os.path.splitext(audio_path)[0] + '.chords.json'

    try:
        chordino = Chordino(roll_on=roll_on)
        raw = chordino.extract(audio_path)
    except Exception as e:
        print(f"[chord] 分析失败: {e}")
        return None

    if not raw:
        print("[chord] 未检测到和弦")
        return None

    chords_list = [{'timestamp': round(c.timestamp, 4), 'chord': c.chord} for c in raw]
    key, conf = theory.analyze_key_from_chords([c['chord'] for c in chords_list])

    data = {
        'global_info': {
            'key': key,
            'key_confidence': round(float(conf), 2),
        },
        'chords': chords_list,
    }

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"[chord] 完成 → {output_path}  (调性: {key}, {conf:.0f}%)")
    return output_path
