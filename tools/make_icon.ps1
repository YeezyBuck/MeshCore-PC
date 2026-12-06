# Generuje assets\icon.ico (trzy polaczone wezly, jak web\favicon.svg). Uruchamiane recznie, gdy zmieni sie logo:
#   powershell -ExecutionPolicy Bypass -File tools\make_icon.ps1
Add-Type -AssemblyName System.Drawing

function New-LogoPng([int]$n) {
    $bmp = New-Object System.Drawing.Bitmap $n, $n
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = 'AntiAlias'
    $g.Clear([System.Drawing.Color]::Transparent)
    $s = $n / 64.0
    $bg = [System.Drawing.ColorTranslator]::FromHtml('#10141b')
    $r = 14 * $s
    $path = New-Object System.Drawing.Drawing2D.GraphicsPath
    $path.AddArc(0, 0, 2 * $r, 2 * $r, 180, 90)
    $path.AddArc($n - 2 * $r, 0, 2 * $r, 2 * $r, 270, 90)
    $path.AddArc($n - 2 * $r, $n - 2 * $r, 2 * $r, 2 * $r, 0, 90)
    $path.AddArc(0, $n - 2 * $r, 2 * $r, 2 * $r, 90, 90)
    $path.CloseFigure()
    $g.FillPath((New-Object System.Drawing.SolidBrush $bg), $path)
    $pen = New-Object System.Drawing.Pen ([System.Drawing.ColorTranslator]::FromHtml('#58a6ff')), (3.5 * $s)
    $pen.StartCap = 'Round'; $pen.EndCap = 'Round'
    $g.DrawLine($pen, 32 * $s, 17 * $s, 15 * $s, 46 * $s)
    $g.DrawLine($pen, 32 * $s, 17 * $s, 49 * $s, 46 * $s)
    $g.DrawLine($pen, 15 * $s, 46 * $s, 49 * $s, 46 * $s)
    $dots = @(@(32, 17, '#58a6ff'), @(15, 46, '#3fb950'), @(49, 46, '#d29922'))
    foreach ($d in $dots) {
        $c = [System.Drawing.ColorTranslator]::FromHtml($d[2])
        $g.FillEllipse((New-Object System.Drawing.SolidBrush $c), ($d[0] - 7.5) * $s, ($d[1] - 7.5) * $s, 15 * $s, 15 * $s)
        $g.FillEllipse((New-Object System.Drawing.SolidBrush $bg), ($d[0] - 2.6) * $s, ($d[1] - 2.6) * $s, 5.2 * $s, 5.2 * $s)
    }
    $g.Dispose()
    $ms = New-Object System.IO.MemoryStream
    if ($n -ge 256) {  # duzy rozmiar: PNG (obslugiwany przez powloke Windows)
        $bmp.Save($ms, [System.Drawing.Imaging.ImageFormat]::Png)
    } else {           # male rozmiary: klasyczny DIB 32 bpp (GDI+ nie czyta malych PNG w .ico)
        $bw = New-Object System.IO.BinaryWriter $ms
        $bw.Write([uint32]40); $bw.Write([int32]$n); $bw.Write([int32](2 * $n)); $bw.Write([uint16]1); $bw.Write([uint16]32)
        $bw.Write([uint32]0); $bw.Write([uint32]($n * $n * 4)); $bw.Write([int32]0); $bw.Write([int32]0); $bw.Write([uint32]0); $bw.Write([uint32]0)
        for ($y = $n - 1; $y -ge 0; $y--) {
            for ($x = 0; $x -lt $n; $x++) { $p = $bmp.GetPixel($x, $y); $bw.Write([byte]$p.B); $bw.Write([byte]$p.G); $bw.Write([byte]$p.R); $bw.Write([byte]$p.A) }
        }
        $maskRow = [int]([math]::Ceiling($n / 32.0) * 4)
        $bw.Write((New-Object byte[] ($maskRow * $n)))
        $bw.Flush()
    }
    $bmp.Dispose()
    return , $ms.ToArray()
}

$sizes = 256, 64, 48, 32, 16
$pngs = foreach ($n in $sizes) { , (New-LogoPng $n) }
$out = New-Object System.IO.MemoryStream
$w = New-Object System.IO.BinaryWriter $out
$w.Write([uint16]0); $w.Write([uint16]1); $w.Write([uint16]$sizes.Count)
$offset = 6 + 16 * $sizes.Count
for ($i = 0; $i -lt $sizes.Count; $i++) {
    $n = $sizes[$i]; $len = $pngs[$i].Length
    $dim = if ($n -ge 256) { 0 } else { $n }
    $w.Write([byte]$dim); $w.Write([byte]$dim); $w.Write([byte]0); $w.Write([byte]0)
    $w.Write([uint16]1); $w.Write([uint16]32); $w.Write([uint32]$len); $w.Write([uint32]$offset)
    $offset += $len
}
foreach ($p in $pngs) { $w.Write($p) }
$w.Flush()
$dir = Join-Path (Split-Path -Parent $PSScriptRoot) 'assets'
New-Item -ItemType Directory -Force $dir | Out-Null
[System.IO.File]::WriteAllBytes((Join-Path $dir 'icon.ico'), $out.ToArray())
"Zapisano $(Join-Path $dir 'icon.ico') ($([int]($out.Length / 1KB)) KB)"
