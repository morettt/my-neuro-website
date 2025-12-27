# 文档系统使用说明

## 安装依赖

文档系统需要 `markdown` 库来渲染 Markdown 文件。请先安装：

```bash
pip install markdown
```

## 如何添加新文档

### 1. 创建 Markdown 文件

在 `docs/` 文件夹中创建一个新的 `.md` 文件，例如 `my-tutorial.md`：

```markdown
# 我的教程标题

这是教程的简介部分。

## 第一部分

教程内容...

## 第二部分

更多内容...
```

### 2. 更新文档列表

编辑 `docs/tutorials.json` 文件，添加新文档的信息：

```json
{
  "tutorials": [
    {
      "id": "my-tutorial",
      "title": "我的教程标题",
      "author": "作者名字",
      "date": "2025-01-15"
    }
  ]
}
```

**字段说明：**

- `id`：文件名（不带 .md 后缀）
- `title`：显示在页面上的标题
- `author`：作者名字
- `date`：发布日期

### 3. 刷新页面

保存后，直接访问 `http://localhost:5001/tutorials` 即可看到新文档！

## Markdown 支持的功能

### 标题

```markdown
# 一级标题
## 二级标题
### 三级标题
```

### 列表

```markdown
- 无序列表项 1
- 无序列表项 2

1. 有序列表项 1
2. 有序列表项 2
```

### 代码块

````markdown
```python
def hello():
    print("Hello World")
```
````

### 表格

```markdown
| 列1 | 列2 | 列3 |
|-----|-----|-----|
| A   | B   | C   |
| D   | E   | F   |
```

### 链接和图片

```markdown
[链接文字](https://example.com)
![图片描述](image-url.jpg)
```

### 强调

```markdown
**加粗文字**
*斜体文字*
```

## 目录结构

```
docs/
  ├── README.md              # 使用说明（本文件）
  ├── tutorials.json         # 文档列表配置
  ├── getting-started.md     # 示例文档1
  ├── api-guide.md           # 示例文档2
  └── faq.md                 # 示例文档3
```

## 常见问题

### Q: 修改文档后没有更新？

A: 确保保存了文件，然后刷新浏览器（可能需要硬刷新：Ctrl+F5）

### Q: Markdown 没有正确渲染？

A: 确保已安装 `markdown` 库：`pip install markdown`

### Q: 如何删除文档？

A:
1. 删除 `docs/` 文件夹中对应的 `.md` 文件
2. 从 `tutorials.json` 中删除对应的配置项

### Q: 如何在文档中添加图片？

A: 有两种方式：

**方式1：使用本地图片（推荐）**

1. 将图片放到 `docs/img/` 文件夹
2. 在 Markdown 中引用：
```markdown
![图片描述](/img/your-image.png)
```

**方式2：使用外部图片链接**

直接使用完整的 URL：
```markdown
![图片描述](https://example.com/image.png)
```

**注意：** 不要使用相对路径如 `image.png`，要用 `/img/xxx.png` 这样的绝对路径！

---

**祝您使用愉快！** 如有问题，欢迎通过肥牛客服咨询。
