# 第三方组件声明

本程序（MIT 许可，见 [LICENSE](LICENSE)）打包了以下第三方组件。
它们各自的许可条款如下，与本程序的 MIT 许可**并存**。

---

## PySide6 / Qt

- **组件**：PySide6（Qt for Python），含 Qt 6 运行时库
- **许可**：GNU Lesser General Public License v3.0（LGPL-3.0）
- **官网**：<https://www.qt.io/licensing>
- **LGPL 全文**：<https://www.gnu.org/licenses/lgpl-3.0.html>

**本程序如何满足 LGPL 要求：**

LGPL-3.0 允许闭源软件动态链接使用 Qt，前提是用户能够替换 Qt 库本身。
本程序的做法是：

1. 采用 PyInstaller 的**文件夹模式**（onedir）打包，不是单文件模式
2. Qt 的 DLL 全部以独立文件形式放在安装目录的 `_internal\PySide6\` 下
3. 用户可以把这些 DLL 替换成自己编译的、接口兼容的版本

因此用户可以自由替换 Qt 库，符合 LGPL-3.0 第 4 条「组合程序」的要求。

**如果需要修改后的 Qt 源码**：Qt 的源码可从 <https://download.qt.io/official_releases/qt/> 获取，
PySide6 的源码可从 <https://code.qt.io/cgit/pyside/pyside-setup.git/> 获取。

---

## pywin32

- **组件**：pywin32（Python for Windows Extensions）
- **许可**：MIT License / Python Software Foundation License
- **仓库**：<https://github.com/mhammond/pywin32>

---

## Python

- **组件**：CPython 运行时（`python313.dll` 等）
- **许可**：Python Software Foundation License
- **官网**：<https://www.python.org/>

---

## PyInstaller

- **组件**：PyInstaller（打包工具，**不会**出现在最终产物里，仅构建时使用）
- **许可**：GPL-2.0 附带 bootloader 例外条款
- **说明**：该例外条款明确允许用 PyInstaller 打包的应用程序以任何许可分发，
  包括闭源商业软件。本程序的 MIT 许可不受影响。
- **官网**：<https://pyinstaller.org/>

---

## Inno Setup

- **组件**：Inno Setup（安装包制作工具，仅构建时使用）
- **许可**：允许自由使用，包括商业用途；仅要求不与其他安装器竞争
- **官网**：<https://jrsoftware.org/isinfo.php>
