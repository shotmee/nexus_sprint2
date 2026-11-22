param([string]$In, [string]$Out)
$ErrorActionPreference = 'Stop'
# Если PowerPoint уже открыт, COM подключится к нему же: закрывать такой экземпляр нельзя.
# Если в нём висит диалог или файл открыт на редактирование, Open падает с 0x80048240;
# тогда закройте PowerPoint и запустите скрипт ещё раз.
$wasRunning = [bool](Get-Process POWERPNT -ErrorAction SilentlyContinue)
$app = New-Object -ComObject PowerPoint.Application
try {
  # Open(FileName, ReadOnly, Untitled, WithWindow)
  $pres = $app.Presentations.Open($In, -1, 0, 0)
  # 32 = ppSaveAsPDF
  $pres.SaveAs($Out, 32)
  $pres.Close()
  "exported: $Out"
} finally {
  if (-not $wasRunning) { $app.Quit() }
  [System.Runtime.Interopservices.Marshal]::ReleaseComObject($app) | Out-Null
}
