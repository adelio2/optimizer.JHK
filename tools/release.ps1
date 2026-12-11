$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')
$python = if (Test-Path .venv/Scripts/python.exe) { (Resolve-Path .venv/Scripts/python.exe).Path } else { 'python' }
$version = & $python -B -c "from optimizer_jhk import __version__;print(__version__)"
if ($LASTEXITCODE -or $version -notmatch '^\d+\.\d+\.\d+(?:-rc\d+)?$') { throw 'Versión inválida' }
if ($env:GITHUB_REF_TYPE -eq 'tag' -and $env:GITHUB_REF_NAME -ne "v$version") { throw 'La etiqueta no coincide con el código' }
$release = "dist/release-$version"
New-Item -ItemType Directory -Force $release | Out-Null
$name = "optimizer.JHK-$version-portable"
$icon = (Resolve-Path optimizer_jhk/jhk.ico).Path
& $python -B -m PyInstaller --log-level WARN --collect-data customtkinter --onefile --windowed --noupx --icon $icon --add-data "$icon;optimizer_jhk" --exclude-module matplotlib --exclude-module numpy --exclude-module resvg_py --name $name --distpath $release --workpath "build/release-$version" --specpath build monitor.pyw
if ($LASTEXITCODE) { throw 'Falló PyInstaller' }
$source = New-Item -Type Directory ("build/source-"+[guid]::NewGuid().ToString('N'))
foreach ($dir in 'optimizer_jhk','docs','tests','tools','.github/workflows') {
    $target = New-Item -Force -Type Directory (Join-Path $source $dir)
    Get-ChildItem -File -LiteralPath $dir | Copy-Item -Destination $target
}
$files = 'LICENSE','README.md','CHANGELOG.md','CONTRIBUTING.md','requirements.txt','requirements-build.txt','SECURITY.md','monitor.pyw','start.py','.gitignore'
foreach ($f in $files) { Copy-Item -LiteralPath $f -Destination $source }
$zip = "$release/optimizer.JHK-$version-source.zip"
Add-Type -AssemblyName System.IO.Compression.FileSystem
$tempZip = "$source.zip"
[IO.Compression.ZipFile]::CreateFromDirectory($source.FullName,$tempZip)
Copy-Item -LiteralPath $tempZip -Destination $zip -Force
Copy-Item -LiteralPath LICENSE -Destination $release -Force
$checks = foreach ($f in "$release/$name.exe",$zip,"$release/LICENSE") {
    $hash = Get-FileHash $f -Algorithm SHA256
    "$($hash.Hash.ToLowerInvariant())  $([IO.Path]::GetFileName($f))"
}
$checks | Set-Content -Encoding ascii "$release/SHA256SUMS.txt"
