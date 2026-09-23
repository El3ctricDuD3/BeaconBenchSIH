param([Parameter(Mandatory=$true)][string]$In, [Parameter(Mandatory=$true)][string]$Out)
# Export a .pptx to PDF through PowerPoint itself, the renderer the evaluators' copy will
# effectively be judged in. 32 is ppSaveAsPDF. The window is never shown.
$ErrorActionPreference = "Stop"
$pp = New-Object -ComObject PowerPoint.Application
try {
    $deck = $pp.Presentations.Open((Resolve-Path $In).Path, $true, $false, $false)
    $deck.SaveAs($Out, 32)
    "slides: " + $deck.Slides.Count
    $deck.Close()
} finally {
    $pp.Quit()
    [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($pp)
}
