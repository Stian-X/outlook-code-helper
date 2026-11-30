# -*- coding: utf-8 -*-
"""应用内的使用说明窗口（不打开外部文件）。"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTextBrowser,
                               QPushButton, QLabel)

HTML = r"""
<style>
  body { font-family:'Microsoft YaHei UI'; font-size:13px; color:#374151; }
  h2 { font-size:15px; color:#111318; margin-top:18px; margin-bottom:6px; }
  h3 { font-size:13px; color:#111318; margin-top:12px; margin-bottom:4px; }
  p  { margin:4px 0; line-height:1.6; }
  li { margin:3px 0; line-height:1.6; }
  code { background:#F2F4F8; color:#3E5BE0; padding:1px 4px; }
  .muted { color:#8A8F98; }
</style>

<h2>它怎么工作</h2>
<p>每 3 秒看一眼本机 Outlook 的收件箱 → 认出邮件里的验证码 → 在屏幕右下角浮一张卡片 →
<b>点一下卡片，验证码就进剪贴板</b>，直接 Ctrl+V 粘贴。点右上角 × 是关掉，不复制。</p>

<h2>三个前提</h2>
<ul>
<li><b>必须用经典版 Outlook</b>（标题栏显示"收件箱 - 你的邮箱 - Outlook"）。
新版 Outlook 没有读取接口，程序读不到。经典版不用你手动开，程序会自己拉起来。</li>
<li>Outlook 里要已经登录好你的邮箱账号。</li>
<li>首次使用需要点一次「授权并修复」（会弹 UAC），让程序能读邮件正文。</li>
</ul>

<h2>日常操作</h2>
<p>程序常驻托盘（蓝底信封图标），右键菜单里有：</p>
<ul>
<li><b>历史记录</b> —— 收过的验证码都在，点任意一行也能复制</li>
<li><b>立即检查</b> —— 不想等 3 秒就点它</li>
<li><b>暂停接收</b> —— 临时不想被打扰</li>
<li><b>开机自启</b> —— 勾选后开机自动在后台运行</li>
<li><b>显示测试卡片</b> —— 看下卡片长什么样</li>
<li><b>退出</b></li>
</ul>

<h2>常见问题</h2>
<h3>来验证码了但没弹</h3>
<p>只对「识别出验证码」的邮件弹。另外检查它是不是进了<b>垃圾邮件</b>文件夹——
程序只读收件箱。刚启动时程序把已有旧邮件当成已读，之后的才会弹。</p>

<h3>提示「读取被拦截」</h3>
<p>那个安全授权失效了（可能被杀毒软件或域策略重置）。点「授权并修复」重来一次即可。</p>

<h3>杀毒软件报毒 / 拦住了安装</h3>
<p>本程序没有代码签名，而且是 PyInstaller 打包的，杀软<b>很可能会误报</b>
（常见提示：「修改关键程序 DLL 文件」「修改系统运行的重要文件」「未知发布者」）。
这几乎所有同类小工具都是这样，不是你的电脑有病毒。</p>
<p>处理办法：把安装包和安装目录加进杀软的白名单。<br>
· 360 / 腾讯管家：<b>信任区 → 添加信任</b>，选安装包和安装目录<br>
· Windows Defender：管理员 PowerShell 执行下面这行<br>
<code>Set-MpPreference -ExclusionPath "$env:LOCALAPPDATA\Programs\CodeHelper"</code></p>
<p>安装时如果 SmartScreen 弹蓝色的「Windows 已保护你的电脑」，
点<b>更多信息 → 仍要运行</b>。</p>

<h3>认不出验证码</h3>
<p>支持 4/6/7/8 位纯数字，以及 <code>123-456</code>、<code>123 456</code> 这类写法。
不支持字母验证码（如 4KF2Z），也不支持把验证码做成图片的邮件。
网址里的数字、订单号、运单号、年份、电话号码会被主动排除。</p>

<h3>会不会影响我玩游戏</h3>
<p>不会抢焦点、不会切窗口。卡片是置顶浮层，15 秒自己消失，鼠标停上去不消失。
唯一影响：卡片所在的那一小块（右下角约 400×200）出现时会吃掉点击。</p>

<h2>关于安全</h2>
<p class="muted">「授权并修复」做的事：在
<code>HKCU\\Software\\Policies\\Microsoft\\Office\\16.0\\Outlook\\Security</code>
写入一组 <code>PromptOOM*</code> 策略，把「程序访问 Outlook」从"弹窗询问"改成"自动批准"。</p>
<p class="muted">这会让本机程序（含本程序）在不弹提示的情况下读取 Outlook 数据，
是拿一点安全性换可用性。想还原：删掉上面那个 <code>Security</code> 子键，重启 Outlook。</p>
<p class="muted">除这组键之外，本程序不写任何其它注册表、不装任何服务或驱动、
不联网、不上传任何东西。读取范围只有收件箱。
详细说明见仓库里的 <code>SECURITY.md</code>。</p>
"""


class HelpDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("使用说明")
        self.resize(680, 640)
        self.setStyleSheet("""
            QDialog { background:#FFFFFF; }
            QTextBrowser { border:none; background:#FFFFFF; }
            QPushButton {
                background:#FFFFFF; border:1px solid #DDE1E7; border-radius:8px;
                padding:8px 18px; color:#374151; font-size:13px;
            }
            QPushButton:hover { background:#F2F4F8; }
        """)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 18, 24, 18)
        lay.setSpacing(12)

        browser = QTextBrowser()
        browser.setHtml(HTML)
        browser.setOpenExternalLinks(False)
        lay.addWidget(browser, 1)

        foot = QHBoxLayout()
        foot.addStretch(1)
        btn = QPushButton("知道了")
        btn.clicked.connect(self.accept)
        foot.addWidget(btn)
        lay.addLayout(foot)
