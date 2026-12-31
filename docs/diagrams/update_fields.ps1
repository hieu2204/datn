# Updates TOC and figure/table lists with Word, saves the docx and optionally exports a PDF.
# Usage: powershell -File docs/diagrams/update_fields.ps1 [-Pdf <path>]   (ASCII only)
param([string]$Pdf)

$ErrorActionPreference = 'Stop'
$docPath = (Resolve-Path (Join-Path $PSScriptRoot '..\Phan-tich-thiet-ke-An-Tam.docx')).Path
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($docPath, $false, $false)
    $doc.Fields.Update() | Out-Null
    $doc.Repaginate()
    foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
    foreach ($tof in $doc.TablesOfFigures) { $tof.Update() }
    # second pass: page numbers shift after the lists grow
    $doc.Repaginate()
    foreach ($toc in $doc.TablesOfContents) { $toc.UpdatePageNumbers() }
    foreach ($tof in $doc.TablesOfFigures) { $tof.UpdatePageNumbers() }
    $doc.Save()
    if ($Pdf) { $doc.ExportAsFixedFormat($Pdf, 17) }
    Write-Output ("pages: " + $doc.ComputeStatistics(2))
    $doc.Close($false)
} finally {
    $word.Quit()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($word)
}
