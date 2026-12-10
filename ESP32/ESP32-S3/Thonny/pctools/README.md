# pctools — 只在本机运行的辅助工具

**这里的东西一律不要上传到板子。** 尤其是 `tft_preview/hostsim/` 里的
`machine.py` / `framebuf.py` / `micropython.py`：它们故意与 MicroPython 固件的内建模块同名，
用途是在 PC 上替身。传上去会**遮蔽真正的内建模块**，板子会表现得像坏了。

上板文件只在上层两个文件夹里：`demo4_TFT/` 和 `demo5_ident/`。

## 目录

```
pctools/
├── tft_preview/          ← demo4_TFT 的宿主预演
│   ├── preview.py        ← 逐帧跑 demo4 的脚本，输出 BMP + 15 项断言
│   ├── hostsim/          ← framebuf / machine / micropython 替身
│   └── preview/          ← 输出图（t1..t5, main）
└── ident_build/          ← demo5_ident 的数据生成器
    ├── make_glyphs.py    ← 文字条带（竖版 / --wide 横版）
    ├── make_emblem.py    ← 鹰徽分层点阵
    └── _src/eagle.jpg    ← 原始设计稿（生成器的输入，务必留着）
```

## 常用命令

```bash
# 预演 demo4：15 项像素断言 + 出图
python pctools/tft_preview/preview.py

# 重新生成 demo5 的字形（改文案后）
python pctools/ident_build/make_glyphs.py

# 重新生成 demo5 的鹰徽（改尺寸/阈值后）
python pctools/ident_build/make_emblem.py --width 110

# 生成 16:9 横版那一套（写到视频工程）
python pctools/ident_build/make_glyphs.py --wide
python pctools/ident_build/make_emblem.py --width 144 \
       --out "E:/Users/lu/Videos/readant-ident/emblem_shape_wide.py"
```

默认输出路径已经指向 `demo5_ident/`，不用手动指定。

## 依赖

- **ffmpeg**（两个生成器都靠它的 `drawtext` 栅格化字形/徽标）
- Python 3 标准库

生成器的临时文件写在**系统 temp**（`%TEMP%/mcu_ident_glyph`），不会在项目里留下字体副本。

## 为什么生成器不在上板项目里

生成器的输出被两边共用（板子用 110px 的字形与徽标，视频用大一号的），
所以只保留一份放在这里；`--out` 决定写给谁。放在上板项目里会导致一个隐患：
上传整个文件夹时把 PC 工具也带上去。
