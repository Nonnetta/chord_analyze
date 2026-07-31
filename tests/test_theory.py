"""
乐理模块单元测试
"""

import pytest
from music_analyze.theory import MusicTheory


@pytest.fixture
def theory():
    return MusicTheory()


class TestNoteBasics:
    def test_chromatic_index(self, theory):
        assert theory.get_chromatic_index('C') == 0
        assert theory.get_chromatic_index('A') == 9
        assert theory.get_chromatic_index('G#') == 8

    def test_normalize_note(self, theory):
        assert theory.normalize_note('Db', prefer_sharp=True) == 'C#'
        assert theory.normalize_note('C#', prefer_sharp=False) == 'Db'

    def test_interval(self, theory):
        assert theory.get_interval('C', 'G') == 7   # 完全五度
        assert theory.get_interval('C', 'E') == 4   # 大三度

    def test_note_frequency(self, theory):
        assert theory.get_note_frequency('C') == pytest.approx(261.63, 0.01)
        assert theory.get_note_frequency('A') == pytest.approx(440.0, 0.01)


class TestScale:
    def test_c_major_scale(self, theory):
        scale = theory.get_scale_notes('C', 'major')
        assert scale == ['C', 'D', 'E', 'F', 'G', 'A', 'B', 'C']

    def test_a_minor_scale(self, theory):
        scale = theory.get_scale_notes('A', 'minor')
        assert scale == ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'A']


class TestChordNotes:
    def test_c_major(self, theory):
        assert set(theory.get_chord_notes('C')) == {'C', 'E', 'G'}

    def test_am_minor(self, theory):
        assert set(theory.get_chord_notes('Am')) == {'A', 'C', 'E'}

    def test_g7(self, theory):
        notes = theory.get_chord_notes('G7')
        assert 'F' in notes  # 小七度

    def test_n_chord(self, theory):
        assert theory.get_chord_notes('N') == []

    def test_dim_chord(self, theory):
        notes = theory.get_chord_notes('Bdim')
        assert 'B' in notes
        assert 'D' in notes
        assert 'F' in notes


class TestKeyDetection:
    def test_c_major_detection(self, theory):
        chords = ['C', 'F', 'G', 'C', 'Am', 'Dm', 'G', 'C']
        key, conf = theory.analyze_key_from_chords(chords)
        assert key in ('C', 'Am')
        assert 0 <= conf <= 100

    def test_empty_chords(self, theory):
        key, conf = theory.analyze_key_from_chords([])
        assert key is None
        assert conf == 0

    def test_all_n_chords(self, theory):
        key, conf = theory.analyze_key_from_chords(['N', 'N', 'N'])
        assert key is None
        assert conf == 0

    def test_confidence_range(self, theory):
        """置信度不应超过100%"""
        chords = ['C', 'C', 'C', 'C', 'C']
        key, conf = theory.analyze_key_from_chords(chords)
        assert 0 <= conf <= 100


class TestDiatonic:
    def test_diatonic_c_major(self, theory):
        assert theory._is_diatonic_chord('C', 'C', 'major') is True
        assert theory._is_diatonic_chord('F', 'C', 'major') is True
        assert theory._is_diatonic_chord('F#', 'C', 'major') is False

    def test_diatonic_am_minor(self, theory):
        assert theory._is_diatonic_chord('Am', 'A', 'minor') is True
        assert theory._is_diatonic_chord('E', 'A', 'minor') is True  # V in harmonic minor context
