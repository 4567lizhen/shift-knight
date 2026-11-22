# 把剪贴板里的 API 钥匙存进 Windows 用户环境变量。
# 用法：先在网站上点钥匙旁边的「复制」，再双击对应的 .cmd（比如 save-pixellab-key.cmd）。
# 钥匙不显示、不写进任何文件；存好后清空剪贴板。
param(
  [string]$Name = 'PIXELLAB_API_KEY',
  [string]$Prefix = 'pixl_',
  [switch]$DryRun,       # 只检查，不保存、不清剪贴板
  [string]$Report = ''   # 自动测试用：结果写进这个文件，不弹窗
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms

function Finish([string]$text, [bool]$ok) {
  if ($Report) {
    [IO.File]::WriteAllText($Report, $text, (New-Object Text.UTF8Encoding $false))
  } else {
    $icon = if ($ok) { 'Information' } else { 'Warning' }
    [void][System.Windows.Forms.MessageBox]::Show($text, "Shift Knight - $Name", 'OK', $icon)
  }
  exit ([int](-not $ok))
}

# Claude 桌面版是打包应用：从它里面启动的程序改用户环境变量，只改到它自己的私有副本，系统看不到。
function Test-InsidePackage {
  $sig = '[DllImport("kernel32.dll", CharSet = CharSet.Unicode)] public static extern int GetCurrentPackageFullName(ref int length, System.Text.StringBuilder name);'
  $api = Add-Type -MemberDefinition $sig -Name PackageProbe -Namespace ShiftKnight -PassThru
  $len = 0
  return ($api::GetCurrentPackageFullName([ref]$len, $null) -ne 15700)   # 15700 = 不在任何应用包里
}

try {
  $test = $env:SK_SAVEKEY_TEST   # 自动测试用：有它就不碰剪贴板
  $value = ''
  if ($test) { $value = $test }
  elseif ([System.Windows.Forms.Clipboard]::ContainsText()) { $value = [System.Windows.Forms.Clipboard]::GetText() }
  $value = $value.Trim()

  if (-not $value) {
    Finish "剪贴板是空的。`n先在网站上点钥匙右边的复制图标，再双击一次。" $false
  }
  if ($value -notmatch ('^' + [regex]::Escape($Prefix) + '[0-9A-Za-z_-]{16,}$')) {
    Finish "剪贴板里的内容不像钥匙：应该以 $Prefix 开头，现在共 $($value.Length) 个字符。`n重新点一次复制图标，再双击。" $false
  }

  $inside = Test-InsidePackage
  if ($DryRun) {
    Finish "检查通过：格式正确，共 $($value.Length) 个字符。没有保存。`n在应用包里运行：$inside" $true
  }
  if ($inside) {
    Finish "这次是从 Claude 里启动的，存进去系统也看不到，所以没有保存。`n请在文件夹里直接双击这个文件。" $false
  }

  [Environment]::SetEnvironmentVariable($Name, $value, 'User')
  if ([Environment]::GetEnvironmentVariable($Name, 'User') -cne $value) {
    Finish "保存失败：写进去再读出来对不上。" $false
  }
  if (-not $test) { [System.Windows.Forms.Clipboard]::Clear() }
  Finish "存好了：$Name（共 $($value.Length) 个字符）。`n剪贴板已清空。回到 Claude 说一声「存好了」。" $true
} catch {
  Finish "出错了：$($_.Exception.Message)" $false
}
