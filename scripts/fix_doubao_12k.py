#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
豆包（助手）端 12 kHz 黑直线修复。
症状：豆包轨频谱在约 12 kHz 处出现断开的黑色缺口/黑直线，12 kHz 以上出现发亮的镜像带。
处理：零相位 FIR 低通 —— <=10.8 kHz 直通；10.8~12.0 kHz 半余弦滚降；>=12.0 kHz 完全截止。
      firwin2, 8193 taps；fftconvolve(mode='same')；每个声道分别处理；保持采样率/位深/帧数不变。

用法:
  python scripts/fix_doubao_12k.py --input 豆包原始.wav
  python scripts/fix_doubao_12k.py --input 豆包原始.wav --output 输出.wav
  python scripts/fix_doubao_12k.py --input 豆包原始.wav --detect-only

依赖: numpy, scipy（pip install -r requirements.txt）；输入需为 48 kHz / 16 bit PCM WAV（否则先用
full-duplex-audio-to-wav 仓库标准化）。
"""
import argparse
import json
import os
import sys
import wave

import numpy as np
from scipy import signal

TAPS = 8193
PASS_HZ = 10800.0
STOP_HZ = 12000.0


def die(msg, code=2):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(code)


def read_wav(path):
    with wave.open(path, "rb") as w:
        sr, ch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        raw = w.readframes(n)
    if sw != 2:
        die("只支持 16 bit PCM WAV，请先用全双工转 WAV 工具标准化: " + path)
    if sr != 48000:
        die("采样率必须是 48000 Hz，当前 %d Hz，请先标准化: %s" % (sr, path))
    x = np.frombuffer(raw, dtype="<i2").reshape(-1, ch).astype(np.float64)
    return sr, ch, x


def band_powers(x_ch0, sr):
    f, P = signal.welch(x_ch0, fs=sr, nperseg=1 << 15, noverlap=1 << 14, window="hann")

    def bp(lo, hi):
        return float(P[(f >= lo) & (f < hi)].mean())

    d = lambda v: round(10.0 * np.log10(max(v, 1e-20)), 1)
    p10 = bp(10000, 10800)
    p12 = bp(11500, 12200)
    p13 = bp(13000, 18000)
    p18 = bp(18000, 24000)
    return {
        "10-10.8_kHz_dB": d(p10),
        "11.5-12.2_kHz_dB": d(p12),
        "13-18_kHz_dB": d(p13),
        "18-24_kHz_dB": d(p18),
        "notch_11.5-12.2_vs_10-10.8_dB": round(10 * np.log10(max(p12, 1e-20) / max(p10, 1e-20)), 1),
        "mirror_13-18_vs_10-10.8_dB": round(10 * np.log10(max(p13, 1e-20) / max(p10, 1e-20)), 1),
    }


def wav_stats(x):
    a = x.astype(np.float64)
    return {
        "rms": round(float(np.sqrt(np.mean(a ** 2))), 1),
        "peak": int(np.abs(x).max()),
        "clip_samples": int((np.abs(x.astype(np.int32)) >= 32760).sum()),
    }


def main():
    ap = argparse.ArgumentParser(description="豆包端 12k 黑直线修复（零相位 FIR 低通 <=10.8k 通 / 10.8-12k 滚降 / >=12k 截止）")
    ap.add_argument("--input", required=True, help="待修复的豆包轨 WAV（48kHz/16bit PCM）")
    ap.add_argument("--output", default="", help="输出 WAV 路径（默认：输入同目录 <原名>_去12k黑线_48k16bit.wav）")
    ap.add_argument("--detect-only", action="store_true", help="只诊断，不写输出文件")
    args = ap.parse_args()

    inp = os.path.abspath(args.input)
    if not os.path.isfile(inp):
        die("输入文件不存在: " + inp)
    sr, ch, x = read_wav(inp)
    before = band_powers(x[:, 0], sr)
    suspected = (before["notch_11.5-12.2_vs_10-10.8_dB"] <= -10.0 and
                 before["mirror_13-18_vs_10-10.8_dB"] >= -20.0)
    report = {
        "input": inp, "sample_rate": sr, "channels": ch, "frames": len(x),
        "duration_s": round(len(x) / sr, 3),
        "input_stats": wav_stats(x), "before": before,
        "suspected_12k_blackline": bool(suspected),
    }
    if not suspected:
        report["hint"] = ("指标未命中典型 12k 黑直线特征（缺口与镜像同时明显）。若肉眼/截图确认仍有 12k 黑线，"
                          "可去掉 --detect-only 直接执行修复；若已修复过则无需处理。")
    if args.detect_only:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return

    # 零相位 FIR 低通：<=10.8k 直通，10.8→12.0k 半余弦降到 0，>=12.0k 截止
    freqs = np.linspace(0.0, sr / 2.0, 40001)
    gain = np.ones_like(freqs)
    m = (freqs > PASS_HZ) & (freqs < STOP_HZ)
    gain[m] = 0.5 * (1.0 + np.cos(np.pi * (freqs[m] - PASS_HZ) / (STOP_HZ - PASS_HZ)))
    gain[freqs >= STOP_HZ] = 0.0
    taps = signal.firwin2(TAPS, freqs, gain, fs=sr)

    y = np.empty_like(x)
    for c in range(ch):
        y[:, c] = signal.fftconvolve(x[:, c], taps, mode="same")
    yi = np.clip(np.round(y), -32768, 32767).astype("<i2")

    if args.output:
        out = os.path.abspath(args.output)
    else:
        stem = os.path.splitext(os.path.basename(inp))[0]
        out = os.path.join(os.path.dirname(inp), stem + "_去12k黑线_48k16bit.wav")
    with wave.open(out, "wb") as wo:
        wo.setnchannels(ch); wo.setsampwidth(2); wo.setframerate(sr)
        wo.writeframes(yi.tobytes())

    y2 = yi.astype(np.float64)
    after = band_powers(y2[:, 0], sr)
    report.update({
        "output": out, "frames_unchanged": int(yi.shape[0]) == len(x),
        "output_stats": wav_stats(yi), "after": after,
        "filter": {"type": "zero-phase FIR low-pass (firwin2)", "taps": TAPS,
                   "pass_hz": PASS_HZ, "stop_hz": STOP_HZ, "resample": False},
    })
    report["ok"] = bool(
        int(yi.shape[0]) == len(x) and
        report["output_stats"]["clip_samples"] == 0 and
        after["13-18_kHz_dB"] <= before["13-18_kHz_dB"] - 6.0
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["ok"]:
        sys.exit(4)


if __name__ == "__main__":
    main()