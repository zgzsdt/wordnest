param(
  [Parameter(Mandatory = $true)][string]$In,
  [Parameter(Mandatory = $true)][string]$Out,
  [Parameter(Mandatory = $true)][string]$Marks,   # 形如 "240,640,34,26,1;470,620,440,120,2"
  [Parameter(Mandatory = $true)][string]$Notes    # 形如 "第一条说明|第二条说明"
)
Add-Type -AssemblyName System.Drawing

$src = [System.Drawing.Image]::FromFile((Resolve-Path $In))
$pad = 132
$bmp = New-Object System.Drawing.Bitmap -ArgumentList ([int]$src.Width), ([int]($src.Height + $pad))
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.SmoothingMode = 'AntiAlias'
$g.TextRenderingHint = 'ClearTypeGridFit'
$g.DrawImage($src, 0, 0, $src.Width, $src.Height)

$red = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(235, 60, 60))
$white = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::White)
$line = New-Object System.Drawing.Pen([System.Drawing.Color]::FromArgb(255, 60, 60), 2)
$txtBrush = New-Object System.Drawing.SolidBrush([System.Drawing.Color]::FromArgb(30, 30, 30))
$fontDot = New-Object System.Drawing.Font('Microsoft YaHei', 10, [System.Drawing.FontStyle]::Bold)
$fontTxt = New-Object System.Drawing.Font('Microsoft YaHei', 11.5)
$fontTitle = New-Object System.Drawing.Font('Microsoft YaHei', 12.5, [System.Drawing.FontStyle]::Bold)

$items = $Marks.Split(';')
$nums = @('①','②','③','④','⑤')
$i = 0
foreach ($it in $items) {
  $p = $it.Split(',')
  $x = [int]$p[0]; $y = [int]$p[1]; $w = [int]$p[2]; $h = [int]$p[3]
  $g.DrawRectangle($line, $x, $y, $w, $h)
  $dotX = [Math]::Max(6, $x - 30); $dotY = $y + 2
  $g.FillEllipse($red, $dotX, $dotY, 22, 22)
  $sf = New-Object System.Drawing.StringFormat
  $sf.Alignment = 'Center'; $sf.LineAlignment = 'Center'
  $g.DrawString($nums[$i], $fontDot, $white, (New-Object System.Drawing.RectangleF($dotX, $dotY, 22, 22)), $sf)
  $i++
}

# 图下方白条 + 说明
$g.FillRectangle($white, 0, $src.Height, $src.Width, $pad)
$title = '标注说明'
$g.DrawString($title, $fontTitle, $txtBrush, 24, $src.Height + 8)
$y2 = $src.Height + 34
$j = 0
foreach ($n in $Notes.Split('|')) {
  $g.DrawString(($nums[$j] + ' ' + $n), $fontTxt, $txtBrush, 24, $y2)
  $y2 += 26
  $j++
}

$bmp.Save($Out, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose(); $src.Dispose()
Write-Output "saved $Out"