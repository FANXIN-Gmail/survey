# Survey

[浏览论文笔记](https://fanxin-gmail.github.io/survey/)

按年份、会议和专题浏览。点击专题可阅读笔记，点击论文题名可打开正式论文页。序号链接可定位到单条笔记。专题页支持检索，已有单会笔记 PDF 的页面提供 PDF 入口。

- [AAAI 2026 · 推测解码](https://fanxin-gmail.github.io/survey/2026/aaai/speculative-decoding/)
- [2026 年 · 推测解码汇总](https://fanxin-gmail.github.io/survey/2026/speculative-decoding/)

网站只展示已整理的论文笔记。根据摘要补写的已归档笔记保留“据摘要整理”标记。待整理清单和筛选概括仅保存在本地。

## 维护与发布

GitHub Pages 从 `main` 分支的 `/docs` 目录发布。网页是静态 HTML，正文和站内导航无需 JavaScript 即可使用。

`notes.json` 存放可公开的题名、笔记、状态、条目标记和官方链接。只有推测解码专题保留标签，其他专题的笔记只展示题名和正文。`docs/` 只存放网页、样式、交互脚本、网站图标及通过核验的单会笔记 PDF。论文原文不进入仓库。

笔记正文默认使用正体、常规字重，不保留粘贴文本中的粗体、斜体或颜色。每个英文单词的首字母大写，保留其余字母的大小写，例如 Pretrained Drafter、N-Gram 和 MoE。题名、标签及链接保持原样。维护清单和 PDF 时使用同样的格式。网站同步时会自动整理正文，构建检查会核对公开数据。

### 在本地论文归档中更新

归档按 `<会议> <年份>/<专题>/README.md` 排列，网站仓库与会议目录同级。同步时按题名将笔记与同一专题 `Reviewed Papers/` 中的原文逐一匹配。只有匹配成功的笔记才会进入公开数据、会议页和年度汇总。没有已整理笔记的专题不生成页面或导航入口。

在专题清单中维护笔记和本会 PDF，然后在本仓库运行以下命令。导入需要 Python 3.10+、pypdf 和 Poppler 的 pdftotext。ACL 2026 推测解码的旧笔记直接从专题 PDF 提取。

```sh
python3 scripts/build.py --sync
python3 scripts/build.py --check
node --check docs/site.js
git diff --stat
```

逐项查看修改及新增文件。只提交公开数据、对应网页和已核验笔记。推送到 main 后运行 `python3 scripts/verify.py`，按文件逐一对比线上内容。若删除或更名，检查提示中列出的旧页面和旧笔记，确认来源后在同一提交中处理。

### 仅用公开仓库预览

```sh
python3 scripts/build.py --check
python3 -m http.server 8765 --bind 127.0.0.1 --directory docs
```

浏览器访问 [本地首页](http://127.0.0.1:8765/)。从已有公开数据重新生成页面可运行 `python3 scripts/build.py`。无需原始论文归档。
