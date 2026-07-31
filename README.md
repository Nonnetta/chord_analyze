# music-analyze-v2

音频转和弦 / 节拍 / 歌词分析工具。输入音频文件，输出包含小节（Bar）、节拍（Beat）、和弦（Chord）、逐字歌词（Lyrics）的结构化 JSON。

## 架构

```
music_analyze_v2/
├── config.yaml                  # 配置（模型路径、设备、API 参数）
├── pyproject.toml               # Python 包配置
├── src/music_analyze/
│   ├── core/
│   │   ├── beat.py              # 节拍检测（beat_this, ISMIR 2024）
│   │   ├── chord.py             # 和弦检测（Chordino）+ 调性分析
│   │   ├── lyrics.py            # 歌词识别（Fun-ASR-Nano, 带字级时间戳）
│   │   └── merge.py             # 合并三者 → 统一 JSON
│   ├── theory/scales.py         # 乐理模块（调性检测、和弦构成音）
│   ├── api/server.py            # Flask Web API（上传 → 分析 → 可视化）
│   ├── cli.py                   # 命令行入口
│   └── utils.py                 # 配置加载等工具
├── frontend/                    # 可视化页面（播放逐字高亮）
└── tests/                       # 单元测试
```

## 快速开始

```bash
# 安装依赖（Python 3.11+）
pip install numpy librosa soundfile pydub pyyaml flask flask-cors chord-extractor
pip install beat-this
pip install funasr

# 安装本包
pip install -e .
```

### CLI 单次分析

```bash
music-analyze test_audio/01_ggx.mp3 --no-cleanup
# 或 PYTHONPATH=src python -m music_analyze.cli test_audio/01_ggx.mp3
```

### Web 服务（推荐）

```bash
PYTHONPATH=src python -m music_analyze.api.server
```

浏览器打开 `http://<服务器IP>:5004`：
1. 选择音频文件上传
2. 等待后端分析（节拍 → 和弦 → 歌词）
3. 结果渲染后播放音频，逐字歌词 / 小节 / 节拍同步高亮

## 输出 JSON 结构

```json
{
  "metadata": { "name": "...", "bpm": 88.2, "key": "D（59%概率）", "time_signature": "4/4" },
  "bars": [
    {
      "start_time": 0.14,
      "end_time": 2.84,
      "beats": [ { "beat": 1, "time": 0.14, "chord": "G" }, ... ],
      "lyrics": [ { "text": "该", "time": 22.63, "rel_pos": 0.25, "type": "normal" }, ... ]
    }
  ]
}
```

- `bars`：小节，由节拍骨架切分
- `beats[].chord`：和弦区间映射到拍
- `lyrics[].time`：字级绝对时间戳（秒），`rel_pos` 为小节内相对位置

## 模型说明

| 模型 | 用途 | 来源 |
|------|------|------|
| beat_this `final0` | 节拍/下拍检测 | [CPJKU/beat_this](https://github.com/CPJKU/beat_this) |
| Fun-ASR-Nano-2512 | 歌词识别（字级时间戳） | [FunAudioLLM/Fun-ASR-Nano-2512](https://huggingface.co/FunAudioLLM/Fun-ASR-Nano-2512) |
| fsmn-vad | 语音活动检测（分段） | FunASR 内置 |

模型文件较大（beat_this ~78MB，Fun-ASR-Nano ~2GB），**不纳入 git**，请单独下载放入 `model/` 目录或通过 `config.yaml` 指定路径。

## 配置

见 [config.yaml](config.yaml)：
- `asr.model`：FunASR 模型名或本地路径
- `asr.device`：cuda / cpu
- `beat.model`：beat_this 模型
- `api.*`：Web 服务参数

## 时间戳说明

- **歌词**：使用 FunASR `timestamps` 字段（字符级、绝对时间、秒）。不要使用 `ctc_timestamps`（VAD 段内相对时间，未加偏移）。
- **节拍**：beat_this 返回 beats + downbeats，通过 downbeat 推导每拍序号。

## License

MIT
