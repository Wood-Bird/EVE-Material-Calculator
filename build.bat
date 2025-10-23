@echo off
chcp 65001 > nul
echo 正在打包EVE边境材料计算系统...

pyinstaller --onefile --console --name "EVE边境材料计算器" eve_calculator.py

echo.
echo 打包完成！
echo 请将 recipes.csv 文件复制到 dist 文件夹中
echo.
pause