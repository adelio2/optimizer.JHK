"""Fuentes adicionales de Windows; los scripts son constantes y solo consultan."""
from .premium_services import query_hardware

BOOT = r"""
$ErrorActionPreference='Stop'
$r=@{}
function fields($e) {
    $out=@{}
    foreach($n in ([xml]$e.ToXml()).Event.EventData.Data){$out[[string]$n.Name]=$n.'#text'}
    return $out
}
try {
    $log='Microsoft-Windows-Diagnostics-Performance/Operational'
    $b=Get-WinEvent -FilterHashtable @{LogName=$log;Id=100} -MaxEvents 1
    $f=fields $b
    if ($f.BootTime -match '^\d+$') {$r.boot_ms=[long]$f.BootTime}
    $r.boot_date=$b.TimeCreated.ToUniversalTime().ToString('o')
    if ($f.BootStartTime) {
        $start=[datetimeoffset]::Parse($f.BootStartTime)
        $events=@(Get-WinEvent -FilterHashtable @{LogName=$log;Id=(101..110);StartTime=$start.LocalDateTime} -ErrorAction SilentlyContinue -ErrorVariable evErrors)
        if(@($evErrors | Where-Object {$_.FullyQualifiedErrorId -notlike "NoMatchingEventsFound*"}).Count){throw "Eventos no disponibles"}
        $r.boot_events=@(foreach($e in $events){
            $d=fields $e
            $same=$b.ActivityId -and $b.ActivityId -ne [guid]::Empty -and $b.ActivityId -eq $e.ActivityId
            if(!$same -and $d.StartTime){try{$same=[datetimeoffset]::Parse($d.StartTime) -eq $start}catch{}}
            if($same -and $d.DegradationTime -match '^\d+$'){
                @{id=$e.Id;name=$d.Name;path=$d.Path;delay_ms=[long]$d.DegradationTime}
            }
        })
    }
}catch{}
try {$r.restart=(New-Object -ComObject Microsoft.Update.SystemInfo).RebootRequired}catch{}
try {
    $files=@(Get-CimInstance Win32_PageFileUsage)
    $r.pagefile_mib=0
    foreach($file in $files){$r.pagefile_mib+=$file.CurrentUsage}
}catch{}
try {
    $disk=Get-Partition -DriveLetter $env:SystemDrive.TrimEnd(':') | Get-Disk
    if (@($disk).Count -eq 1){
        $physical=@(Get-PhysicalDisk | Where-Object {$_.UniqueId -and $_.UniqueId -eq $disk.UniqueId})
        if($physical.Count -eq 1 -and [string]$physical[0].MediaType -in 'HDD','SSD'){$r.media=[string]$physical[0].MediaType}
    }
}catch{}
try {
    $cpu=@(Get-CimInstance Win32_Processor)
    if($cpu.Count -eq 1){
        if($cpu[0].CurrentClockSpeed -gt 0){$r.reported_mhz=$cpu[0].CurrentClockSpeed}
        if($cpu[0].Name -match '@\s*(\d+(?:\.\d+)?)\s*GHz'){$r.base_mhz=1000*[double]::Parse($matches[1],[cultureinfo]::InvariantCulture)}
    }
}catch{}
$r | ConvertTo-Json -Depth 5 -Compress
"""

SAMPLE = r"""
$r=@{}
$m=Get-CimInstance Win32_PerfFormattedData_PerfOS_Memory -ErrorAction SilentlyContinue
if($null -ne $m.PagesPersec){$r.pages=$m.PagesPersec}
$d=Get-CimInstance Win32_PerfFormattedData_PerfDisk_LogicalDisk -ErrorAction SilentlyContinue | Where-Object Name -eq $env:SystemDrive
if($null -ne $d.PercentIdleTime -and $d.PercentIdleTime -le 100){$r.active=100-$d.PercentIdleTime}
if($null -ne $d.CurrentDiskQueueLength){$r.queue=$d.CurrentDiskQueueLength}
foreach($ns in 'root/LibreHardwareMonitor','root/OpenHardwareMonitor'){
    $s=@(Get-CimInstance -Namespace $ns -Class Sensor -ErrorAction SilentlyContinue | Where-Object {$_.Identifier -match '/(intelcpu|amdcpu)/' -and $_.Value -gt 0})
    $temps=@($s|Where-Object {$_.SensorType -eq 'Temperature' -and $_.Name -match 'Package|Core|Tctl|Tdie'})
    $clocks=@($s|Where-Object {$_.SensorType -eq 'Clock' -and $_.Name -match 'Core' -and $_.Name -notmatch 'Bus'})
    if($temps){$r.temp=($temps|Measure-Object Value -Maximum).Maximum}
    if($clocks){$r.clock=($clocks|Measure-Object Value -Average).Average}
    if($temps -or $clocks){break}
}
$r|ConvertTo-Json -Compress
"""


def metadata():
    return query_hardware(BOOT)


def counters():
    return query_hardware(SAMPLE)

