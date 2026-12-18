# 豆包（助手）端 12k 黑直线修复

针对全双工录音里 **豆包（助手）侧声轨** 的典型缺陷：频谱在约 **12 kHz** 处出现一条断开式的黑色缺口/黑直线，且 12 kHz 以上出现一片发亮的镜像带（通常由网络波动/中断、设备采样时钟问题导致）。本仓库是一个可反复执行的命令行工具：自动诊断 → 按固定 SOP 修复 → 输出符合项目规范的 48 kHz / 16 bit PCM WAV，并给出修复前后频谱指标。

## 症状自查（给员工看）

- 豆包声轨的频谱图在 **12 kHz 附近有一条黑线/黑色缺口**，线上下断成两截；
- 12 kHz 以上不是自然衰减，而是出现一圈**发亮的“镜像”亮带**（到 18 kHz 甚至更高）；
- 听感不一定明显，但频谱/质检会打回。

若人声轨在 15–20 kHz 有贯穿线，请用另一仓库：<https://github.com/1452238214/voice-16k-bandstop-fix>。

## 处理原理（给 AI / 技术同学看）

- **零相位 FIR 低通**：`scipy.signal.firwin2`，**8193 taps**
  - ≤ 10.8 kHz：直通（增益 1）
  - 10.8 → 12.0 kHz：半余弦平滑降到 0
  - ≥ 12.0 kHz：完全截止（增益 0）
- 用 `fftconvolve(..., mode='same')` 处理，每个声道分别滤波；
- 保持原采样率、位深、声道数、帧数不变；只做 `round` + `int16` 限幅；
- 不做重采样、不降噪、不修改人声轨。

> ⚠️ 不要用 Audacity 的 12k、24 dB/oct 低通代替：实测 13 kHz 以上仍会残留亮带。Audacity 仅可作近似（Low-pass 10800 Hz 24 dB/oct），正式交付请用本脚本。

## 环境要求

- Python 3.9+
- `pip install -r requirements.txt`（numpy、scipy）
- 输入必须是 **48 kHz / 16 bit PCM WAV**。若原始文件是 m4a/mp4/44.1k/其他格式，请先用：
  <https://github.com/1452238214/full-duplex-audio-to-wav> 转换成标准 WAV。

## 快速开始

```bash
pip install -r requirements.txt

# 只看诊断，不改文件
python scripts/fix_doubao_12k.py --input "豆包轨.wav" --detect-only

# 直接修复（默认输出到输入同目录：<原名>_去12k黑线_48k16bit.wav）
python scripts/fix_doubao_12k.py --input "豆包轨.wav"

# 指定输出路径
python scripts/fix_doubao_12k.py --input "豆包轨.wav" --output "豆包轨_修复.wav"
```

脚本会打印 JSON 报告，关键字段：
`before` / `after`（各频段功率 dB、缺口值与镜像值）、`suspected_12k_blackline`、`frames_unchanged`、`output_stats`（rms/peak/clip_samples）、`ok`。

### 诊断判据（参考）

- `notch_11.5-12.2_vs_10-10.8_dB ≤ -10 dB`（11.5–12.2k 相对 10–10.8k 明显凹陷）
- 且 `mirror_13-18_vs_10-10.8_dB ≥ -20 dB`（13–18k 有显著镜像能量）

两条同时满足 → `suspected_12k_blackline = true`。修复后应看到 13–18k 降到约 -55 dB（量化底噪），`ok = true`。

### 实测样例（供验收参考）

| 指标 | 修复前 | 修复后 |
|---|---|---|
| 10–10.8 kHz | 10.8 dB | 10.8 dB（不变） |
| 11.5–12.2 kHz | −12.6 dB | −27.0 dB |
| 13–18 kHz | +6.6 dB | −56.0 dB |
| 18–24 kHz | −6.8 dB | −55.9 dB |
| RMS / Peak / 削波 | 4775.1 / 30405 / 0 | 4772.5 / 30317 / 0 |
| 帧数 | 11700224 | 11700224（不变） |

## 仓库结构

```
README.md
SKILL.md          # 给 AI（豆包工作）看的操作说明；员工不用读
scripts/fix_doubao_12k.py
requirements.txt
LICENSE
```

## 常见问题

- **检测 `suspected_12k_blackline=false` 还需要修吗？** 如果肉眼看到 12k 黑线仍存在，可直接运行（不带 `--detect-only`）强制修复；如果已经修过（13k 以上已是 −55 dB 底噪），不需要重复处理。
- **修复后 12k 以上完全没能量，符合规范吗？** 助手侧要求底线 ≥12 kHz 且 12k 以下满能量、频谱自然衰减；合格品基准 12k 以上能量同样为 0，处理后的自然滚降（10.8→12k）是通过口径。
- **输出有削波怎么办？** 脚本会报 `clip_samples`；若 >0，请把报告发给管理员，不要自行加增益或重采样。

## License

MIT
