"""
乐理知识模块：音阶、调性、和弦构成音
"""

import numpy as np


class MusicTheory:
    """乐理知识工具类"""

    def __init__(self):
        self.chromatic_scale_sharp = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
        self.chromatic_scale_flat  = ['C', 'Db', 'D', 'Eb', 'E', 'F', 'Gb', 'G', 'Ab', 'A', 'Bb', 'B']

        self.note_frequencies = {
            'C': 261.63, 'C#': 277.18, 'Db': 277.18, 'D': 293.66, 'D#': 311.13, 'Eb': 311.13,
            'E': 329.63, 'F': 349.23, 'F#': 369.99, 'Gb': 369.99, 'G': 392.00, 'G#': 415.30, 'Ab': 415.30,
            'A': 440.00, 'A#': 466.16, 'Bb': 466.16, 'B': 493.88
        }

        self.flat_to_sharp = {'Db': 'C#', 'Eb': 'D#', 'Gb': 'F#', 'Ab': 'G#', 'Bb': 'A#'}
        self.sharp_to_flat = {'C#': 'Db', 'D#': 'Eb', 'F#': 'Gb', 'G#': 'Ab', 'A#': 'Bb'}

        self.major_scale_pattern = [0, 2, 4, 5, 7, 9, 11, 12]
        self.minor_scale_pattern = [0, 2, 3, 5, 7, 8, 10, 12]

        self.key_signatures = {
            'C': [], 'G': ['F#'], 'D': ['F#', 'C#'], 'A': ['F#', 'C#', 'G#'],
            'E': ['F#', 'C#', 'G#', 'D#'], 'B': ['F#', 'C#', 'G#', 'D#', 'A#'],
            'F#': ['F#', 'C#', 'G#', 'D#', 'A#', 'E#'], 'C#': ['F#', 'C#', 'G#', 'D#', 'A#', 'E#', 'B#'],
            'F': ['Bb'], 'Bb': ['Bb', 'Eb'], 'Eb': ['Bb', 'Eb', 'Ab'],
            'Ab': ['Bb', 'Eb', 'Ab', 'Db'], 'Db': ['Bb', 'Eb', 'Ab', 'Db', 'Gb'],
            'Gb': ['Bb', 'Eb', 'Ab', 'Db', 'Gb', 'Cb'], 'Cb': ['Bb', 'Eb', 'Ab', 'Db', 'Gb', 'Cb', 'Fb']
        }

        self.relative_keys = {
            'C': 'Am', 'G': 'Em', 'D': 'Bm', 'A': 'F#m', 'E': 'C#m', 'B': 'G#m',
            'F#': 'D#m', 'C#': 'A#m', 'F': 'Dm', 'Bb': 'Gm', 'Eb': 'Cm', 'Ab': 'Fm',
            'Db': 'Bbm', 'Gb': 'Ebm', 'Cb': 'Abm'
        }

        self.parallel_keys = {
            'C': 'Cm', 'G': 'Gm', 'D': 'Dm', 'A': 'Am', 'E': 'Em', 'B': 'Bm',
            'F#': 'F#m', 'C#': 'C#m', 'F': 'Fm', 'Bb': 'Bbm', 'Eb': 'Ebm', 'Ab': 'Abm',
            'Db': 'Dbm', 'Gb': 'Gbm', 'Cb': 'Cbm'
        }

    # ---------- 基础工具 ----------

    def get_note_frequency(self, note):
        return self.note_frequencies.get(note, 0)

    def normalize_note(self, note, prefer_sharp=True):
        if prefer_sharp and note in self.flat_to_sharp:
            return self.flat_to_sharp[note]
        if not prefer_sharp and note in self.sharp_to_flat:
            return self.sharp_to_flat[note]
        return note

    def get_chromatic_index(self, note):
        normalized = self.normalize_note(note, prefer_sharp=True)
        try:
            return self.chromatic_scale_sharp.index(normalized)
        except ValueError:
            return None

    def get_interval(self, note1, note2):
        idx1 = self.get_chromatic_index(note1)
        idx2 = self.get_chromatic_index(note2)
        if idx1 is None or idx2 is None:
            return None
        return (idx2 - idx1) % 12

    @staticmethod
    def _extract_root_note(chord_name):
        """从和弦名提取根音"""
        if not chord_name or chord_name == 'N':
            return None
        base = chord_name.split('/')[0]
        if len(base) >= 2 and base[1] in ('#', 'b'):
            return base[:2]
        return base[0]

    # ---------- 音阶 ----------

    def get_scale_notes(self, key, scale_type='major'):
        pattern = self.major_scale_pattern if scale_type == 'major' else self.minor_scale_pattern
        root_idx = self.get_chromatic_index(key)
        if root_idx is None:
            return []
        return [self.chromatic_scale_sharp[(root_idx + i) % 12] for i in pattern]

    # ---------- 和弦构成音 ----------

    def get_chord_notes(self, chord_name):
        """解析和弦的组成音，返回音符列表"""
        if not chord_name or chord_name == 'N':
            return []

        base = chord_name.split('/')[0]
        root = self._extract_root_note(base)
        root_idx = self.get_chromatic_index(root) if root else None
        if root_idx is None:
            return []

        notes = []

        # 三度音
        if 'm' in base:
            third_idx = (root_idx + 3) % 12  # 小三度
        else:
            third_idx = (root_idx + 4) % 12  # 大三度
        fifth_idx = (root_idx + 7) % 12

        notes.append(self.chromatic_scale_sharp[root_idx])
        notes.append(self.chromatic_scale_sharp[third_idx])
        notes.append(self.chromatic_scale_sharp[fifth_idx])

        # 七度和弦
        if 'maj7' in base:
            notes.append(self.chromatic_scale_sharp[(root_idx + 11) % 12])
        elif 'm7' in base or ('7' in base and 'maj' not in base):
            notes.append(self.chromatic_scale_sharp[(root_idx + 10) % 12])

        # 六和弦
        if '6' in base:
            notes.append(self.chromatic_scale_sharp[(root_idx + 9) % 12])

        # 挂留和弦（替换三音）
        if 'sus' in base:
            if 'sus2' in base:
                notes[1] = self.chromatic_scale_sharp[(root_idx + 2) % 12]
            else:
                notes[1] = self.chromatic_scale_sharp[(root_idx + 5) % 12]

        # 增/减和弦
        if 'aug' in base:
            notes[2] = self.chromatic_scale_sharp[(root_idx + 8) % 12]
        if 'dim' in base:
            notes[1] = self.chromatic_scale_sharp[(root_idx + 3) % 12]
            notes[2] = self.chromatic_scale_sharp[(root_idx + 6) % 12]

        # 半减七
        if 'm7b5' in base:
            notes[1] = self.chromatic_scale_sharp[(root_idx + 3) % 12]
            notes[2] = self.chromatic_scale_sharp[(root_idx + 6) % 12]
            notes.append(self.chromatic_scale_sharp[(root_idx + 10) % 12])

        return notes

    def get_chord_frequencies(self, chord_name):
        notes = self.get_chord_notes(chord_name)
        freqs = []
        for n in notes:
            f = self.get_note_frequency(n)
            if f == 0:
                flat = self.sharp_to_flat.get(n, n)
                f = self.get_note_frequency(flat)
            if f > 0:
                freqs.append(f)
        return freqs

    # ---------- 调性检测 ----------

    def analyze_key_from_chords(self, chord_sequence):
        """改进的调性检测：基于和弦功能匹配度打分"""
        if not chord_sequence:
            return None, 0

        valid = [c for c in chord_sequence if c and c != 'N']
        if not valid:
            return None, 0

        # 统计根音频率
        root_counts = {}
        for c in valid:
            r = self._extract_root_note(c)
            if r:
                root_counts[r] = root_counts.get(r, 0) + 1

        # 对每个可能的调性打分
        key_scores = {}
        for root in self.chromatic_scale_sharp:
            key_scores[root]      = self._calc_key_score(valid, root, 'major')
            key_scores[root + 'm'] = self._calc_key_score(valid, root, 'minor')

        best_key = max(key_scores, key=key_scores.get)
        best_score = key_scores[best_key]
        confidence = self._calc_confidence(valid, best_key, best_score, root_counts)
        return best_key, min(confidence, 100)

    def _calc_key_score(self, chords, root, scale_type):
        scale_notes = self.get_scale_notes(root, scale_type)
        if not scale_notes:
            return 0

        weights = {
            'I': 3.0, 'IV': 2.5, 'V': 2.5, 'vi': 1.5, 'ii': 1.5, 'iii': 1.0, 'vii°': 0.5,
        } if scale_type == 'major' else {
            'i': 3.0, 'iv': 2.0, 'V': 2.5, 'VI': 1.5, 'III': 1.5, 'ii°': 1.0, 'vii°': 0.5,
        }

        tonic_chord = root if scale_type == 'major' else root + 'm'
        total = len(chords)
        tonic_bonus = (sum(1 for c in chords if c == tonic_chord) / total) * 2.0 if total else 0

        score = 0
        for c in chords:
            if self._is_diatonic_chord(c, root, scale_type):
                score += 1.0
                func = self._chord_function(c, root, scale_type)
                score += weights.get(func, 0)
            if self._is_characteristic_chord(c, root, scale_type):
                score += 1.5

        return (score / total if total else 0) + tonic_bonus

    def _calc_confidence(self, chords, key, key_score, root_counts):
        total = len(chords)
        if not total:
            return 0

        base_conf   = min(key_score * 15, 40)
        root_note   = key.replace('m', '')
        root_weight = (root_counts.get(root_note, 0) / total) * 25

        scale_type  = 'minor' if 'm' in key else 'major'
        diatonic    = sum(1 for c in chords if self._is_diatonic_chord(c, root_note, scale_type))
        consistency = (diatonic / total) * 20

        char_count  = sum(1 for c in chords if self._is_characteristic_chord(c, root_note, scale_type))
        char_weight = (char_count / total) * 15

        return base_conf + root_weight + consistency + char_weight

    def _chord_function(self, chord, key, scale_type):
        chord_root = self._extract_root_note(chord)
        if not chord_root:
            return None
        scale = self.get_scale_notes(key, scale_type)
        try:
            pos = scale.index(chord_root)
        except ValueError:
            return None

        majors = ['I', 'ii', 'iii', 'IV', 'V', 'vi', 'vii°']
        minors = ['i', 'ii°', 'III', 'iv', 'V', 'VI', 'vii°']
        funcs = majors if scale_type == 'major' else minors
        return funcs[pos] if 0 <= pos < len(funcs) else None

    def _is_diatonic_chord(self, chord, key, scale_type):
        scale = self.get_scale_notes(key, scale_type)
        return all(n in scale for n in self.get_chord_notes(chord))

    def _is_characteristic_chord(self, chord, key, scale_type):
        chord_root = self._extract_root_note(chord)
        if not chord_root:
            return False
        scale = self.get_scale_notes(key, scale_type)
        if not scale:
            return False
        # 属七
        if '7' in chord and 'maj7' not in chord and 'm7' not in chord:
            return chord_root == scale[4]
        # 导七
        if 'dim7' in chord or 'm7b5' in chord:
            return chord_root == scale[6]
        return False


music_theory = MusicTheory()
