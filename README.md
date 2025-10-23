# EVE边境材料计算器

一个简单易用的EVE边境材料生产计算工具。

## 下载和使用

1. 点击右侧 "Releases" 下载最新版本
2. 解压zip文件
3. 双击运行 "EVE边境材料计算器.exe"
4. 确保 recipes.csv 文件与exe在同一文件夹

## 功能特点

- 计算材料生产需求
- 支持多种生产策略
- 中文界面
- 数据文件独立，方便更新

## 开发者信息

源代码使用Python编写，如需修改请安装：
- Python 3.6+
- 依赖：chardet

打包命令：
```bash
pyinstaller --onefile --console --name "EVE边境材料计算器" eve_calculator.py