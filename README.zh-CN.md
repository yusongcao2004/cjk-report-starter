# CJK report starter

[English](README.md) · 简体中文 · [Deutsch](README.de.md)

我用一个简短的折纸实验来演示一个段落是怎么跑到 PDF 错误页面上的。即使两页都还能放进 A4，我也想知道是哪一页变了。

## 构建并检查示例

我在 macOS 上从仓库根目录运行这些命令。我测试时用的是 Python 3.9.6、ReportLab 4.5.1、PyMuPDF 1.26.5 和系统字体 STHeiti Light。如果这些包装在虚拟环境里，我会把 `PYTHON` 设成那个环境的 Python 可执行文件。

```sh
python_bin=${PYTHON:-/usr/bin/python3}
"$python_bin" -B build_report.py sample.md expected.pdf
"$python_bin" -B check_export.py sample.md expected.pdf
```

第一条命令生成两页纵向 A4，并且只在导出成功后才替换输出文件。第二条检查页面尺寸、嵌入字体、每页上的文字，以及印出的链接文字上方的链接。检查失败时会带错误退出，并说明发现了什么。

我不把 PDF 和字体文件放进仓库。要换用本地另一个 TrueType 字体，我用 `--font` 传入它的路径。[字体选择和字形覆盖](font-check.md)

## 运行测试

```sh
tests/run.sh
```

我用 `PYTHON` 选择别的测试解释器，用 `CJK_FONT` 选择字体文件。源文件检查只需要 Python 3.9 或更高版本。如果缺少 PDF 相关的包或字体文件，测试汇总会说明跳过了哪些检查。

在 `fixtures/wrong-page.md` 里，我故意把第二个标题放在分页符之前。源文件检查会指出第 1 页。在另一个测试里，我把一个段落移到分页符另一侧，构建 PDF，再和原始示例对比。两个版本都是两页，包含的句子也相同。检查器会报告第 1 页上的文字从哪里开始不同。

我按阅读顺序比较文字，并忽略空白。我会查看渲染出来的页面，找缺笔画、细微重叠和别扭的行尾。中文示例我在 macOS 上测试过。[源文件格式和视觉检查](two-page-layout.md)
